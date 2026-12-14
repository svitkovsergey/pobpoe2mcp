"""Engine child process: hosts PoB's own LuaJIT (lua51.dll) through ctypes.

Started by :class:`pob_mcp.engine.PobEngine` as
``python -I engine_host.py <pob_dir> <user_dir>``.

Protocol: one JSON object per line on stdin, one JSON object per line on the
*original* stdout.  File descriptor 1 is re-pointed to stderr before Lua is
loaded, so nothing PoB prints can corrupt the protocol stream.

Only the standard library is imported here, and all imports happen before the
working directory is changed to the (untrusted) PoB directory.
"""
from __future__ import annotations

import ctypes
import json
import os
import queue
import sys
import threading
import time
from pathlib import Path

LUA_GLOBALSINDEX = -10002


class LuaError(RuntimeError):
    pass


class LuaState:
    def __init__(self, dll_path: str) -> None:
        lua = ctypes.CDLL(dll_path)
        self.lua = lua
        vp, ci, cp, sz = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_size_t
        lua.luaL_newstate.restype = vp
        lua.luaL_newstate.argtypes = []
        lua.luaL_openlibs.restype = None
        lua.luaL_openlibs.argtypes = [vp]
        lua.luaL_loadbuffer.restype = ci
        lua.luaL_loadbuffer.argtypes = [vp, cp, sz, cp]
        lua.lua_pcall.restype = ci
        lua.lua_pcall.argtypes = [vp, ci, ci, ci]
        lua.lua_tolstring.restype = vp
        lua.lua_tolstring.argtypes = [vp, ci, ctypes.POINTER(sz)]
        lua.lua_settop.restype = None
        lua.lua_settop.argtypes = [vp, ci]
        lua.lua_getfield.restype = None
        lua.lua_getfield.argtypes = [vp, ci, cp]
        lua.lua_setfield.restype = None
        lua.lua_setfield.argtypes = [vp, ci, cp]
        lua.lua_pushlstring.restype = None
        lua.lua_pushlstring.argtypes = [vp, cp, sz]
        self.L = lua.luaL_newstate()
        if not self.L:
            raise LuaError("luaL_newstate failed")
        lua.luaL_openlibs(self.L)

    def _top_string(self) -> str:
        n = ctypes.c_size_t(0)
        p = self.lua.lua_tolstring(self.L, -1, ctypes.byref(n))
        if not p:
            return ""
        return ctypes.string_at(p, n.value).decode("utf-8", "replace")

    def run(self, code: str, name: str = "=chunk") -> str:
        """Run a chunk; return its first result converted to string ('' if none)."""
        lua, L = self.lua, self.L
        src = code.encode("utf-8")
        try:
            if lua.luaL_loadbuffer(L, src, len(src), name.encode("utf-8")) != 0:
                raise LuaError(self._top_string())
            if lua.lua_pcall(L, 0, 1, 0) != 0:
                raise LuaError(self._top_string())
            return self._top_string()
        finally:
            lua.lua_settop(L, 0)

    def set_global(self, name: str, value: str) -> None:
        """Set a global string variable."""
        data = value.encode("utf-8")
        self.lua.lua_pushlstring(self.L, data, len(data))
        self.lua.lua_setfield(self.L, LUA_GLOBALSINDEX, name.encode("ascii"))

    def call_global(self, func: str, arg: str) -> str:
        """Call global ``func(arg)`` (string -> string)."""
        lua, L = self.lua, self.L
        data = arg.encode("utf-8")
        try:
            lua.lua_getfield(L, LUA_GLOBALSINDEX, func.encode("ascii"))
            lua.lua_pushlstring(L, data, len(data))
            if lua.lua_pcall(L, 1, 1, 0) != 0:
                raise LuaError(self._top_string())
            return self._top_string()
        finally:
            lua.lua_settop(L, 0)


def main() -> int:
    pob_dir, user_dir = sys.argv[1:3]
    package = Path(__file__).resolve().parent
    sources = {path.name: path.read_text(encoding="utf-8") for path in (*package.glob("lua/*.lua"), *package.glob("profiles/*.json"))}

    # Protocol stream = original stdout; fd 1 then goes to stderr so that any
    # C-level or Lua-level print cannot reach the parent's protocol pipe.
    proto = os.fdopen(os.dup(1), "wb", buffering=0)
    sys.stdout.flush()
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    stdin = sys.stdin.buffer

    def send(obj: dict) -> None:
        proto.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n")

    t0 = time.perf_counter()
    try:
        os.add_dll_directory(pob_dir)
        os.chdir(pob_dir)
        state = LuaState(os.path.join(pob_dir, "lua51.dll"))
        state.run("package.path = 'lua/?.lua;lua/?/init.lua;' .. package.path\n"
                  "package.cpath = './?.dll;' .. package.cpath\n"
                  "POB_MCP = { sources = { } }\n", "=prelude")
        # our own files are handed over as text: Lua's file functions cannot open non-ASCII paths on Windows
        values = {"pobDir": pob_dir.replace("\\", "/"), "userDir": user_dir.replace("\\", "/")}
        for key, value in values.items():
            state.set_global("__value", value)
            state.run(f"POB_MCP.{key}, __value = __value, nil", "=prelude")
        for name, text in sources.items():
            state.set_global("__value", text)
            state.run(f"POB_MCP.sources['{name}'], __value = __value, nil", "=prelude")
        state.run(sources["bootstrap.lua"], "@pob_mcp/bootstrap.lua")
    except Exception as exc:  # noqa: BLE001 - report every startup failure to the parent
        send({"ready": False, "error": f"{type(exc).__name__}: {exc}"})
        return 1
    send({"ready": True, "startup_ms": round((time.perf_counter() - t0) * 1000)})

    lines: queue.SimpleQueue[bytes] = queue.SimpleQueue()

    def read_requests() -> None:
        for request in stdin:
            lines.put(request)
        os._exit(0)  # the parent is gone or closed the engine; stop even if Lua is busy

    threading.Thread(target=read_requests, daemon=True).start()
    while True:
        line = lines.get().strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError as exc:
            send({"id": None, "ok": False, "error": f"bad request json: {exc}"})
            continue
        rid = req.get("id")
        t1 = time.perf_counter()
        try:
            raw = state.call_global("__pob_dispatch", json.dumps(req, ensure_ascii=False))
            resp = json.loads(raw)
        except Exception as exc:  # noqa: BLE001
            resp = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        resp["id"] = rid
        resp["ms"] = round((time.perf_counter() - t1) * 1000, 1)
        send(resp)


if __name__ == "__main__":
    sys.exit(main())
