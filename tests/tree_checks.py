"""Checks of the passive tree links on PoB 0.28.0.

    uv run python tests/tree_checks.py

Since 0.27 PoB exports tree 1_0 from the game data: the false link 37084-58815 of 0.26 is gone and the data patch finds no
link drawn across another node there. The older trees 0_1 and 0_2 still link 38068 to 56409 across Stormbreaker
(43139); the patch removes that link, and a build that relied on it is reported at load.
Campaign rewards are quest nodes of tree 1_0 since 0.27.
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
FALSE_OLD = (38068, 56409, 43139)  # trees 0_1 and 0_2: link 38068-56409 drawn across Stormbreaker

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

CROSSINGS = """
local out = { }
for _, v in ipairs(treeVersionList) do out[v] = #main:LoadTree(v).pobMcpCrossings end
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

    def old_tree(t: PobTools) -> None:
        t.new_build("Sorceress", level=90)
        t.eval_lua("build.treeTab:ConvertToVersion('0_1', true, false) return 1")
        t.alloc_nodes([FALSE_OLD[0]])

    os.environ["POB_MCP_NO_PATCH"] = "1"
    native = PobTools()
    try:
        native_links = native.eval_lua("local CHAIN = {" + ",".join(map(str, CHAIN)) + "}\n" + LINKS)["value"]
        old_tree(native)
        native_cost = cost(native, FALSE_OLD[1])
        code = native.export_code()["code"]
    finally:
        native.engine.close()
        del os.environ["POB_MCP_NO_PATCH"]
    check("PoB itself has no link 37084-58815; the chain through 57292, 30636, 29997 is there",
          native_links == {"1": True, "2": True, "3": True, "4": True, "direct": False}, native_links)

    t = PobTools()
    try:
        patch = t.engine_info()["dataPatch"]
        changed, skipped = (patch[k] if isinstance(patch[k], list) else [] for k in ("changed", "skipped"))  # {} when empty
        check("tree 1_0 has no link drawn across another node", "tree 1_0: no link crosses another node" in skipped, skipped)
        for name, ids in ARCS.items():
            arc = t.eval_lua(ARC % ids)["value"]
            check(f"the link {ids[0]}-{ids[1]} near {name} is an orbit arc, not a crossing",
                  arc == {"arc": True, "otherOrbit": True, "chordCrosses": True}, arc)
        kept = t.eval_lua(CROSSINGS)["value"]
        check("only 0_2 and 0_3 keep a crossing link (16433-39292)", kept == {"0_1": 0, "0_2": 1, "0_3": 1, "0_4": 0, "0_5": 0, "1_0": 0}, kept)
        patch = t.engine_info()["dataPatch"]
        removed = [line for line in patch["changed"] if " crosses " in line]
        check("the patch removes 38068-56409 from 0_1 and 0_2 and nothing else", sorted(line.split(":")[0] for line in removed) == ["tree 0_1", "tree 0_2"]
              and all("link 38068 " in line and "43139 Stormbreaker" in line and line.endswith("link removed") for line in removed), removed)

        old_tree(t)
        check("reaching 56409 from 38068 in tree 0_1 costs 1 point more", cost(t, FALSE_OLD[1]) == native_cost + 1, native_cost)
        t.new_build("Duelist", level=90)
        t.alloc_nodes([58815, 10048, 24912])
        check("a connected tree passes check_route.lua", route_check(t) == "", route_check(t))

        loaded = t.load_build(pob_code=code)
        lines = tree_lines(loaded)
        expected = ("PoB dropped 1 node(s)", "56409 Elemental Ailment Chance", "needs about 1 more point(s): 43139 Stormbreaker")
        check("loading a tree that relied on 38068-56409 names the dropped node and the missing one", len(lines) == 1
              and all(part in lines[0] for part in expected), lines)
        with tempfile.TemporaryDirectory() as tmp:
            for tool, res in (("get_tree", t.get_tree()), ("save_build", t.save_build(str(Path(tmp) / "b.xml"))),
                              ("export_code", t.export_code())):
                check(f"{tool} repeats the warning", tree_lines(res) == lines, tree_lines(res))
        check("check_route.lua rejects it", route_check(t).startswith("Passive tree: PoB dropped"), route_check(t))
        t.alloc_nodes([FALSE_OLD[1]])
        check("the warning ends when the tree changes", tree_lines(t.get_tree()) == [])
        t.load_build(pob_code=code)
        t.dealloc_nodes([FALSE_OLD[0]])
        check("also when the branch is given up", tree_lines(t.get_tree()) == [] and route_check(t) == "", route_check(t))

        # campaign rewards are quest nodes of tree 1_0 since PoB 0.27; the config options of 0.26 do nothing
        t.new_build("Duelist", level=90)
        quest = t.search_nodes(type="quest", limit=50)["nodes"]
        r = t.alloc_nodes(["Gemrot Skull", "Kaom's Lesson"])
        g = t.alloc_nodes([64768], variant="30% increased Mana Recovery from Flasks")
        check("quest nodes: 19, allocated alone and for no points", len(quest) == 19 and not r["errors"] and not g["errors"]
              and [x["pointsSpent"] for x in r["results"] + g["results"]] == [0, 0, 0] and r["points"]["used"] == 0, (len(quest), r["results"]))
        check("quest nodes: an option is also chosen by a line of its stats", t.eval_lua(
            "return build.spec.nodes[64768].sd[1]")["value"] == "30% increased Mana Recovery from Flasks", g["results"])
        quest_code = t.export_code()["code"]
        loaded = t.load_build(pob_code=quest_code)
        allocated = sorted(n["id"] for n in t.search_nodes(type="quest", limit=50)["nodes"] if n["allocated"])
        check("quest nodes survive export and load", allocated == [14354, 61963, 64768] and t.get_stats(keys=["Spirit"])["stats"]["Spirit"] == 30
              and not any(w.startswith("Campaign rewards") for w in loaded["warnings"]), (allocated, loaded["warnings"]))
        old = t.eval_lua("return build:SaveDB('code')")["value"].replace(
            "<ConfigSet id=\"1\" title=\"Default\">", "<ConfigSet id=\"1\" title=\"Default\">\n<Input name=\"questAct 3Venom CryptsVenom Draught\" string=\"25% increased Stun Threshold\"/>")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "old.xml").write_text(old, encoding="utf-8")
            loaded = t.load_build(xml_path=str(Path(tmp) / "old.xml"))
        check("loading a build with the quest options of PoB 0.26 warns", any(w.startswith("Campaign rewards: the configuration holds 1 choice")
              for w in loaded["warnings"]), loaded["warnings"])

        t.new_build("Duelist", level=90)
        t.alloc_nodes([58815, 30636])  # reached through 29997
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
