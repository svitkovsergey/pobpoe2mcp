"""Checks of the passive tree links on PoB 0.26.0 (tree 1_0).

    uv run python tests/tree_checks.py

The data patch removes the false link 37084-58815; an engine without the patch still has it.
Exit code 0 when every check passes.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from pob_mcp import PobError
from pob_mcp.tools import PobTools

CHAIN = [37084, 57292, 30636, 29997, 58815]
CHECK = (Path(__file__).parents[1] / "skills/poe2-build/scripts/check_route.lua").read_text(encoding="utf-8")

# links drawn as an arc along their group's orbit; a straight line between the ends would cross the notable
ARCS = {"Anticipation": (31517, 11722, 62431), "Forthcoming": (32951, 39280, 55568), "Reduced Duration": (39280, 44669, 44690)}

LINKS = """
local n = main.tree['1_0'].nodes
local function linked(a, b) for _, id in ipairs(n[a].linkedId) do if id == b then return true end end return false end
local out = { }
for i = 1, #CHAIN - 1 do out[i] = linked(CHAIN[i], CHAIN[i + 1]) and linked(CHAIN[i + 1], CHAIN[i]) end
out.direct = linked(37084, 58815) or linked(58815, 37084)
return out
"""

ARC = """
local tree = main.tree['1_0']
local a, b, x = tree.nodes[%d], tree.nodes[%d], tree.nodes[%d]
local orbit
for _, c in ipairs(a.connections) do if c.id == b.id then orbit = c.orbit end end
local vx, vy = b.x - a.x, b.y - a.y
local t = ((x.x - a.x) * vx + (x.y - a.y) * vy) / (vx * vx + vy * vy)
local chord = math.sqrt((x.x - a.x - t * vx) ^ 2 + (x.y - a.y - t * vy) ^ 2)
return { arc = orbit == 0 and a.g == b.g and a.o == b.o, otherOrbit = x.g ~= a.g or x.o ~= a.o, chordCrosses = chord < x.size / 2 }
"""


def main() -> int:
    failures = 0

    def check(name: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))
        failures += not ok

    def tree_lines(res: dict) -> list[str]:
        return [w for w in res["warnings"] if w.startswith("Passive tree")]

    def cost(t: PobTools, node: int) -> int:
        return t.alloc_nodes([node])["results"][0]["pointsSpent"]

    def route_check(t: PobTools) -> str:
        try:
            t.eval_lua(CHECK)
        except PobError as exc:
            return str(exc)
        return ""

    os.environ["POB_MCP_NO_PATCH"] = "1"
    native = PobTools()
    try:
        native.new_build("Duelist", level=90)
        native.alloc_nodes([58815])
        native_cost = cost(native, 10048), cost(native, 24912)
        code = native.export_code()["code"]
    finally:
        native.engine.close()
        del os.environ["POB_MCP_NO_PATCH"]

    t = PobTools()
    try:
        patch = t.engine_info()["dataPatch"]
        changed, skipped = (patch[k] if isinstance(patch[k], list) else [] for k in ("changed", "skipped"))  # {} when empty
        crossings = [line for line in changed + skipped if " crosses " in line]
        check("the patch removes 37084-58815 and finds no other crossing link", len(crossings) == 1
              and crossings[0].startswith("tree 1_0: link 37084 Two Handed Damage - 58815 Two Handed Damage crosses")
              and crossings[0].endswith("link removed") and crossings[0] in changed, crossings)
        links = t.eval_lua("local CHAIN = {" + ",".join(map(str, CHAIN)) + "}\n" + LINKS)["value"]
        check("no direct link 37084-58815; the chain through 57292, 30636, 29997 is there",
              links == {"1": True, "2": True, "3": True, "4": True, "direct": False}, links)
        for name, ids in ARCS.items():
            arc = t.eval_lua(ARC % ids)["value"]
            check(f"the link {ids[0]}-{ids[1]} near {name} is an orbit arc, not a crossing",
                  arc == {"arc": True, "otherOrbit": True, "chordCrosses": True}, arc)
        check("tree 1_0 has no kept crossing link", t.eval_lua("return #main.tree['1_0'].pobMcpCrossings")["value"] == 0)

        t.new_build("Duelist", level=90)
        t.alloc_nodes([58815])
        patched_cost = cost(t, 10048), cost(t, 24912)
        check("reaching 10048 from 58815 costs 3 points more", patched_cost == (native_cost[0] + 3, native_cost[1]),
              (native_cost, patched_cost))
        check("a connected tree passes check_route.lua", route_check(t) == "", route_check(t))

        loaded = t.load_build(pob_code=code)
        lines = tree_lines(loaded)
        expected = ("PoB dropped 3 node(s)", "10048 Greatsword", "24912 Jewel Socket", "37084 Two Handed Damage",
                    "needs about 3 more point(s): 29997 Two Handed Damage, 30636 Two Handed Damage, 57292 Two Handed Damage")
        check("loading a tree that relied on 37084-58815 names the dropped nodes and the missing chain", len(lines) == 1
              and all(part in lines[0] for part in expected), lines)
        with tempfile.TemporaryDirectory() as tmp:
            for tool, res in (("get_tree", t.get_tree()), ("save_build", t.save_build(str(Path(tmp) / "b.xml"))),
                              ("export_code", t.export_code())):
                check(f"{tool} repeats the warning", tree_lines(res) == lines, tree_lines(res))
        check("check_route.lua rejects it", route_check(t).startswith("Passive tree: PoB dropped"), route_check(t))
        t.alloc_nodes([10048, 24912])
        check("the warning ends when the tree changes", tree_lines(t.get_tree()) == [])
        t.load_build(pob_code=code)
        t.dealloc_nodes([58815])
        check("also when the branch is given up", tree_lines(t.get_tree()) == [] and route_check(t) == "", route_check(t))
        t.alloc_nodes([10048, 24912])

        t.eval_lua("table.insert(main.tree['1_0'].pobMcpCrossings, { a = 30636, b = 29997, crossed = { 1509 } })")
        lines = tree_lines(t.get_tree())
        t.eval_lua("table.remove(main.tree['1_0'].pobMcpCrossings)")
        check("a kept link drawn across an unallocated node is named", len(lines) == 1 and lines[0].startswith(
            "Passive tree: the link 30636 Two Handed Damage - 29997 Two Handed Damage is drawn across unallocated 1509 "), lines)
    finally:
        t.engine.close()
    print("Tree checks passed" if not failures else f"{failures} tree check(s) failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
