"""Checks of the PoB setup, the version and the data patch; needs no network once PoB is in the cache.

    uv run python tests/setup_checks.py

The download is exercised against a local HTTP server with a tiny fake release.
"""
from __future__ import annotations

import hashlib
import http.server
import io
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import tomllib
import zipfile
from importlib.metadata import version
from pathlib import Path

from pob_mcp import PobEngine, PobError, pob_setup
from pob_mcp.tools import PobTools

PATCH = Path(pob_setup.__file__).parent / "lua" / "data_patch.lua"
failures: list[str] = []
count = 0


def check(name: str, ok: bool, detail: object = "") -> None:
    global count
    count += 1
    print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail != "" else ""))
    if not ok:
        failures.append(name)


def error_of(fn, *args, **kwargs) -> str:
    try:
        fn(*args, **kwargs)
    except PobError as exc:
        return str(exc)
    return ""


def fake_release() -> tuple[bytes, dict[str, bytes]]:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Launch.lua", "-- launch")
        zf.writestr("lua51.dll", os.urandom(3_000_000))
        zf.writestr("Data/x.lua", "return 1")
    return buf.getvalue(), {name: f"-- {name}".encode() for name in pob_setup.HEADLESS_FILES}


class Handler(http.server.BaseHTTPRequestHandler):
    archive = b""
    headless: dict[str, bytes] = {}
    ranges: list[str | None] = []
    cut_first = False

    def do_GET(self) -> None:  # noqa: N802
        name = self.path.rsplit("/", 1)[-1]
        if name in self.headless:
            body, start = self.headless[name], 0
        elif name.endswith(".lua"):
            return self.send_error(404)
        else:
            rng = self.headers.get("Range")
            Handler.ranges.append(rng)
            start = int(rng.split("=")[1].rstrip("-")) if rng else 0
            body = self.archive[start:]
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if Handler.cut_first and name not in self.headless:  # drop the connection in the middle
            Handler.cut_first = False
            body = body[: len(body) // 2]
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


def setup_part(tmp: Path) -> None:
    os.environ["POB_MCP_HOME"] = str(tmp / "ca\u0142che home")
    for name in ("POB_DIR", "POB_VERSION"):
        os.environ.pop(name, None)
    for bad in ("dev", "1.2", "0.26.0-beta", "../x"):
        check(f"version '{bad}' is rejected", "not a Path of Building release" in error_of(pob_setup.wanted_version, bad))
    check("version 'v0.26.0' is accepted", pob_setup.wanted_version("v0.26.0") == "0.26.0")
    check("nothing is found in an empty cache", pob_setup.find_pob() is None)

    archive, headless = fake_release()
    Handler.archive, Handler.headless = archive, headless
    version = pob_setup.DEFAULT_VERSION
    pin = {"size": len(archive), "sha256": hashlib.sha256(archive).hexdigest(),
           "headless": {name: hashlib.sha256(data).hexdigest() for name, data in headless.items()}}
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    saved = pob_setup.PINNED[version], pob_setup._fetch, pob_setup._release
    fetch = pob_setup._fetch
    pob_setup._fetch = lambda url: fetch(base + url.rsplit("/", 1)[-1])
    pob_setup._release = lambda v, sha: pob_setup.Release(v, base + "pob.zip", pob_setup.PINNED[v]["size"], pob_setup.PINNED[v]["sha256"])
    try:
        pob_setup.PINNED[version] = {**pin, "sha256": "0" * 64}
        check("a wrong checksum is refused", "checksum mismatch" in error_of(pob_setup.install))
        check("and leaves nothing behind", pob_setup.find_pob() is None and not list((tmp / "ca\u0142che home").rglob("*.part")))

        pob_setup.PINNED[version] = pin
        Handler.ranges, Handler.cut_first = [], True
        messages: list[str] = []
        path = pob_setup.ensure_pob(messages.append)
        check("the download is installed", not pob_setup.missing_files(path) and (path / "Data/x.lua").is_file(), path.name)
        check("a dropped connection is resumed", len(Handler.ranges) == 2 and bool(Handler.ranges[1]), Handler.ranges)
        check("progress is reported", any("%" in m for m in messages), messages[-1])
        check("archive and temporary folders are removed",
              not list((tmp / "ca\u0142che home").rglob("*.zip*")) and not list(path.parent.glob("*.unpack*")))
        Handler.ranges = []
        check("a second start downloads nothing", pob_setup.ensure_pob() == path and Handler.ranges == [])

        shutil.rmtree(path)
        Handler.headless = {}
        check("a blocked headless file fails before the download", "could not prepare" in error_of(pob_setup.install) and Handler.ranges == [])
        Handler.headless = headless
        layout = pob_setup.REQUIRED_FILES
        pob_setup.REQUIRED_FILES = (*layout, "nope")
        check("an unusable archive is reported", "unexpected layout" in error_of(pob_setup.install) and len(Handler.ranges) == 1)
        pob_setup.REQUIRED_FILES = layout
        check("a retry reuses the finished download", pob_setup.install() == path and len(Handler.ranges) == 1)
        with open(path / "lua51.dll", "rb"):
            check("a PoB in use is not replaced", "could not prepare" in error_of(pob_setup.install, force=True) and not pob_setup.missing_files(path))

        Handler.ranges = []
        zip_path = tmp / "own.zip"
        zip_path.write_bytes(archive)
        check("an own archive can be used", pob_setup.install(archive=zip_path, force=True) == path and zip_path.is_file() and Handler.ranges == [])
        os.environ["POB_DIR"] = str(tmp / "elsewhere")
        check("POB_DIR wins over the cache", pob_setup.ensure_pob() == tmp / "elsewhere")
        check("an incomplete POB_DIR is reported", "is missing Launch.lua" in error_of(PobEngine().start))
    finally:
        pob_setup.PINNED[version], pob_setup._fetch, pob_setup._release = saved
        server.shutdown()


def version_part() -> None:
    """The version is the same everywhere."""
    root = Path(__file__).parents[1]
    installed = version("pobpoe2mcp")
    found = {
        "pyproject.toml": tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"],
        "plugin.json": json.loads((root / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"],
        "uv.lock": next(p["version"] for p in tomllib.loads((root / "uv.lock").read_text(encoding="utf-8"))["package"] if p["name"] == "pobpoe2mcp"),
    }
    if released := re.search(r"^## v(\S+)", (root / "CHANGELOG.md").read_text(encoding="utf-8"), re.M):
        found["CHANGELOG.md"] = released[1]
    with PobEngine() as engine:
        found["engine_info"] = PobTools(engine).engine_info()["serverVersion"]
    check("one version everywhere", set(found.values()) == {installed}, found)


def patch_part() -> None:
    """Run the data patch on data that has no gaps left: it must not change anything again."""
    with PobEngine() as engine:
        first = engine.eval("POB_MCP_PATCH")
        check("the data patch fills gaps", bool(first["added"]) and bool(first["changed"]), [*first["added"], *first["changed"]])
        engine.call("eval_lua", {"code": PATCH.read_text(encoding="utf-8")})
        again = engine.eval("POB_MCP_PATCH")
        check("and skips data that PoB already has", not again["added"] and not again["changed"] and bool(again["skipped"]))


def restart_part() -> None:
    """An engine that died since the last call is restarted, and the next call says the build was lost."""
    with PobEngine() as engine:
        tools = PobTools(engine)
        check("the first start needs no reload", tools.new_build("Warrior", level=50)["class"] == "Warrior")
        engine.proc.kill()
        engine.proc.wait()
        check("a death while idle is reported", "build was lost" in error_of(tools.get_tree))
        check("only once", bool(tools.get_tree()["points"]))
        engine.proc.kill()
        engine.proc.wait()
        check("new_build needs no reload", tools.new_build("Warrior", level=50)["class"] == "Warrior")
        engine.timeout = 2
        check("a hanging call is killed", "did not answer" in error_of(tools.eval_lua, "while true do end"))
        engine.timeout = 300
        check("and the next call says the build was lost", "build was lost" in error_of(tools.get_stats))
        engine.proc.kill()
        engine.proc.wait()
        engine.proc.poll = lambda: None  # looks alive: the write to its stdin fails
        check("a failed write is reported the same way", "build was lost" in error_of(tools.get_tree))
        check("and the engine works again", bool(tools.get_tree()["points"]))


def main() -> int:
    env = {name: os.environ.get(name) for name in ("POB_MCP_HOME", "POB_DIR", "POB_VERSION")}
    with tempfile.TemporaryDirectory() as tmp:
        setup_part(Path(tmp))
    for name, value in env.items():
        os.environ.pop(name, None)
        if value is not None:
            os.environ[name] = value
    version_part()
    patch_part()
    restart_part()
    print(f"\n{count - len(failures)}/{count} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
