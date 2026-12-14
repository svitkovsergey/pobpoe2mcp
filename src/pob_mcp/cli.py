"""pob-cli: use the PoB tools without an MCP client.

    pob-cli setup [--version X.Y.Z] [--archive FILE.zip] [--sha256 HEX] [--force]
    pob-cli info
    pob-cli tools
    pob-cli call <tool> [key=value ...] [--args JSON] [--args-file FILE] [--build IN.xml] [--save OUT.xml]
    pob-cli run script.json [--build IN.xml] [--save OUT.xml] [--keep-going] [--out results.json]

`run` executes a JSON array of {"tool": ..., "args": {...}} in ONE engine process.
See pob-cli <command> --help for all options.
State between invocations lives in a build XML file (--build / --save, or
load_build / save_build calls inside the script).
"""
from __future__ import annotations

import argparse
import inspect
import json
import sys
import time
from pathlib import Path
from typing import Any

from . import pob_setup
from .engine import PobEngine
from .errors import PobError
from .tools import TOOL_NAMES, PobTools


def _emit(obj: Any, out_path: str | None, compact: bool) -> None:
    if out_path:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    # ASCII-only on stdout: Windows PowerShell 5.1 mangles UTF-8 from native programs
    text = json.dumps(obj, ensure_ascii=True, indent=None if compact else 2, separators=(",", ":") if compact else None)
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def _parse_kv(pairs: list[str]) -> dict[str, Any]:
    args: dict[str, Any] = {}
    for pair in pairs:
        if "=" not in pair:
            raise SystemExit(f"argument '{pair}' is not key=value")
        key, value = pair.split("=", 1)
        try:
            args[key] = json.loads(value)
        except ValueError:
            args[key] = value
    return args


def _read_json(path: str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _run_calls(tools: PobTools, calls: list[dict[str, Any]], keep_going: bool) -> tuple[list[dict[str, Any]], bool]:
    results: list[dict[str, Any]] = []
    all_ok = True
    for index, call in enumerate(calls, start=1):
        tool = call.get("tool")
        entry: dict[str, Any] = {"n": index, "tool": tool}
        if call.get("id") is not None:
            entry["id"] = call["id"]
        t0 = time.perf_counter()
        try:
            if not isinstance(tool, str):
                raise PobError("each call needs a string 'tool'")
            entry["result"] = tools.call(tool, call.get("args") or {})
            entry["ok"] = True
            if isinstance(entry["result"], dict) and entry["result"].get("ok") is False:
                # tool finished but reported per-item failures (e.g. one node could not be allocated)
                entry["ok"] = False
                entry["error"] = "; ".join(entry["result"].get("errors") or ["tool reported failure"])
        except (PobError, OSError, UnicodeDecodeError) as exc:
            entry["ok"] = False
            entry["error"] = str(exc)
            if getattr(exc, "trace", None):
                entry["trace"] = exc.trace
        entry["ms"] = round((time.perf_counter() - t0) * 1000)
        results.append(entry)
        if not entry["ok"]:
            all_ok = False
            if not keep_going and not call.get("optional"):
                break
    return results, all_ok


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pob-cli", description="Headless Path of Building (PoE2) tools")
    parser.add_argument("--pob-dir", help="prepared PoB directory (default: $POB_DIR, else the cache; downloaded on first use)")
    parser.add_argument("--compact", action="store_true", help="single-line JSON output")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_setup = sub.add_parser("setup", help="download and prepare Path of Building now instead of on first use")
    p_setup.add_argument("--version", help=f"PoB release (default: $POB_VERSION or {pob_setup.DEFAULT_VERSION}, the tested one)")
    p_setup.add_argument("--archive", help="use this already downloaded PathOfBuildingCommunity-PoE2-Portable.zip")
    p_setup.add_argument("--sha256", help="expected checksum of the archive, if GitHub publishes none")
    p_setup.add_argument("--force", action="store_true", help="prepare it again even if it is already there")

    sub.add_parser("info", help="start the engine and print versions / classes / start-up time")
    sub.add_parser("tools", help="list tools and their arguments (does not start the engine)")

    p_call = sub.add_parser("call", help="call one tool")
    p_call.add_argument("tool")
    p_call.add_argument("kv", nargs="*", help="key=value arguments (value parsed as JSON when possible)")
    p_call.add_argument("--args", help="JSON object with arguments")
    p_call.add_argument("--args-file", help="file with a JSON object of arguments")

    p_run = sub.add_parser("run", help="run a JSON script: [{tool, args}, ...]")
    p_run.add_argument("script", help="path to script.json ('-' = stdin)")
    p_run.add_argument("--keep-going", action="store_true", help="do not stop at the first failed call")

    for p in (p_call, p_run):
        p.add_argument("--build", help="load this build XML before the calls")
        p.add_argument("--save", help="save the build XML here after the calls (only if all calls succeeded)")
        p.add_argument("--out", help="also write the full JSON output (UTF-8) to this file")
        p.add_argument("--quiet", action="store_true", help="with --out: print only a one-line-per-call digest to stdout")
        p.add_argument("--compact", dest="compact_sub", action="store_true", help="single-line JSON output")

    ns = parser.parse_args(argv)
    ns.compact = ns.compact or getattr(ns, "compact_sub", False)

    if ns.cmd == "tools":
        listing = []
        for name in TOOL_NAMES:
            fn = getattr(PobTools, name)
            sig = inspect.signature(fn)
            params = [str(p) for n, p in sig.parameters.items() if n != "self"]
            listing.append({"tool": name, "args": params, "doc": inspect.getdoc(fn)})
        _emit(listing, None, ns.compact)
        return 0

    if ns.cmd == "setup":
        try:
            path = pob_setup.install(ns.version, archive=ns.archive, sha256=ns.sha256, force=ns.force,
                                     progress=lambda text: print(text, file=sys.stderr))
        except PobError as exc:
            _emit({"ok": False, "error": str(exc)}, None, ns.compact)
            return 2
        _emit({"ok": True, "pobDir": str(path), "version": pob_setup.wanted_version(ns.version)}, None, ns.compact)
        return 0

    tools = PobTools(PobEngine(pob_dir=ns.pob_dir))
    t_start = time.perf_counter()
    try:
        tools.engine.start()
    except PobError as exc:
        _emit({"ok": False, "error": str(exc)}, None, ns.compact)
        return 2
    engine = {"startupMs": tools.engine.startup_ms, "spawnMs": tools.engine.spawn_ms}

    try:
        if ns.cmd == "info":
            _emit(tools.engine_info(), None, ns.compact)
            return 0

        calls: list[dict[str, Any]]
        if ns.cmd == "call":
            args: dict[str, Any] = {}
            if ns.args_file:
                args.update(_read_json(ns.args_file))
            if ns.args:
                args.update(json.loads(ns.args))
            args.update(_parse_kv(ns.kv))
            calls = [{"tool": ns.tool, "args": args}]
        else:
            script = json.load(sys.stdin) if ns.script == "-" else _read_json(ns.script)
            if isinstance(script, dict):
                script = script.get("calls")
            if not isinstance(script, list):
                raise SystemExit("script must be a JSON array of {tool, args} (or {\"calls\": [...]})")
            calls = script

        pre: list[dict[str, Any]] = []
        if ns.build:
            pre.append({"tool": "load_build", "args": {"xml_path": ns.build}})
        results, ok = _run_calls(tools, pre + calls, getattr(ns, "keep_going", False))
        if ns.save:
            if ok:
                more, ok = _run_calls(tools, [{"tool": "save_build", "args": {"xml_path": ns.save}}], False)
                more[0]["n"] = len(results) + 1
                results += more
            else:
                results.append({"tool": "save_build", "ok": False, "error": "skipped: an earlier call failed, build file left untouched"})
        engine["totalMs"] = round((time.perf_counter() - t_start) * 1000)
        output = {"ok": ok, "engine": engine, "results": results}
        if ns.quiet and ns.out:
            Path(ns.out).parent.mkdir(parents=True, exist_ok=True)
            Path(ns.out).write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
            digest = {"ok": ok, "engine": engine, "out": str(Path(ns.out).resolve()), "calls": [
                {k: r[k] for k in ("n", "tool", "ok", "ms", "error") if k in r} for r in results]}
            _emit(digest, None, ns.compact)
        else:
            _emit(output, ns.out, ns.compact)
        return 0 if ok else 1
    finally:
        tools.engine.close()


if __name__ == "__main__":
    sys.exit(main())
