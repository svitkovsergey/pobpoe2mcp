"""Checks of the PoE2 1.0 sword skills on PoB 0.28.0.

    uv run python tests/skill_checks.py [--json out.json]

For every skill: search_gems finds it, it goes on a sword, it is the main skill, and for every stat set
the hit before mitigation and the attack speed match a manual calculation from the poe2db numbers:
    hit = weapon base min/max x Attack Damage multiplier (x conversion split, total unchanged)
    speed = 1 / (1 / weapon APS + added attack time) x (1 + attackSpeedMultiplier/100) x (1 + supplementary attack speed final/100)
Gem level 20, no tree, enemy armour and resistances 0 (so "hit" is the hit before mitigation), +300 Str/Dex so requirements are met.
Exit code 0 when every check passes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pob_mcp.tools import PobTools

ATTRS = "+300 to Strength\n+300 to Dexterity"
SWORD_2H = "Rarity: Normal\nGreatsword"   # 81-190, 1.00 APS
SWORD_1H = "Rarity: Normal\nDark Blade"   # 1.45 APS
ADDED_TIME = {"Bloodied Blade": 0.5, "Sand Scour": 0.25, "Gladiator's Prowess": 0.45}   # seconds, 1.0 "Added Attack Time"

# skill, weapon(s), [(set index, label, L20 multiplier, attack speed multiplier %, supplementary final %)]
SKILLS = [
    ("Bloodied Blade", "2H", [(1, "Strikes", 1.87, -10, 0), (2, "Explosion", 2.65, -10, 0)]),
    ("Charged Slash", "2H", [(1, "Base", 2.03, 0, 15), (2, "Readied Spin", 2.03, 0, -40), (3, "Projectiles", 1.87, 0, 0)]),
    ("Engage", "2H", [(1, "Engage", 1.87, 0, 0), (2, "Explosion", 3.67, 0, 0)]),
    ("Sand Scour", "2H", [(1, "Strike", 1.87, 0, 0), (2, "Sand Disks", 0.62, 0, 0)]),
    ("Earthrend", "2H", [(1, "Fissures", 0.94, 0, 10), (2, "Earthrend", 0.94, 0, 0)]),
    ("Rending Dash", "2H", [(1, "Base", 2.17, -10, 0, 4.1)]),   # speed limited by the 4.1 s cooldown (L20)
    ("Blade Plunge", "2H", [(1, "Blade Plunge", 0.94, -10, 0), (2, "Explosion", 1.2, -10, 0), (3, "Lightning Bolts", 0.8, -10, 0)]),
    ("Gladiator's Prowess", "dual", [(1, "Strike", 1.56, 0, 0), (2, "Explosion", 2.45, 0, 0), (3, "Sand Disks", 0.47, 0, 0)]),
]

LUA_SET = """
local sg = build.skillsTab.socketGroupList[build.mainSocketGroup]
local gem = sg.gemList[1]
local id = gem.gemData.grantedEffectId
gem.statSet = gem.statSet or { }; gem.statSetCalcs = gem.statSetCalcs or { }
gem.statSet[id] = %d; gem.statSetCalcs[id] = %d
build.buildFlag = true; build.calcsTab:BuildOutput()
local o = build.calcsTab.mainOutput
local ms = build.calcsTab.mainEnv.player.mainSkill
local mh = o.MainHand or o
local w = build.calcsTab.mainEnv.player.weaponData1
local mn, mx = 0, 0
for _, t in ipairs({ "Physical", "Lightning", "Cold", "Fire", "Chaos" }) do
  mn = mn + (mh[t .. "Min"] or 0); mx = mx + (mh[t .. "Max"] or 0)
end
return { skill = ms.activeEffect.grantedEffect.name, label = ms.activeEffect.statSet and ms.activeEffect.statSet.label,
  min = mn, max = mx, speed = o.Speed, avg = o.AverageDamage, total = o.TotalDPS, combined = o.CombinedDPS,
  wmin = w.PhysicalMin, wmax = w.PhysicalMax, aps = w.AttackRate, disabled = ms.disableReason,
  double = ms.skillData.doubleHitsWhenDualWielding and true or false }
"""


def main() -> int:
    out: dict = {"checks": [], "skills": []}
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str) -> None:
        out["checks"].append({"check": name, "ok": ok, "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + ": " + detail)
        if not ok:
            failures.append(name)

    t = PobTools()
    try:
        info = t.engine_info()
        patch = info.get("dataPatch") or {}
        out["patch"] = patch
        for skill, weapon, sets in SKILLS:
            found = t.search_gems(skill, type="active", limit=5)
            names = [g.get("name") for g in found.get("gems", found.get("results", []))]
            check(f"{skill}: search_gems finds it", skill in names, f"{names}")
            t.new_build("Duelist", level=90)
            if weapon == "2H":
                t.equip_item("Weapon 1", item_text=SWORD_2H)
            else:
                t.equip_item("Weapon 1", item_text=SWORD_1H)
                t.equip_item("Weapon 2", item_text=SWORD_1H)
            t.set_config(values={"enemyArmour": 0, "enemyLightningResist": 0, "enemyColdResist": 0, "enemyFireResist": 0}, custom_mods=ATTRS)
            t.set_skills([{"skill": skill, "level": 20}])
            for idx, label, mult, asm, sup, *cd in sets:
                r = t.eval_lua(LUA_SET % (idx, idx))["value"]
                rec = {"skill": skill, "set": idx, "label": label, **r}
                out["skills"].append(rec)
                if idx == 1:
                    check(f"{skill}: main skill", r["skill"] == skill and not r.get("disabled"), f"main={r['skill']} disabled={r.get('disabled')}")
                emin, emax = r["wmin"] * mult, r["wmax"] * mult
                espeed = 1 / (1 / r["aps"] + ADDED_TIME.get(skill, 0)) * (1 + asm / 100) * (1 + sup / 100)
                if cd:  # cooldown: one use per cooldown, rounded up to server ticks (33 ms) as PoB does
                    import math
                    espeed = min(espeed, 1 / (math.ceil(cd[0] / 0.033) * 0.033))
                check(f"{skill} [{label}]: hit = weapon x {mult}",
                      abs(r["min"] - emin) < 0.6 + 0.01 * emin and abs(r["max"] - emax) < 0.6 + 0.01 * emax,
                      f"PoB {r['min']:.1f}-{r['max']:.1f} vs {emin:.1f}-{emax:.1f} (weapon {r['wmin']}-{r['wmax']})")
                check(f"{skill} [{label}]: speed", abs((r["speed"] or 0) - espeed) < 0.01 * espeed + 0.005,
                      f"PoB {r['speed']} vs {espeed:.3f} (APS {r['aps']}, added {ADDED_TIME.get(skill, 0)} s, x{1 + asm / 100:.2f} x{1 + sup / 100:.2f})")
        sets = t.search_gems("Cyclone", type="active", detail=True, limit=1)["gems"][0].get("statSets", [])
        check("search_gems lists the stat sets", len(sets) >= 3 and all(s["label"] for s in sets), f"{sets}")
        ice = t.search_gems("Ice Strike", type="active", detail=True, limit=1)["gems"][0]["statSets"]
        check("search_gems lists the constant stats", "supplementary_stat_container_attack_speed_+%_final" in ice[1]["constantStats"], f"{ice}")
        # on the dual-wield build of the last skill: in the game text only Haemorrhage's final strike always hits with both weapons
        t.set_skills([{"skill": "Haemorrhage", "level": 20}])
        double = {i: t.eval_lua(LUA_SET % (i, i))["value"]["double"] for i in (2, 3)}
        check("dual wield: Haemorrhage's final strike hits with both weapons, its explosion once", double == {2: True, 3: False}, f"{double}")
    finally:
        t.engine.close()

    print(f"\n{len(out['checks']) - len(failures)}/{len(out['checks'])} checks passed")
    if "--json" in sys.argv:
        p = Path(sys.argv[sys.argv.index("--json") + 1])
        p.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        print("written", p)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
