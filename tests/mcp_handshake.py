"""Smoke test: a real MCP stdio handshake against the pob-mcp server.

    uv run python tests/mcp_handshake.py                 # the server of the current environment
    uv run python tests/mcp_handshake.py uvx --from git+https://github.com/svitkovsergey/pobpoe2mcp pob-mcp
                                                         # any other server command

Does initialize -> tools/list -> tools/call(new_build) -> tools/call(get_stats), checks that errors
and unknown arguments come back as tool errors, and that eval_lua is offered only with POB_MCP_EVAL=1.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time

from mcp import ClientSession, StdioServerParameters, stdio_client


def _text(result) -> str:
    return "".join(getattr(block, "text", "") for block in result.content)


def _params(evaluate: bool) -> StdioServerParameters:
    command, *args = sys.argv[1:] or [sys.executable, "-m", "pob_mcp.server"]
    env = {k: v for k, v in os.environ.items() if k != "POB_MCP_EVAL"}
    if evaluate:
        env["POB_MCP_EVAL"] = "1"
    return StdioServerParameters(command=command, args=args, env=env)


async def tool_names(params: StdioServerParameters) -> list[str]:
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return [tool.name for tool in (await session.list_tools()).tools]


async def main() -> int:
    params = _params(evaluate=False)
    print("server command:", params.command, " ".join(params.args))
    t0 = time.perf_counter()
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            print(f"initialize ok in {time.perf_counter() - t0:.2f}s:",
                  init.server_info.name, init.server_info.version, "protocol", init.protocol_version)
            listing = await session.list_tools()
            names = [tool.name for tool in listing.tools]
            print(f"tools/list: {len(names)} tools:", ", ".join(names))
            schema = next(tool for tool in listing.tools if tool.name == "alloc_nodes").input_schema
            print("alloc_nodes input schema:", json.dumps(schema)[:400])

            read_only ={tool.name for tool in listing.tools if tool.annotations and tool.annotations.read_only_hint}
            print("read-only tools:", ", ".join(sorted(read_only)))
            ok = {"get_stats", "search_nodes", "compare_variants"} <= read_only and not {"new_build", "save_build"} & read_only
            ok = ok and "eval_lua" not in names

            t1 = time.perf_counter()
            res = await session.call_tool("new_build", {"class_name": "Duelist", "ascendancy": "Master at Arms", "level": 90})
            print(f"tools/call new_build ({time.perf_counter() - t1:.2f}s) isError={res.is_error}:", _text(res)[:300])
            ok = ok and not res.is_error

            t1 = time.perf_counter()
            res = await session.call_tool("get_stats", {"preset": "core"})
            print(f"tools/call get_stats ({time.perf_counter() - t1:.2f}s) isError={res.is_error}")
            ok = ok and not res.is_error
            data = res.structured_content or json.loads(_text(res))
            stats = data["stats"]
            print("  class/level:", data["class"], data["ascendancy"], data["level"])
            print("  Life:", stats.get("Life"), "Mana:", stats.get("Mana"), "FireResist:", stats.get("FireResist"),
                  "TotalEHP:", stats.get("TotalEHP"), "CombinedDPS:", stats.get("CombinedDPS"))

            res = await session.call_tool("alloc_nodes", {"nodes": ["No Such Node"]})
            print("tools/call alloc_nodes(bad name) isError=", res.is_error, _text(res)[:200])
            ok = ok and not res.is_error and json.loads(_text(res))["ok"] is False  # per-node failure, not a tool error
            res = await session.call_tool("equip_item", {"slot": "Weapon 1", "item_text": "Rarity: RARE\nX\nNot A Base\n"})
            print("tools/call equip_item(bad base) isError=", res.is_error, _text(res)[:200])
            ok = ok and res.is_error
            res = await session.call_tool("get_tree", {"bogus": 1})
            print("tools/call get_tree(unknown argument) isError=", res.is_error, _text(res)[:200])
            ok = ok and res.is_error and "accepted" in _text(res)
            res = await session.call_tool("new_build", {"class": "Warrior", "level": 10})
            print("tools/call new_build(alias 'class') isError=", res.is_error, _text(res)[:120])
            ok = ok and not res.is_error and json.loads(_text(res))["class"] == "Warrior"
            ok = ok and stats.get("Life", 0) > 0 and {"rotation_dps", "cyclone_dps", "get_stats"} <= set(names)
    with_eval = await tool_names(_params(evaluate=True))
    print("with POB_MCP_EVAL=1: eval_lua listed =", "eval_lua" in with_eval)
    ok = ok and "eval_lua" in with_eval
    print("HANDSHAKE", "OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
