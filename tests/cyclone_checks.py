"""Cyclone checks on PoB 0.28.0: native skill data plus the gaps filled by data_patch.lua.

    uv run python tests/cyclone_checks.py [--json out.json]

1. Manual reconciliation: normal Greatsword (81-190, 1.00 APS), no tree, Cyclone 20/0:
   hit before mitigation = (81-190) x 0.72, speed = 1.00 x 3.3.
2. Supports that matter for Cyclone: PoB applies each one and
   the spin DPS changes by the expected factor. Enemy armour is set to 0 so that physical hits are
   not reduced non-linearly and the ratios are exact.
3. Dual wield: two identical one-hand swords give 35% less attack speed per hand (x0.65), and both hands hit with every part.
4. Weapon sets: a third set, binding a skill to a set, passive points per set.
5. Melee/Area modifiers (native since 0.27) and elemental ground.
6. rotation_dps and its cyclone_dps shortcut.
Exit code 0 when every check passes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pob_mcp import PobError
from pob_mcp.tools import PobTools

ATTRS = "+300 to Strength\n+300 to Dexterity"
BASE_CFG = {"enemyArmour": 0}
SWORD_2H = "Rarity: Normal\nGreatsword"
EXAMPLE = Path(__file__).parents[1] / "skills/poe2-build/assets/cyclone-final_95.pob.txt"
CYCLONE = Path(__file__).parents[1] / "src/pob_mcp/profiles/cyclone.json"
WMIN, WMAX, WAPS = 81, 190, 1.0   # native base (poe2db.tw/us/Greatsword)

# name, extra config, expected factor on spin TotalDPS (None = only report), expected speed factor, note
SUPPORTS = [
    ("Burgeon II", {"multiplierChannelling": 2}, 1.40, 1.0, "20% more per second channelled, cap 40%; channelling 2 s"),
    ("Close Combat II", {"enemyDistance": 10}, 1.30, 1.0, "30% more at <=1 m, falling to 0 at 3.5 m (PoB DistanceRamp); enemyDistance 10 = 1 m"),
    ("Rapid Attacks II", {}, 1.20, 1.20, "20% increased attack speed"),
    ("Ancestral Call II", {}, 1.0, 1.0, "applied, but PoB CalcOffence skips Ancestral Call for Channel skills; manual: x(1 + bonus x min(1, 1/(Speed x 3 s)))"),
    ("Momentum", {"momentumDamage": True}, 1.40, 1.0, "40% more after moving 2 m during the skill"),
    ("Brutality II", {}, 1.30, 1.0, "gain 30% of damage as extra Physical, 50% less Elemental"),
    ("Pure Brutality", {}, 1.30, 1.0, "30% more Physical, no Elemental/Chaos"),
    ("Heft", {}, (WMIN + WMAX * 1.3) / (WMIN + WMAX), 1.0, "30% more maximum Physical"),
    ("Heavy Swing", {}, 1.35 * 0.90, 0.90, "35% more melee Physical, 10% less attack speed"),
    ("Mobility", {}, 1.0, 1.0, "movement only"),
    ("Magnified Area II", {}, 1.0, 1.0, "area only"),
    ("Expanse", {}, None, None, "100% increased area but adds an 8 s cooldown; PoB then counts one Cyclone use per 8 s, "
                                 "which is meaningless for a channelled skill - do not link it in PoB, treat it as area only"),
    ("Elemental Armament II", {}, 1.0, 1.0, "25% more Elemental: 0 on a pure physical hit"),
    ("Stoicism II", {"stoicismSeconds": 6}, 1.30, 1.0, "5% more per second up to 30%; 6 s"),
    ("Vorana's Siege", {"conditionEnemyIsolated": True}, 1.25, 1.0, "25% more vs isolated"),
]
# supports that need Rage: baseline Cyclone + Rage II with 30 Rage (30% more attack damage from Rage)
RAGE_SUPPORTS = [
    ("Rageforged II", {"multiplierRage": 30}, 1.35, 1.0, "35% more when 10 Rage is consumed"),
    ("Rage III", {"multiplierRage": 20}, 1.10, 1.10, "10% attack speed while not at maximum Rage; vs Rage II baseline"),
    ("Medved's Felling", {"multiplierRage": 30}, None, None, "no stat map for its attack speed per Rage: PoB shows x1"),
]
# gems exist in PoB, but their main effect has no stat map: PoB shows x1, use extra_more
UNMAPPED = ["Overchannel", "Wind Blades", "Open Wound II", "Bloodthirst", "Vampirism"]

KEYS = ["TotalDPS", "AverageHit", "AverageDamage", "Speed", "HitChance", "CritChance", "MainHand.PhysicalMin", "MainHand.PhysicalMax"]


def stats(t: PobTools) -> dict:
    s = t.get_stats(preset="", keys=KEYS)
    return {k: s["stats"].get(k) for k in KEYS}


def main() -> int:
    out: dict = {"checks": [], "supports": []}
    failures = []

    def check(name: str, ok: bool, detail: str) -> None:
        out["checks"].append({"check": name, "ok": ok, "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + ": " + detail)
        if not ok:
            failures.append(name)

    t = PobTools()
    try:
        # ---------------------------------------------------------------- 1. reconciliation
        t.new_build("Duelist", level=90)
        t.equip_item("Weapon 1", item_text=SWORD_2H)
        t.set_config(values=BASE_CFG, custom_mods=ATTRS)
        t.set_skills([{"skill": "Cyclone", "level": 20}])
        bd = t.eval_lua(
            "local bd = build.calcsTab.calcsEnv.player.breakdown; return bd and bd.MainHand and bd.MainHand.Physical")["value"]
        s0 = stats(t)
        exp_min, exp_max = WMIN * 0.72, WMAX * 0.72
        exp_speed = WAPS * 3.3
        check("reconcile: speed = 1.00 x 3.3", abs(s0["Speed"] - exp_speed) < 0.01, f"PoB {s0['Speed']} vs {exp_speed:.3f}")
        check("reconcile: hit min/max = (81-190) x 0.72", abs(s0["MainHand.PhysicalMin"] - exp_min) < 0.6 and abs(s0["MainHand.PhysicalMax"] - exp_max) < 0.6,
              f"PoB {s0['MainHand.PhysicalMin']}-{s0['MainHand.PhysicalMax']} vs {exp_min:.2f}-{exp_max:.2f} (enemy armour 0)")
        avg = (exp_min + exp_max) / 2
        crit = (s0["CritChance"] or 0) / 100
        exp_dps = avg * (1 + crit * 1.0) * exp_speed  # PoE2 base crit bonus +100%
        check("reconcile: DPS = avg hit x (1 + crit x 100%) x speed", abs(s0["TotalDPS"] - exp_dps) / exp_dps < 0.01,
              f"PoB {s0['TotalDPS']} vs {exp_dps:.2f} (avg {avg:.2f}, crit {crit*100:.1f}%)")
        out["reconcile"] = {"pob": s0, "breakdown": bd, "expected": {"min": exp_min, "max": exp_max, "speed": exp_speed, "dps": exp_dps}}

        # per stat set hit multipliers
        for idx, mult, label in ((2, 0.31, "Sand-Enhanced"), (3, 2.18, "Blood-Enhanced")):
            t.eval_lua("local g = build.skillsTab.socketGroupList[build.mainSocketGroup].gemList[1]; g.statSet = g.statSet or {}; "
                       f"g.statSetCalcs = g.statSetCalcs or {{}}; g.statSet.CyclonePlayer = {idx}; g.statSetCalcs.CyclonePlayer = {idx}", recalc=True)
            si = stats(t)
            check(f"reconcile: {label} hit = (81-190) x {mult}", abs(si["MainHand.PhysicalMin"] - WMIN * mult) < 0.6 and abs(si["MainHand.PhysicalMax"] - WMAX * mult) < 0.6,
                  f"PoB {si['MainHand.PhysicalMin']}-{si['MainHand.PhysicalMax']} vs {WMIN*mult:.2f}-{WMAX*mult:.2f}")
        t.eval_lua("local g = build.skillsTab.socketGroupList[build.mainSocketGroup].gemList[1]; g.statSet.CyclonePlayer = 1; g.statSetCalcs.CyclonePlayer = 1", recalc=True)

        # ---------------------------------------------------------------- 2. supports
        def run_support(name, cfg, expect, expect_speed, note, base_supports):
            t.set_config(values={**BASE_CFG, **cfg}, custom_mods=ATTRS)
            t.set_skills([{"skill": "Cyclone", "level": 20, "supports": base_supports}])
            b = stats(t)
            r = t.set_skills([{"skill": "Cyclone", "level": 20, "supports": base_supports + [name]}])
            active = r["groups"][r["mainSocketGroup"] - 1]["activeSkills"][0]  # weapons add their own groups first
            applied = name in active["appliedSupports"]
            w = stats(t)
            ratio = w["TotalDPS"] / b["TotalDPS"] if b["TotalDPS"] else None
            sratio = w["Speed"] / b["Speed"] if b["Speed"] else None
            rec = {"support": name, "applied": applied, "config": cfg, "baseline": base_supports, "dpsBefore": b["TotalDPS"],
                   "dpsAfter": w["TotalDPS"], "ratio": round(ratio, 4) if ratio else None, "speedRatio": round(sratio, 4) if sratio else None,
                   "expected": round(expect, 4) if expect else None, "note": note}
            out["supports"].append(rec)
            check(f"support {name} applied", applied, f"applied supports: {active['appliedSupports']}")
            if expect is not None and ratio is not None:
                check(f"support {name} DPS x{expect:.3f}", abs(ratio / expect - 1) < 0.01, f"{b['TotalDPS']} -> {w['TotalDPS']} (x{ratio:.4f}); {note}")
            if expect_speed is not None and sratio is not None:
                check(f"support {name} speed x{expect_speed:.2f}", abs(sratio - expect_speed) < 0.005, f"{b['Speed']} -> {w['Speed']}")
            t.set_config(reset=list(cfg.keys())) if cfg else None

        for name, cfg, expect, es, note in SUPPORTS:
            run_support(name, cfg, expect, es, note, [])
        for name, cfg, expect, es, note in RAGE_SUPPORTS:
            run_support(name, cfg, expect, es, note, ["Rage II"])
        # Rage II itself: 30 Rage = 30% more attack damage
        run_support("Rage II", {"multiplierRage": 30}, 1.30, 1.0, "Rage: 1% more attack damage per Rage, 30 Rage", [])

        for name in UNMAPPED:
            run_support(name, {}, 1.0, 1.0, "no stat map in PoB; account for it with extra_more", [])

        # ---------------------------------------------------------------- 3. dual wield
        bases = t.search_items("", kind="base", item_type="One Hand Sword", limit=1)["items"]
        one_hand = bases[0]["name"]
        t.set_config(values=BASE_CFG, custom_mods=ATTRS)
        t.equip_item("Weapon 1", item_text=f"Rarity: Normal\n{one_hand}")
        t.set_skills([{"skill": "Cyclone", "level": 20}])
        single = stats(t)
        single_parts = t.rotation_dps("cyclone", setup_s=1)["parts"]
        t.equip_item("Weapon 2", item_text=f"Rarity: Normal\n{one_hand}")
        dual = stats(t)
        mh = t.get_stats(preset="", keys=["MainHand.Speed", "OffHand.Speed", "MainHand.TotalDPS", "OffHand.TotalDPS"])["stats"]
        aps = bases[0]["weapon"]["AttackRateBase"]
        check("dual wield: 35% less attack speed per hand", abs(mh["MainHand.Speed"] - aps * 3.3 * 0.65) < 0.01,
              f"{one_hand} APS {aps}: one sword {single['Speed']} (= {aps}x3.3), dual main hand {mh['MainHand.Speed']} = {aps}x3.3x0.65 = {aps*3.3*0.65:.3f}; "
              f"both hands hit: total {dual['TotalDPS']} = MH {mh.get('MainHand.TotalDPS')} + OH {mh.get('OffHand.TotalDPS')}")
        parts = t.rotation_dps("cyclone", setup_s=1)["parts"]
        check("dual wield: waves and disks hit with both weapons", all(p["weapons"] == 2 and abs(p["dps"] / (2 * p["perHit"] * p["perSecond"] * p["hitsPerTarget"]) - 1) < 0.002
              for p in (parts["wave"], parts["disk"])), str(parts))
        one, two = (p["bleed"]["applications"] / p["wave"]["perSecond"] for p in (single_parts, parts))
        check("dual wield: Bleeding counts the waves of both weapons", abs(two / one - 2) < 0.02, f"{one:.2f} -> {two:.2f} per wave rate")
        out["dualWield"] = {"weapon": one_hand, "aps": aps, "single": single, "dual": dual, "hands": mh}

        # ---------------------------------------------------------------- 4. weapon sets
        t.new_build("Duelist", ascendancy="Master at Arms", level=90)
        t.alloc_nodes(["Manifold Master"])  # "Gain an additional Weapon Set"
        t.set_config(values=BASE_CFG, custom_mods=ATTRS)
        t.set_skills([{"skill": "Cyclone", "level": 20}])
        ws = t.weapon_sets(items=[{"set": 1, "slot": "Weapon 1", "item_text": f"Rarity: Normal\n{one_hand}"},
                                  {"set": 1, "slot": "Weapon 2", "item_text": f"Rarity: Normal\n{one_hand}"},
                                  {"set": 2, "slot": "Weapon 1", "item_text": SWORD_2H}])
        s_set1 = stats(t)
        main = next(g["index"] for g in ws["skillGroups"] if g["main"])
        ws2 = t.weapon_sets(skill_groups=[{"group": main, "sets": [2]}])
        s_set2 = stats(t)
        check("weapon sets: Manifold Master gives 3 sets", ws["weaponSetCount"] == 3, f"weaponSetCount {ws['weaponSetCount']}")
        check("weapon sets: group bound to set 2 uses the 2H sword", ws2["calcWeaponSet"] == 2 and abs(s_set2["Speed"] - WAPS * 3.3) < 0.01,
              f"active set {ws2['activeSet']}, calc set {ws2['calcWeaponSet']}; speed set1 (dual {one_hand}) {s_set1['Speed']} -> set2 (Greatsword) {s_set2['Speed']}")
        ws3 = t.weapon_sets(skill_groups=[{"group": main, "sets": [1, 2, 3]}], active_set=1)
        r = t.alloc_nodes(["Overwhelm"], weapon_set=2)
        pts = r["points"]
        check("weapon sets: weapon-set passive points are counted per set", pts["weaponSet2Used"] > 0 and pts["weaponSet1Used"] == 0,
              f"set1 {pts['weaponSet1Used']}, set2 {pts['weaponSet2Used']}, max per set {pts['weaponSetMax']}")
        out["weaponSets"] = {"afterEquip": ws, "boundToSet2": ws2, "allSets": ws3, "points": pts}

        # ---------------------------------------------------------------- 5. Melee/Area modifiers and elemental ground
        t.new_build("Duelist", level=90)
        t.equip_item("Weapon 1", item_text=SWORD_2H)
        t.set_config(values=BASE_CFG, custom_mods=ATTRS)
        t.set_skills([{"skill": "Cyclone", "level": 20}])
        plain = stats(t)["TotalDPS"]
        for mod in ("Melee", "Area"):
            t.set_config(custom_mods=ATTRS + f"\n100% increased {mod} Damage")
            r = stats(t)["TotalDPS"] / plain
            check(f"100% increased {mod} Damage doubles Cyclone", abs(r - 2) < 0.02, f"x{r:.3f}")
        t.set_config(custom_mods=ATTRS, values={**BASE_CFG, "enemyLightningResist": 0, "cycloneElement": "Lightning"})
        r = stats(t)["TotalDPS"] / plain
        check("Shocked Ground adds 50% as Lightning to the spin (native in 0.27)", abs(r - 1.5) < 0.02, f"x{r:.3f}")
        t.set_config(reset=["cycloneElement"])

        # ---------------------------------------------------------------- 6. rotation_dps
        a = t.cyclone_dps(disk_hits_per_target=2, setup_s=1, setup_dps=100)
        b = t.rotation_dps("cyclone", setup_s=1, setup_dps=100, parts={"disk": {"hits": 2}})
        check("rotation: cyclone_dps is rotation_dps with the cyclone profile", a["rotationAverageDps"] == b["rotationAverageDps"],
              f"{a['rotationAverageDps']} vs {b['rotationAverageDps']}")
        p = b["parts"]
        exp = p["wave"]["perHit"] / 0.62
        check("rotation: wave = hit x 1/0.62 s", abs(p["wave"]["dps"] - exp) / exp < 0.001, f"{p['wave']['dps']} vs {exp:.1f}")
        exp = p["disk"]["perHit"] / 0.333 * 2
        check("rotation: disk = hit x 1/0.333 s x 2, max 8 hits", abs(p["disk"]["dps"] - exp) / exp < 0.002 and p["disk"]["maxHitsPerTarget"] == 8,
              f"{p['disk']['dps']} vs {exp:.1f}, max {p['disk']['maxHitsPerTarget']}")
        total = sum(x["dps"] for x in p.values())
        exp = (total * 6 + 100 + p["bleed"]["dps"] * 1) / 7
        check("rotation: average over 1 s setup + 6 s window + Bleeding tail", abs(b["rotationAverageDps"] - exp) < 0.5, f"{b['rotationAverageDps']} vs {exp:.1f}")
        before = t.list_config_options(only_set=True, limit=500)["options"]
        s = t.rotation_dps("cyclone", scenario="boss")
        check("rotation: a scenario changes the result and restores the config",
              s["rotationAverageDps"] != b["rotationAverageDps"] and t.list_config_options(only_set=True, limit=500)["options"] == before,
              f"boss {s['rotationAverageDps']}")
        def rejected(**kwargs) -> str:
            try:
                t.rotation_dps(**{"profile": "cyclone", **kwargs})
            except PobError as exc:
                return str(exc)
            return ""
        for name, kwargs in {"part": {"parts": {"disks": {"hits": 2}}}, "mode": {"modes": ["both"]}, "applies_to": {"extra_more": [{"more_pct": 5, "applies_to": ["x"]}]},
                             "config option": {"config": {"multiplierRagee": 1}}, "surface": {"surface": "wet"}, "cycle": {"setup_s": 9, "cycle_s": 5}}.items():
            message = rejected(**kwargs)
            check(f"rotation: a wrong {name} is rejected", bool(message), message)
        check("rotation: the build is unchanged after errors", stats(t)["TotalDPS"] == plain, f"{stats(t)['TotalDPS']} vs {plain}")
        boss = t.rotation_dps("cyclone", scenario="boss", setup_s=1.5)
        check("rotation: Rage without a source is reported", any("multiplierRage" in w for w in boss["warnings"]), str(boss["warnings"]))
        check("rotation: a banner the build lacks is reported", any("bannerPlanted" in w for w in boss["warnings"]), str(boss["warnings"]))
        opening = t.rotation_dps("cyclone", scenario="boss_opening")
        check("rotation: opening adds nothing for what the build lacks", opening["assumptions"]["extraMore"] == [] and not opening["rotation"]["overhead"],
              str(opening["assumptions"]) + str(opening["rotation"]["overhead"]))
        message = rejected(uptime={"multiplierRage": 0.5})
        check("rotation: a wrong uptime is rejected", "on/off" in message, message)
        # any other skill needs only data: an inline profile
        t.set_skills([{"skill": "Engage", "level": 20}])
        e = t.rotation_dps({"skill_id": "EngagePlayer", "parts": [{"name": "hit", "stat_set": 1, "output": "TotalDPS"},
                                                                   {"name": "blast", "stat_set": 2, "output": "AverageDamage", "interval_s": 2}]}, window_s=4)
        exp = stats(t)["TotalDPS"] + e["parts"]["blast"]["perHit"] / 2
        check("rotation: inline profile for another skill", abs(e["rotationAverageDps"] - exp) < 1, f"{e['rotationAverageDps']} vs {exp:.1f}")
        t.new_build("Sorceress", level=90)
        t.set_skills([{"skill": "Fireball", "level": 20, "supports": ["Burgeon II"]}])
        t.set_config(values={"multiplierChannelling": 2})
        got = t.rotation_dps({"skill_id": "FireballPlayer", "parts": [{"name": "hit", "stat_set": 1, "output": "TotalDPS"}]}, window_s=6)
        check("rotation: no ramp-up for a support PoB rejects", got["assumptions"]["extraMore"] == [] and got["rotationAverageDps"] > 0, str(got["assumptions"]["extraMore"]))
        # a combo skill (two normal strikes, then a third at half speed) with the profile of the skill's rotation-profiles.md
        t.new_build("Monk", level=90)
        staff = "Rarity: Rare\nTest Staff\nStriking Quarterstaff\nItem Level: 80\n100% increased Physical Damage\nAdds 20 to 40 Physical Damage"
        t.set_skills([{"skill": "Ice Strike", "level": 20}])
        combo = {"skill_id": "IceStrikePlayer", "window_s": 1, "parts": [
            {"name": "normal", "stat_set": 1, "output": "TotalDPS", "interval_s": 1, "hits": 0.5},
            {"name": "third", "stat_set": 2, "output": "TotalDPS", "interval_s": 1, "hits": 0.5}], "scenarios": {"boss": {}}}
        single = {"skill_id": "IceStrikePlayer", "window_s": 1, "parts": [{"name": "hit", "stat_set": 1, "output": "TotalDPS"}]}
        select = "local g = build.skillsTab.socketGroupList[build.mainSocketGroup].gemList[1]; g.statSet = g.statSet or {}; g.statSet[g.gemData.grantedEffect.id] = %d; return 1"
        for label, extra in (("", ""), (" +25% attack speed", "\n25% increased Attack Speed")):
            t.equip_item("Weapon 1", item_text=staff + extra)
            sets = {}
            for i in (2, 1):
                t.eval_lua(select % i, recalc=True)
                sets[i] = t.get_stats(preset="", keys=["TotalDPS", "AverageDamage", "Speed"])["stats"]
            exp = (2 * sets[1]["AverageDamage"] + sets[2]["AverageDamage"]) / (2 / sets[1]["Speed"] + 1 / sets[2]["Speed"])
            got = t.rotation_dps(combo, scenario="boss")["rotationAverageDps"]
            check(f"rotation: combo profile = (2 x hit1 + hit2) / (2 / speed1 + 1 / speed2){label}", abs(got / exp - 1) < 0.005, f"{got} vs {exp:.1f}")
        got = t.rotation_dps(single)["rotationAverageDps"]
        check("rotation: one-part profile = TotalDPS", abs(got - sets[1]["TotalDPS"]) < 0.5, f"{got} vs {sets[1]['TotalDPS']}")

        # the example of the skill: its numbers must come out of the box
        t.load_build(pob_code=EXAMPLE.read_text(encoding="utf-8").strip())
        for scenario, surface, exp in (("boss_opening", "shocked", 768977.1), ("boss", "shocked", 840966.7), ("clear", "shocked", 896134.8), ("pessimistic_boss", None, 360168.8)):
            got = t.rotation_dps("cyclone", scenario=scenario, surface=surface)["rotationAverageDps"]
            check(f"skill example: {scenario}", abs(got - exp) <= 0.5, f"{got} vs {exp}")
        exported = t.export_code()["code"]
        all_stats = t.get_stats("all")
        rotation = t.rotation_dps("cyclone", scenario="boss_opening", surface="shocked")
        check("rotation: the build is not recalculated and not changed", rotation["summary"]["TotalDPS"] == round(all_stats["stats"]["TotalDPS"], 1)
              and t.get_stats("all") == all_stats and t.export_code()["code"] == exported, str(rotation["summary"]))
        t.eval_lua("build.characterLevel = 94 return 1")
        stale = t.rotation_dps("cyclone", scenario="boss")["summary"]
        check("rotation: a change made by eval_lua is in the summary", stale["Life"] == t.get_stats(keys=["Life"])["stats"]["Life"] != rotation["summary"]["Life"], str(stale))
        t.load_build(pob_code=EXAMPLE.read_text(encoding="utf-8").strip())
        check("rotation: no idle option in the example", not any("no effect" in w for w in t.rotation_dps("cyclone", scenario="boss")["warnings"]), "")
        opening = t.rotation_dps("cyclone", scenario="boss_opening")
        p = opening["parts"]
        check("rotation: waves scale with the attack speed modifiers of the spin", p["wave"]["speedFactor"] == p["spin"]["speedFactor"] > 1
              and abs(p["wave"]["perSecond"] - p["spin"]["speedFactor"] / 0.62) < 0.01, str({k: (v["speedFactor"], v.get("perSecond")) for k, v in p.items()}))
        # overhead in multiples of one use of the skill: 0.5 uses last 0.5 / Speed
        lasting = {"skill_id": "CyclonePlayer", "window_s": 6, "parts": [{"name": "spin", "stat_set": 1, "output": "TotalDPS"}],
                   "scenarios": {"boss": {"overhead": [{"name": "pause", "use_times": 0.5}]}}}
        got = t.rotation_dps(lasting, scenario="boss")["rotation"]["overhead"]["pause"]
        exp = 0.5 / t.get_stats(preset="", keys=["Speed"])["stats"]["Speed"]
        check("rotation: overhead in use_times", abs(got - exp) < 0.001, f"{got} vs {exp:.4f}")
        full, none = (t.rotation_dps("cyclone", scenario="boss_opening", surface=x)["rotationAverageDps"] for x in ("shocked", "none"))
        half = t.rotation_dps("cyclone", scenario="boss_opening", surface="shocked", surface_chance=50)["rotationAverageDps"]
        check("rotation: surface_chance weights the time on the surface", none < half < full and abs(half - (full + none) / 2) < 0.002 * full, f"{half} vs {full} / {none}")
        check("rotation: opening averages Rage over 20 s", opening["assumptions"]["opening"]["config"]["multiplierRage"] == 30 * (1 - 30 / 4 / 40), str(opening["assumptions"]["opening"]))
        check("rotation: opening averages Burgeon over 6 s", {"name": "Burgeon II ramp-up", "more_pct": round((130 / 140 - 1) * 100, 2)} in opening["assumptions"]["extraMore"], str(opening["assumptions"]["extraMore"]))
        off = t.rotation_dps("cyclone", scenario="boss_opening", config={"momentumDamage": False})
        check("rotation: config switches a ramp-up off", [e["name"] for e in off["assumptions"]["extraMore"]] == ["Burgeon II ramp-up"], str(off["assumptions"]["extraMore"]))
        check("rotation: overhead extends the setup", abs(opening["rotation"]["setupS"] - opening["rotation"]["setup"]["seconds"] - sum(opening["rotation"]["overhead"].values())) < 0.002, str(opening["rotation"]))
        long = t.rotation_dps("cyclone", scenario="boss")
        check("rotation: a long fight restarts Burgeon and has the overhead of every cycle",
              any(e["name"] == "Burgeon II ramp-up" for e in long["assumptions"]["extraMore"]) and long["rotation"]["overhead"] == opening["rotation"]["overhead"],
              str(long["assumptions"]["extraMore"]) + str(long["rotation"]["overhead"]))
        # ramp-ups do not depend on opening_s or overhead
        profile = json.loads(CYCLONE.read_text(encoding="utf-8"))
        ramps = opening["assumptions"]["extraMore"]
        for name, keys in {"without opening_s": ["opening_s"], "without overhead": ["overhead"], "without both": ["opening_s", "overhead"]}.items():
            bare = {**profile, "scenarios": {"boss": {k: v for k, v in profile["scenarios"]["boss"].items() if k not in keys}}}
            got = t.rotation_dps(bare, scenario="boss")["assumptions"]["extraMore"]
            check(f"rotation: ramp-ups {name}", len(ramps) == 2 and got == ramps, f"{got} vs {ramps}")
        got = t.rotation_dps(bare, scenario="boss", config={"momentumDamage": False, "multiplierChannelling": 1.5})["assumptions"]["extraMore"]
        check("rotation: no ramp-up for Momentum off and a Burgeon average of the user", got == [], str(got))
        expected = t.rotation_dps(bare, scenario="boss")["rotationAverageDps"]
        for name, extra in {"every part": {}, "one part": {"applies_to": ["spin"]}}.items():
            given = t.rotation_dps(bare, scenario="boss", extra_more=[{"name": "burgeon by hand", "more_pct": -7.14, **extra}])
            check(f"rotation: a manual ramp-up of {name} replaces the calculated one, with a warning",
                  abs(given["rotationAverageDps"] / expected - 1) < 1e-4 and any("burgeon by hand" in w for w in given["warnings"]),
                  f"{given['rotationAverageDps']} vs {expected}; {given['warnings']}")
        plain = t.rotation_dps(bare, scenario="boss", modes=[], setup_s=1, cycle_s=17)  # 6 s window + 10 s plain phase
        ramp = (1 - 0.0714) * (1 + ramps[1]["more_pct"] / 100)
        exp = plain["parts"]["spin"]["dps"] * (6 + 10 / ramp) / 17
        check("rotation: supports stay ramped up in the plain phase", abs(plain["rotationAverageDps"] / exp - 1) < 1e-3, f"{plain['rotationAverageDps']} vs {exp:.1f}")
        check("rotation: the Bleeding condition does not change the example", round(t.rotation_dps("cyclone", scenario="boss_opening", surface="shocked", config={"conditionEnemyBleeding": False})["rotationAverageDps"]) == 768977, "")
        bleed = t.compare_variants(profile="cyclone", scenarios=["boss_opening"], surface="shocked", variants=[
            {"name": "Bloodletting", "nodes": {"add": [54990]}},
            {"name": "Bloodletting, enemy not Bleeding", "nodes": {"add": [54990]}, "config": {"conditionEnemyBleeding": False}}])
        gain = {r["name"]: r["changePercent"]["boss_opening"] for r in bleed["variants"]}
        check("rotation: spin and disks count the Bleeding of the waves", gain["Bloodletting"] > gain["Bloodletting, enemy not Bleeding"] > 0, str(gain))
        share = lambda **kw: t.rotation_dps("cyclone", scenario="boss", **kw)["rotationAverageDps"]
        on, off, mixed, config = share(uptime={"bannerPlanted": 1}), share(uptime={"bannerPlanted": 0}), share(), share(config={"bannerPlanted": False})
        # not exactly linear: the banner adds attack speed, so the cycle is a little longer while it is down
        check("rotation: uptime weights both states", on > off and abs(mixed - (0.75 * on + 0.25 * off)) < 0.005 * on, f"{mixed} vs {on} / {off}")
        check("rotation: an explicit config value beats the uptime of the scenario", abs(config - off) < 1, f"{config} vs {off}")
    finally:
        t.engine.close()

    if "--json" in sys.argv:
        path = Path(sys.argv[sys.argv.index("--json") + 1])
        path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("written", path)
    print(f"\n{len(out['checks']) - len(failures)}/{len(out['checks'])} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
