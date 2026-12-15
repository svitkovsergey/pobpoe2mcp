"""PobEngine: parent-side handle of the headless Path of Building (PoE2) engine.

The engine itself (PoB's LuaJIT + all PoB Lua code) lives in a child process
(see engine_host.py); this class only speaks line-delimited JSON with it.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from . import pob_setup
from .errors import PobError

PKG_DIR = Path(__file__).resolve().parent
# Lua functions that replace the build or do not read it: they may run on a freshly restarted engine
BUILD_FREE = {"new_build", "load_build_xml", "engine_info"}


def default_user_dir() -> Path:
    env = os.environ.get("POB_MCP_DATA")
    if env:
        return Path(env).expanduser()
    return pob_setup.home_dir() / "data"


class PobEngine:
    def __init__(self, pob_dir: str | os.PathLike | None = None, user_dir: str | os.PathLike | None = None) -> None:
        # None = find PoB (or download it) when the engine starts
        self.pob_dir: Path | None = Path(pob_dir) if pob_dir else None
        self.user_dir = Path(user_dir) if user_dir else default_user_dir()
        self.proc: subprocess.Popen | None = None
        self.startup_ms: int | None = None  # time spent inside the child (Lua init)
        self.spawn_ms: int | None = None  # wall time of start() as seen by the parent
        self._lock = threading.RLock()
        self._next_id = 0
        self._log_fh = None
        self._started = False  # an engine was running before, so a restart loses its build
        self.timeout = float(os.environ.get("POB_MCP_TIMEOUT", "300"))  # seconds per engine call

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> "PobEngine":
        with self._lock:
            return self._start_locked()

    def _start_locked(self) -> "PobEngine":
        if self.proc and self.proc.poll() is None:
            return self
        if self.pob_dir is None:
            self.pob_dir = pob_setup.ensure_pob(lambda text: print(f"pob-mcp: {text}", file=sys.stderr))
        missing = pob_setup.missing_files(self.pob_dir)
        if missing:
            raise PobError(f"PoB directory {self.pob_dir} is missing {', '.join(missing)}")
        self.user_dir.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ)
        for bad in ("CI", "REGENERATE_MOD_CACHE", "LUA_PATH", "LUA_CPATH", "LUA_INIT"):
            env.pop(bad, None)
        try:
            self._log_fh = open(self.user_dir / "engine.log", "wb")
        except OSError:  # e.g. locked by another engine instance; the log is only a debugging aid
            self._log_fh = None
        # The host needs only the standard library, so run it with the base interpreter rather than the
        # venv launcher shim: on Windows the shim is a separate process and killing it would orphan the engine.
        python = getattr(sys, "_base_executable", None) or sys.executable
        t0 = time.perf_counter()
        self.proc = subprocess.Popen(
            [python, "-I", str(PKG_DIR / "engine_host.py"), str(self.pob_dir.resolve()),
             str(self.user_dir.resolve())],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._log_fh if self._log_fh is not None else subprocess.DEVNULL,
            cwd=str(PKG_DIR),
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        hello = self._read()
        self.spawn_ms = round((time.perf_counter() - t0) * 1000)
        if not hello.get("ready"):
            err = hello.get("error", "engine failed to start")
            self.close()
            raise PobError(f"engine startup failed: {err} (see {self.user_dir / 'engine.log'})")
        self.startup_ms = hello.get("startup_ms")
        self._started = True
        return self

    def close(self) -> None:
        proc, self.proc = self.proc, None
        if proc:
            try:
                if proc.poll() is None:
                    proc.stdin.close()
                    proc.wait(timeout=5)
            except Exception:  # noqa: BLE001
                proc.kill()
            finally:
                for fh in (proc.stdin, proc.stdout):
                    try:
                        fh.close()
                    except Exception:  # noqa: BLE001
                        pass
        if self._log_fh:
            self._log_fh.close()
            self._log_fh = None

    def __enter__(self) -> "PobEngine":
        return self.start()

    def __exit__(self, *exc: object) -> None:
        self.close()

    # ------------------------------------------------------------------ protocol
    def _read(self) -> dict:
        """Read one protocol line, killing the engine if it does not answer in time."""
        proc = self.proc
        assert proc and proc.stdout
        box: list[bytes] = []
        reader = threading.Thread(target=lambda: box.append(proc.stdout.readline()), daemon=True)
        reader.start()
        reader.join(self.timeout)
        if reader.is_alive():
            proc.kill()
            reader.join(5)
            self.proc = None
            raise PobError(f"engine did not answer within {self.timeout:.0f}s and was killed; the in-memory build is lost "
                           "(reload it with load_build)")
        line = box[0] if box else b""
        if not line:
            code = proc.poll()
            self.proc = None
            raise PobError(f"engine process died (exit code {code}); the in-memory build is lost; see {self.user_dir / 'engine.log'}")
        return json.loads(line)

    def call(self, fn: str, args: dict[str, Any] | None = None, *, log: bool = False) -> Any:
        """Call a Lua API function; returns its result or raises PobError."""
        with self._lock:
            self._next_id += 1
            req = {"id": self._next_id, "fn": fn, "args": args or {}, "log": log}
            line = json.dumps(req, ensure_ascii=False).encode("utf-8") + b"\n"
            for _ in range(2):
                self._ensure_running(fn)
                try:
                    self.proc.stdin.write(line)
                    self.proc.stdin.flush()
                    break
                except OSError:  # it died after the check; the next pass restarts it
                    self.proc.kill()
                    self.close()
            else:
                raise PobError(f"could not send the call to the engine; see {self.user_dir / 'engine.log'}")
            resp = self._read()
        if not resp.get("ok"):
            raise PobError(resp.get("error", "unknown engine error"), resp.get("trace"))
        result = resp.get("result")
        if log and isinstance(result, dict) and resp.get("log"):
            result["_log"] = resp["log"]
        return result

    def _ensure_running(self, fn: str) -> None:
        """Start the engine; after a restart raise once unless `fn` does not need the lost build."""
        if self.proc and self.proc.poll() is None:
            return
        lost = self._started
        self.close()
        self._start_locked()
        if lost and fn not in BUILD_FREE:
            raise PobError("the engine had stopped and was restarted, so the build was lost; load it again "
                           "(load_build) or start a new one (new_build)")

    def eval(self, code: str) -> Any:
        return self.call("eval_lua", {"code": code})["value"]
