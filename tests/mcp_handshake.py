"""Smoke test: a real MCP stdio handshake against the pob-mcp server.

    uv run python tests/mcp_handshake.py                 # the server of the current environment
    uv run python tests/mcp_handshake.py uvx --from git+https://github.com/svitkovsergey/pobpoe2mcp pob-mcp
                                                         # any other server command

Does initialize -> tools/list -> tools/call(new_build) -> tools/call(get_stats)
and a deliberately failing call to check that errors come back as tool errors.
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


async def main() -> int:
    command, *args = sys.argv[1:] or [sys.executable, "-m", "pob_mcp.server"]
    params = StdioServerParameters(command=command, args=args, env=dict(os.environ))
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

            t1 = time.perf_counter()
            res = await session.call_tool("new_build", {"class_name": "Duelist", "ascendancy": "Master at Arms", "level": 90})
            print(f"tools/call new_build ({time.perf_counter() - t1:.2f}s) isError={res.is_error}:", _text(res)[:300])

            t1 = time.perf_counter()
            res = await session.call_tool("get_stats", {"preset": "core"})
            print(f"tools/call get_stats ({time.perf_counter() - t1:.2f}s) isError={res.is_error}")
            data = res.structured_content or json.loads(_text(res))
            stats = data["stats"]
            print("  class/level:", data["class"], data["ascendancy"], data["level"])
            print("  Life:", stats.get("Life"), "Mana:", stats.get("Mana"), "FireResist:", stats.get("FireResist"),
                  "TotalEHP:", stats.get("TotalEHP"), "CombinedDPS:", stats.get("CombinedDPS"))

            res = await session.call_tool("alloc_nodes", {"nodes": ["No Such Node"]})
            print("tools/call alloc_nodes(bad name) isError=", res.is_error, _text(res)[:200])
            res = await session.call_tool("equip_item", {"slot": "Weapon 1", "item_text": "Rarity: RARE\nX\nNot A Base\n"})
            print("tools/call equip_item(bad base) isError=", res.is_error, _text(res)[:200])
            ok = stats.get("Life", 0) > 0 and {"rotation_dps", "cyclone_dps", "get_stats"} <= set(names)
    print("HANDSHAKE", "OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
