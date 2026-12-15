"""Example of driving the tools from Python: damage checkpoints while levelling a Cyclone Duelist.

    uv run python examples/leveling_calc.py [--json out.json]

Assumptions (not data):
  * passive points = PoB "availableAtLevel" (level - 1 + the quest points of PoB's act table at this level);
  * tree: the notables of examples/cyclone_l90.json, in the order of TREE, while points last (a notable that does not fit is rolled back
    with its path), then the remaining points greedily by PoB node power (most TotalDPS per point);
  * weapon = a magic two-hand sword: best base with level requirement <= level, best "% increased Physical
    Damage" tier and best "% increased Attack Speed" tier with mod level <= level, mid roll; no other gear;
  * skill gem level = highest whose level requirement <= character level;
  * support tier available: T1 from 1, T2 from 10, T3 from 22, T4 from 31, T5 from 41;
    support sockets: 2 at L10, 3 at L22, 4 at L31, 5 from L41;
  * ascendancy: Conviction (2 points) from L31;
  * enemy: "Standard Boss" (campaign boss) of level = character level, PoB default armour/evasion/resistances for it;
  * travel attribute nodes alternate Strength / Dexterity (Cyclone needs both).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pob_mcp.tools import PobTools

GEM_REQ = [0, 3, 6, 10, 14, 18, 22, 26, 31, 36, 41, 46, 52, 58, 64, 66, 72, 78, 84, 90]
BASES_2H = [(0, "Corroded Longsword"), (5, "Bastard Sword"), (9, "Vampiric Longsword"), (16, "Rippled Longsword"), (23, "Ritual Sword"),
            (27, "Arced Blade"), (33, "Flourished Longsword"), (37, "Saw Blade"), (45, "Arming Longsword"), (51, "Claymore"),
            (56, "Montante"), (58, "Regalia Longsword"), (73, "Greatsword")]
PHYS_PCT = [(1, 45), (8, 57), (16, 75), (33, 97), (46, 122), (60, 145)]       # mod tiers, mid roll
ATK_SPD = [(1, 6), (11, 9), (22, 12), (30, 15), (37, 18), (45, 21), (60, 24)]
TREE = ["Overwhelm", "Colossal Weapon", "Battle Dance", "Focused Channel", "Singular Purpose", "Perpetual Motion"]


def pick(table, level):
    return [v for lv, v in table if lv <= level][-1]


def gem_level(level):
    return max(i + 1 for i, r in enumerate(GEM_REQ) if r <= level)


def weapon(level):
    base = pick(BASES_2H, level)
    return base, f"Rarity: Magic\n{base}\n{pick(PHYS_PCT, level)}% increased Physical Damage\n{pick(ATK_SPD, level)}% increased Attack Speed"


# checkpoint: level, [(label, skill, supports)], cyclone_dps args or None
CHECKPOINTS = [
    (10, [("Bloodied Blade", "Bloodied Blade", ["Brutality I", "Rapid Attacks I"]),
          ("Sand Scour", "Sand Scour", ["Brutality I", "Rapid Attacks I"]),
          ("Charged Slash", "Charged Slash", ["Brutality I", "Rapid Attacks I"]),
          ("Earthrend", "Earthrend", ["Brutality I", "Rapid Attacks I"])], None),
    (22, [("Bloodied Blade", "Bloodied Blade", ["Brutality II", "Rapid Attacks I", "Close Combat I"]),
          ("Cyclone", "Cyclone", ["Brutality II", "Rapid Attacks I", "Close Combat I"])],
     {"stance": "blood", "setup_s": 2.5, "window_s": 6}),
    (31, [("Cyclone", "Cyclone", ["Burgeon II", "Close Combat I", "Rapid Attacks II", "Momentum"])],
     {"stance": "both", "setup_s": 2.5, "window_s": 6}),
    (41, [("Cyclone", "Cyclone", ["Burgeon II", "Close Combat II", "Rapid Attacks II", "Momentum", "Brutality II"])],
     {"stance": "both", "setup_s": 1.5, "window_s": 6}),
    (50, [("Cyclone", "Cyclone", ["Burgeon II", "Close Combat II", "Rapid Attacks II", "Momentum", "Brutality II"])],
     {"stance": "both", "setup_s": 1.5, "window_s": 6}),
    (60, [("Cyclone", "Cyclone", ["Burgeon II", "Close Combat II", "Rapid Attacks II", "Momentum", "Brutality II"])],
     {"stance": "both", "setup_s": 1.5, "window_s": 6}),
]
CONFIG = {"enemyIsBoss": "Boss", "momentumDamage": True, "multiplierChannelling": 2, "enemyDistance": 10}
KEYS = ["TotalDPS", "CombinedDPS", "AverageDamage", "Speed", "HitChance", "Life", "Mana", "Str", "Dex"]


def alloc_ids(t):
    return t.eval_lua("local r = { } for id in pairs(build.spec.allocNodes) do r[#r + 1] = id end return r")["value"] or []


def main() -> int:
    out = {"checkpoints": []}
    t = PobTools()
    for level, skills, cyc in CHECKPOINTS:
        t.new_build("Duelist", ascendancy="Master at Arms", level=level)
        base, wtext = weapon(level)
        t.equip_item("Weapon 1", item_text=wtext)
        t.set_config(values=dict(CONFIG, enemyLevel=level))
        # main skill of the checkpoint (the last one listed) drives the greedy tree fill
        label0, skill0, sups0 = skills[-1]
        t.set_skills([{"skill": skill0, "level": gem_level(level), "supports": sups0}], replace=True)
        budget = t.get_tree()["points"]["availableAtLevel"]
        taken = []
        for i, node in enumerate(TREE):
            before = set(alloc_ids(t))
            t.alloc_nodes([node], attribute=("Strength" if i % 2 == 0 else "Dexterity"))
            if t.get_tree()["points"].get("used", 0) > budget:
                new = sorted(set(alloc_ids(t)) - before)
                t.dealloc_nodes(new)   # roll back the notable and its whole path
                break
            taken.append(node)
        if level >= 31:
            t.alloc_nodes(["Weapon Mastery: Conviction"])
        # spend the remaining points greedily on what adds most TotalDPS per point (PoB node power)
        greedy = []
        for _ in range(60):
            p = t.get_tree()["points"]
            rem = p["availableAtLevel"] - p["used"]
            if rem <= 0:
                break
            np_ = t.node_power(stat="TotalDPS", top_n=1, max_distance=rem)
            nodes = np_.get("nodes") or []
            if not nodes or (nodes[0].get("pathDelta") or 0) <= 0 or nodes[0]["points"] > rem:
                break
            t.alloc_nodes([nodes[0]["id"]])
            greedy.append(nodes[0]["name"])
        pts = t.get_tree()["points"]
        cp = {"level": level, "gemLevel": gem_level(level), "tree": taken, "greedy": greedy, "points": pts, "weapon": wtext.replace("\n", " / "), "skills": []}
        for label, skill, sups in skills:
            groups = [{"skill": skill, "level": gem_level(level), "supports": sups}]
            res = t.set_skills(groups, replace=True)
            s = t.get_stats(preset="", keys=KEYS)["stats"]
            rec = {"label": label, "supports": sups, "warnings": res.get("warnings"), **{k: s.get(k) for k in KEYS}}
            rec["hitDps"] = (s.get("AverageDamage") or 0) * (s.get("Speed") or 0)
            if skill == "Cyclone" and cyc:
                d = t.cyclone_dps(**cyc)
                rec["cyclone"] = {k: d.get(k) for k in ("peakWindowDps", "rotationAverageDps")}
                rec["cycloneParts"] = {k: v.get("dps") for k, v in (d.get("breakdown") or {}).items() if isinstance(v, dict)}
            cp["skills"].append(rec)
            print(level, label, round(rec["hitDps"]), rec.get("TotalDPS"), rec.get("cyclone"))
        wd = t.eval_lua("local w = build.calcsTab.mainEnv.player.weaponData1; return { w.PhysicalMin, w.PhysicalMax, w.AttackRate }")["value"]
        cp["weaponStats"] = wd
        out["checkpoints"].append(cp)
    if "--json" in sys.argv:
        p = Path(sys.argv[sys.argv.index("--json") + 1])
        p.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        print("written", p)
    t.engine.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
