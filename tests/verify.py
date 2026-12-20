"""End-to-end self-test of the PoB engine and tools.

    uv run python tests/verify.py

Prints the facts it verifies and exits non-zero on the first failed assertion.
The MCP stdio handshake lives in tests/mcp_handshake.py.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from pob_mcp import PobError
from pob_mcp.tools import PobTools

PROJECT = Path(__file__).resolve().parents[1]

MACE = """Rarity: RARE
Doom Smasher
Ruination Maul
Quality: 20
Implicits: 0
150% increased Physical Damage
Adds 30 to 55 Physical Damage
15% increased Attack Speed
+60 to Strength"""

SWORD = """Rarity: RARE
Doom Edge
Greatsword
Quality: 20
Implicits: 0
150% increased Physical Damage
Adds 30 to 55 Physical Damage
15% increased Attack Speed
+60 to Strength
+60 to Dexterity"""

ARMOUR = """Rarity: RARE
Doom Shell
Thane Mail
Quality: 20
Implicits: 0
+150 to maximum Life
+35% to Fire Resistance
+35% to Cold Resistance
+35% to Lightning Resistance
+40 to Strength"""


def head(title: str) -> None:
    print(f"\n=== {title} ===")


def main() -> int:
    t = PobTools()
    t0 = time.perf_counter()
    t.engine.start()
    wall = time.perf_counter() - t0

    head("1. engine start, versions")
    info = t.engine_info()
    print(f"engine cold start: {wall:.2f}s wall (Lua init {t.engine.startup_ms} ms)")
    print("PoB version:", info["pobVersion"], "| branch:", info["pobBranch"], "| tree:", info["latestTreeVersion"],
          "| Lua:", info["luaVersion"])
    print("data:", info["counts"])
    print("classes:", "; ".join(f"{c['name']} [{', '.join(c['ascendancies'])}]" for c in info["classes"]))
    assert info["pobVersion"].startswith("0.27.") and info["latestTreeVersion"] == "1_0"

    head("2. Duelist level 90, 20+ nodes with auto-pathing")
    nb = t.new_build("Duelist", "Master at Arms", 90)
    print("new_build:", nb["class"], "/", nb["ascendancy"], "level", nb["level"], "tree", nb["treeVersion"])
    assert nb["class"] == "Duelist" and nb["level"] == 90
    wanted = ["Guts and Glory", "Untouchable", "Unerring Impact", "Hard to Kill", "Armed to the Teeth", "Heavy Weaponry", "Cruel Methods"]
    al = t.alloc_nodes(wanted, attribute="Strength")
    for r in al["results"]:
        print(f"  {r['request']:<20} id={r['id']:<6} +{r['pointsSpent']} pts via {[p['name'] for p in r['path']]}")
    print("alloc ok:", al["ok"], "| nodes added:", al["nodesAdded"], "| points used:", al["points"]["used"],
          "| available at L90:", al["points"]["availableAtLevel"], "| remaining:", al["points"]["remaining"])
    independent = t.eval_lua(
        "local n = 0 for id, node in pairs(build.spec.allocNodes) do "
        "if node.type ~= 'ClassStart' and node.type ~= 'AscendClassStart' and not node.ascendancyName then n = n + 1 end end return n")["value"]
    tree = t.get_tree(stats=False, ids=True)
    print("independent count of allocated non-ascendancy nodes:", independent, "| PoB point display:", repr(tree["pobPointDisplay"]),
          "| ids listed:", len(tree["allocatedIds"]))
    assert al["ok"] and al["nodesAdded"] >= 20
    assert al["points"]["used"] == independent == al["nodesAdded"] == len(tree["allocatedIds"])
    assert tree["pobPointDisplay"].split("/")[0].strip() == str(independent)
    assert tree["points"]["availableAtLevel"] == 89 + 24
    assert "equip them as item text" in t.search_items(kind="unique", item_type="Claw")["note"]
    assert "note" not in t.search_items(kind="unique", item_type="Two Hand Sword")  # PoB 0.27 has unique swords
    try:
        t.search_items(item_type="Axxe")
        raise AssertionError("an unknown item_type must fail")
    except PobError as exc:
        assert "Two Hand Sword" in str(exc)
    bad = t.alloc_nodes(["No Such Node", 999999])
    print("bad alloc reported:", bad["ok"], bad["errors"])
    assert bad["ok"] is False and len(bad["errors"]) == 2 and bad["nodesAdded"] == 0
    asc = t.alloc_nodes(["Pit Fighter", "Manifold Master"])
    print("ascendancy:", [(r["name"], r.get("variant"), r["ok"]) for r in asc["results"]], "| ascendancy points:", asc["points"]["ascendancyUsed"],
          "| extra passive points:", asc["points"]["extraPoints"])
    assert asc["ok"]
    assert any("Traditions of Combat has no option" in w for w in t.alloc_nodes(["Traditions of Combat"])["warnings"])
    assert not any("no option" in w for w in t.alloc_nodes(["Karui Artefacts"])["warnings"])

    head("3. attack skill + supports + weapon from raw text")
    cyc = t.search_gems("cyclone")
    print("gems matching 'cyclone':", [(g["name"], g.get("weaponRequirements")) for g in cyc["gems"]])
    assert any(g["name"] == "Cyclone" for g in cyc["gems"])
    sk = t.set_skills([{"skill": "Cyclone", "level": 20}])
    print("set_skills Cyclone without a sword -> warnings:", [w for w in sk["warnings"] if "Cyclone" in w])
    swords = t.search_gems("", "active", weapon="sword", limit=200)
    only_sword = [g["name"] for g in swords["gems"] if "Sword" in (g.get("weaponRequirements") or "")]
    print("active gems whose weapon requirement names a sword:", only_sword, "| generic 'Any Martial Weapon' gems:", swords["total"])
    assert "Cyclone" in only_sword
    eq = t.equip_item("Weapon 1", SWORD)
    st = t.get_stats("core")
    print("two-hand sword equipped:", eq["weapon"], "-> main skill:", st["mainSkill"]["name"], "| CombinedDPS:", st["stats"]["CombinedDPS"])
    assert st["mainSkill"]["name"] == "Cyclone"
    cd = t.cyclone_dps()
    print("cyclone_dps: peak", cd["peakWindowDps"], "| rotation", cd["rotationAverageDps"], "| parts",
          {k: v.get("dps") for k, v in cd["breakdown"].items()})
    assert cd["breakdown"]["spin"]["dps"] > 0 and cd["breakdown"]["wave"]["dps"] > 0 and cd["breakdown"]["disk"]["dps"] > 0
    eq = t.equip_item("Weapon 1", MACE)
    print("mace from raw text:", eq["item"]["name"], eq["weapon"], "| replaced:", eq["replaced"])
    t.equip_item("Body Armour", ARMOUR)
    unsourced = lambda **config: [w for w in t.set_config(config)["warnings"] if "mentions it" in w]
    assert "conditionEnemyIntimidated" in unsourced(conditionEnemyIntimidated=True)[0]
    assert not unsourced(conditionEnemyIntimidated=False)
    for level in (10, 90):
        t.set_character(level=level)
        assert any("needs level" in w for w in t.get_stats("core")["warnings"]) == (level == 10)
    try:
        t.equip_item("Weapon 1", "Rarity: RARE\nNope\nNot A Real Base\n")
        raise AssertionError("bogus base accepted")
    except PobError as exc:
        print("bogus item ->", str(exc)[:90])
    sunder = t.search_gems("Sunder", "active", detail=True)["gems"][0]
    assert sunder["name"] == "Sunder"
    print("Sunder: tags =", sunder["tags"], "| weapon =", sunder["weaponRequirements"], "| skillTypes =", sunder["skillTypes"])
    compat = t.search_gems("", "support", compatible_with="Sunder", limit=1000)
    print("supports compatible with Sunder:", compat["total"], "e.g.", [g["name"] for g in compat["gems"][:12]])
    sk = t.set_skills([
        {"label": "Main", "main": True, "include_in_full_dps": True, "skill": "Sunder", "level": 20, "quality": 20,
         "supports": ["Brutality II", "Rapid Attacks II", "Close Combat II", "Ancestral Call II"]},
        {"skill": "Herald of Blood"},
    ])
    for g in sk["groups"]:
        print(f"  group {g['index']} main={g['main']}:", [(a["skill"], a["appliedSupports"]) for a in g["activeSkills"]])
    print("skill warnings:", [w for w in sk["warnings"] if "group" in w])
    assert any("Ancestral Call II" in w for w in sk["warnings"]), "inapplicable support must be reported"
    t.set_skills([
        {"label": "Main", "main": True, "include_in_full_dps": True, "skill": "Sunder", "level": 20, "quality": 20,
         "supports": ["Brutality II", "Rapid Attacks II", "Close Combat II"]},
        {"skill": "Herald of Blood"},
    ])
    groups = t.get_skills()
    for main_group in (0, 3):
        try:
            t.set_skills([{"skill": "Sunder"}, {"skill": "Herald of Blood"}], main_group=main_group)
            raise AssertionError(f"main_group={main_group} accepted")
        except PobError:
            pass
    assert t.get_skills() == groups, "a rejected set_skills changed the groups"
    t.set_config({"enemyIsBoss": "Pinnacle"})
    st = t.get_stats("core")
    s = st["stats"]
    print("main skill:", st["mainSkill"]["name"], st["mainSkill"]["supports"])
    print("TotalDPS:", s["TotalDPS"], "| CombinedDPS:", s["CombinedDPS"], "| FullDPS:", s["FullDPS"], "| AverageDamage:", s["AverageDamage"], "| Speed:", s["Speed"])
    print("Life:", s["Life"], "| Mana:", s["Mana"], "| Spirit:", s["Spirit"], "| Armour:", s["Armour"], "| Evasion:", s["Evasion"],
          "| res F/C/L/Chaos:", s["FireResist"], s["ColdResist"], s["LightningResist"], s["ChaosResist"], "| TotalEHP:", s["TotalEHP"])
    print("warnings:", st["warnings"])
    # resists: -60 endgame penalty + 35 from the body armour = -25 (campaign rewards are quest nodes, none allocated); chaos stays 0
    assert s["TotalDPS"] > 1000 and s["FullDPS"] > 1000 and s["Life"] > 1000
    assert s["FireResist"] == s["ColdResist"] == s["LightningResist"] == -25 and s["ChaosResist"] == 0

    head("4. round trip: export_code -> load_build(pob_code), XML file")
    all1 = t.get_stats("all")["stats"]
    ids1 = t.get_tree(stats=False, ids=True)["allocatedIds"]
    code = t.export_code()
    print("export_code: length", code["codeLength"], "chars from", code["xmlBytes"], "bytes of XML; starts", code["code"][:24] + "...")
    t.new_build("Witch", None, 1)
    assert t.get_stats("core")["class"] == "Witch"
    ld = t.load_build(pob_code=code["code"])
    all2 = t.get_stats("all")["stats"]
    ids2 = t.get_tree(stats=False, ids=True)["allocatedIds"]
    diff = {k: (all1.get(k), all2.get(k)) for k in set(all1) | set(all2) if all1.get(k) != all2.get(k)}
    print("after load_build(pob_code):", ld["class"], ld["ascendancy"], "L%d" % ld["level"], "| compared", len(all1), "output values, differences:", len(diff), diff if diff else "")
    assert not diff and ids1 == ids2
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "roundtrip.xml"
        sv = t.save_build(str(path))
        root = ET.parse(path).getroot()
        print("save_build:", sv["bytes"], "bytes; root <%s>; sections %s" % (root.tag, [c.tag for c in root]))
        build_el = root.find("Build")
        print("  <Build> attrs:", {k: build_el.get(k) for k in ("className", "ascendClassName", "level", "targetVersion", "mainSocketGroup")})
        spec_el = root.find("Tree/Spec")
        print("  <Spec> treeVersion:", spec_el.get("treeVersion"), "| nodes attr holds", len((spec_el.get("nodes") or "").split(",")), "ids")
        assert root.tag == "PathOfBuilding2" and build_el.get("className") == "Duelist"
        t.new_build("Witch", None, 1)
        t.load_build(xml_path=str(path))
        all3 = t.get_stats("all")["stats"]
        diff = {k: (all1.get(k), all3.get(k)) for k in set(all1) | set(all3) if all1.get(k) != all3.get(k)}
        print("after load_build(xml_path): differences:", len(diff))
        assert not diff
    code2 = t.export_code()["code"]
    t.load_build(pob_code=code2)
    code3 = t.export_code()["code"]
    print("re-exported code is stable across a second import/export cycle:", code2 == code3)
    assert code2 == code3
    try:
        t.load_build(xml="<PathOfBuilding2><Build")
        raise AssertionError("broken xml accepted")
    except PobError as exc:
        print("broken XML ->", exc)
    assert t.get_stats("core")["class"] == "Duelist"

    head("5. points by level, old passive tree")
    # PoB 0.27 act table: 4 quest points at 16, 8 at 33, 12 at 46, 16 at 54, 20 at 61, 24 at 65
    available = {}
    for level in (10, 30, 62):
        t.new_build("Duelist", level=level)
        available[level] = t.get_tree()["points"]["availableAtLevel"]
    print("availableAtLevel:", available)
    assert available == {10: 9, 30: 33, 62: 81}
    t.new_build("Warrior", level=90)
    t.alloc_nodes(["Heavy Buffer"])
    t.eval_lua("build.treeTab:ConvertToVersion('0_4', true, false) return 1")
    with tempfile.TemporaryDirectory() as tmp:
        t.save_build(str(Path(tmp) / "old.xml"))
        old = t.load_build(xml_path=str(Path(tmp) / "old.xml"))
    print("old tree:", old["treeVersion"], [w for w in old["warnings"] if "passive tree" in w])
    assert any("passive tree 0_4" in w for w in old["warnings"])
    t.engine.close()

    head("6. CLI script end-to-end (separate process)")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.json"
        cmd = [sys.executable, "-m", "pob_mcp.cli", "run", str(PROJECT / "examples" / "duelist_demo.json"), "--out", str(out), "--quiet", "--compact"]
        t1 = time.perf_counter()
        proc = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True)
        dur = time.perf_counter() - t1
        digest = json.loads(proc.stdout)
        full = json.loads(out.read_text(encoding="utf-8"))
        print(f"exit code {proc.returncode}, {len(digest['calls'])} calls, ok={digest['ok']}, process wall time {dur:.2f}s, engine {digest['engine']}")
        print("calls:", ", ".join(f"{c['tool']}:{'ok' if c['ok'] else 'FAIL'}" for c in digest["calls"]))
        stats = next(r for r in full["results"] if r["tool"] == "get_stats")["result"]["stats"]
        print("script get_stats:", {k: stats[k] for k in ("TotalDPS", "FullDPS", "Life", "FireResist", "ColdResist", "LightningResist", "TotalEHP")})
        saved = Path(tmp) / "builds" / "demo_duelist.xml"
        print("script saved build:", saved.name, saved.stat().st_size, "bytes; code file:", (Path(tmp) / "builds" / "demo_duelist.code.txt").stat().st_size, "bytes")
        assert proc.returncode == 0 and digest["ok"] and stats["TotalDPS"] > 0

    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
