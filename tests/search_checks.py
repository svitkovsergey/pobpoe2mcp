"""Checks of compare_variants, optimize_tree and the item check on the example build of the skill.

    uv run python tests/search_checks.py

Every value must equal the one that the normal tools give for the same change, and the build must stay as it was.
Exit code 0 when every check passes.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from pob_mcp import PobError
from pob_mcp.tools import PobTools

EXAMPLE = Path(__file__).parents[1] / "skills/poe2-build/assets/cyclone-final_95.pob.txt"
SCENARIO = {"profile": "cyclone", "surface": "shocked"}
STATS = ["Life", "TotalEHP", "FireResist", "ColdResist", "LightningResist", "ChaosResist"]


def main() -> int:
    failures = []

    def check(name: str, ok: bool, detail: object = "") -> None:
        print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail != "" else ""))
        if not ok:
            failures.append(name)

    t = PobTools()

    def load() -> None:
        t.load_build(pob_code=EXAMPLE.read_text(encoding="utf-8").strip())

    def state() -> list:
        """Everything a trial could change."""
        xml = t.engine.call("save_build_xml")["xml"]
        return [sorted(re.split(r"[\n,]", xml)), t.get_stats("all"), t.list_items(raw=True), t.get_skills(), t.weapon_sets(),
                t.get_tree(ids=True), t.list_config_options(only_set=True, limit=999)]

    def measured(scenario: str, **kwargs) -> tuple:
        value = t.rotation_dps(scenario=scenario, **SCENARIO, **kwargs)["rotationAverageDps"]
        stats = t.get_stats(preset="", keys=STATS)["stats"]
        return value, stats

    try:
        # ---------------------------------------------------------------- 1. compare_variants
        load()
        before = state()
        skills = t.get_skills()
        main_group = skills["groups"][skills["mainSocketGroup"] - 1]
        support = main_group["gems"][-1]["name"]
        belt = next(i["name"] for i in t.search_items(kind="unique", item_type="Belt", limit=1)["items"])
        notable = t.search_nodes(type="notable", unallocated_only=True, limit=1)["nodes"][0]["id"]
        leaf = t.get_tree()["notables"][0]["id"]
        variants = [
            {"name": "support", "supports": [{"replace": support, "with": "Magnified Area II"}]},
            {"name": "no support", "supports": [{"replace": support}]},
            {"name": "belt", "items": {"Belt": belt}},
            {"name": "no helmet", "items": {"Helmet": "none"}},
            {"name": "config", "config": {"bannerPlanted": False}},
            {"name": "nodes", "nodes": {"add": [notable], "remove": [leaf]}},
            {"name": "all", "supports": [{"replace": support}], "items": {"Belt": belt}, "nodes": {"remove": [leaf]}},
        ]
        bad = [{"name": "bad gem", "supports": [{"replace": "Nope", "with": "Heft"}]}, {"name": "bad item", "items": {"Belt": "Nope"}},
               {"name": "bad option", "config": {"nope": 1}}, {"name": "bad node", "nodes": {"add": [999999]}}, {"name": "bad key", "gems": []},
               {"name": "nodes as a list", "nodes": [notable]}]
        res = t.compare_variants(variants + bad, scenarios=["boss", "clear"], **SCENARIO)
        check("compare: the build is unchanged", state() == before)
        check("compare: bad variants do not stop the others", {v["name"] for v in res["failed"]} == {v["name"] for v in bad} and len(res["variants"]) == len(variants),
              [v["error"] for v in res["failed"]])
        rows = {v["name"]: v for v in res["variants"]}
        order = [v["values"]["boss"] for v in res["variants"]]
        check("compare: sorted by the first scenario", order == sorted(order, reverse=True), order)
        check("compare: the base is the loaded build", (res["base"]["values"]["boss"], res["base"]["stats"]) == measured("boss"), res["base"]["values"])

        def replace_support(name: str | None) -> None:
            gems = [{k: g[k] for k in ("name", "level", "quality")} for g in main_group["gems"] if g["name"] != support]
            t.eval_lua("local st, n = build.skillsTab, build.mainSocketGroup; KEEP = { st, st.socketGroupList[n], n } return 1")
            t.set_skills([{"gems": gems + ([name] if name else [])}], replace=False)
            t.eval_lua("local st, group, n = unpack(KEEP); group.gemList = table.remove(st.socketGroupList).gemList "
                       "st:ProcessSocketGroup(group) build.mainSocketGroup = n return 1", recalc=True)

        by_hand = {
            "support": lambda: replace_support("Magnified Area II"),
            "no support": lambda: replace_support(None),
            "belt": lambda: t.equip_item("Belt", unique=belt),
            "no helmet": lambda: t.equip_item("Helmet"),
            "config": lambda: t.set_config({"bannerPlanted": False}),
            "nodes": lambda: (t.dealloc_nodes([leaf]), t.alloc_nodes([notable])),
            "all": lambda: (t.dealloc_nodes([leaf]), t.equip_item("Belt", unique=belt), replace_support(None)),
        }
        for name, change in by_hand.items():
            load()
            change()
            extra = {"config": {"bannerPlanted": False}} if name == "config" else {}
            expected = measured("boss", **extra)
            check(f"compare: '{name}' equals the normal tools", (rows[name]["values"]["boss"], rows[name]["stats"]) == expected, f"{rows[name]['values']} vs {expected[0]}")
        check("compare: unsupported mods are reported", all(isinstance(line, str) for line in rows["belt"].get("unsupportedMods", [])), rows["belt"])

        load()
        many = t.compare_variants([{"name": str(i), "config": {"multiplierRage": i}} for i in range(60)], stats=["Life"])
        check("compare: no drift after 60 variants, ranked by a stat", state() == before and many["rankedBy"] == "TotalDPS" and many["base"]["values"]["TotalDPS"] == round(before[1]["stats"]["TotalDPS"], 1),
              many["base"]["values"])
        try:
            t.compare_variants([{"name": "x"}], stats=["Nope"])
            check("compare: an unknown stat is rejected", False)
        except PobError as exc:
            check("compare: an unknown stat is rejected", "Nope" in str(exc), exc)

        # nothing of a variant may reach the next one, not even another attribute on a node that stays allocated
        load()
        allocated = t.get_tree(ids=True)["allocatedIds"]
        node = next(n["id"] for n in t.search_nodes("Dexterity", type="normal", limit=999)["nodes"] if n["name"] == "Dexterity" and n["id"] in allocated)
        gone = [n["id"] for n in t.dealloc_nodes([node])["results"][0]["removed"]]
        load()
        rage = {"name": "rage", "config": {"multiplierRage": 10}}
        keys = [*STATS, "Str", "Dex", "Int"]
        alone = t.compare_variants([rage], stats=keys)
        mixed = t.compare_variants([{"name": "re-allocated", "nodes": {"remove": [node], "add": [node, *gone]}}, rage, {"name": "no helmet", "items": {"Helmet": "none"}},
                                    {"name": "nothing", "items": {}, "nodes": {"add": []}}], stats=keys)
        rows = {row["name"]: row for row in mixed["variants"]}
        check("compare: a changed attribute node stays in its variant", rows["re-allocated"]["stats"] != alone["base"]["stats"] and rows["rage"] == alone["variants"][0], rows["rage"]["stats"])
        check("compare: a variant without changes equals the base", all(rows["nothing"][k] == mixed["base"][k] for k in ("values", "stats")), rows["nothing"]["stats"])
        banner = t.compare_variants([{"name": "off", "config": {"bannerPlanted": False}}], profile="cyclone", scenarios=["boss"], rotation_args={"uptime": {"bannerPlanted": 0.5}})
        expected = t.rotation_dps(profile="cyclone", scenario="boss", config={"bannerPlanted": False})["rotationAverageDps"]
        check("compare: the config of a variant wins over uptime", [v["values"]["boss"] for v in banner["variants"]] == [expected], banner)

        # ---------------------------------------------------------------- 2. optimize_tree
        load()
        tree = t.get_tree()
        used = tree["points"]["used"]
        keep, ban = tree["notables"][0], tree["notables"][1]
        task = {**SCENARIO, "scenario": "boss", "points": used - 8, "required": [keep["id"]], "forbidden": [ban["name"]],
                "floors": {"Life": 3000}, "evaluations": 3000}
        plan = t.optimize_tree(**task)
        check("optimize: the build is unchanged without apply", state() == before)
        check("optimize: 'before' is the loaded build", plan["before"]["damage"] == measured("boss")[0], plan["before"])
        applied = t.optimize_tree(**task, apply=True)
        check("optimize: the same call gives the same tree", all(plan[k] == applied[k] for k in ("after", "branches", "attributesChanged", "evaluations")), plan["after"])
        value, stats = measured("boss")
        check("optimize: the prediction is the result", value == plan["after"]["damage"] and all(plan["after"][k] == v for k, v in stats.items()), f"{value} {stats}")
        now = t.get_tree(ids=True)
        names = {n["id"] for n in now["notables"]}
        check("optimize: points, required and forbidden", now["points"]["used"] == plan["after"]["points"] <= used - 8 and keep["id"] in names and ban["id"] not in names, now["points"])
        check("optimize: ascendancy and jewel sockets", now["ascendancyNodes"] == tree["ascendancyNodes"]
              and {s["id"] for s in now["jewelSockets"]} <= {s["id"] for s in tree["jewelSockets"]}, now["jewelSockets"])
        limits = t.get_stats(preset="attributes", keys=["SpiritUnreserved"])["stats"]
        check("optimize: floors, attributes and Spirit", plan["unmet"] == [] and stats["Life"] >= 3000 and limits["SpiritUnreserved"] >= 0
              and all(stats[k] >= before[1]["stats"][k] for k in STATS[2:]) and all(limits[a] >= limits["Req" + a] for a in ("Str", "Dex", "Int")), limits)
        check("optimize: not worse than its start", plan["after"]["score"] >= plan["start"]["score"], f"{plan['start']['score']} -> {plan['after']['score']}")
        load()
        by_stat = t.optimize_tree(weights={"damage": 1}, evaluations=3000, apply=True)
        got = t.get_stats(preset="", keys=["TotalDPS"])["stats"]["TotalDPS"]
        check("optimize: by a stat, without a profile", round(got, 1) == by_stat["after"]["damage"] >= by_stat["before"]["damage"], f"{by_stat['before']['damage']} -> {got}")
        for name, kwargs in {"a wrong required node": {"required": ["Nope"]}, "a wrong weight": {"weights": {"Nope": 1}}, "a wrong floor": {"floors": {"Nope": 1}}, "FullDPS": {"stat": "FullDPS"},
                             "a shared name": {"required": ["Attack Damage"]},
                             "too few evaluations": {"evaluations": 1}}.items():
            try:
                t.optimize_tree(**kwargs)
                check(f"optimize: {name} is rejected", False)
            except PobError as exc:
                check(f"optimize: {name} is rejected", True, exc)

        # ---------------------------------------------------------------- 3. mods that cannot exist
        load()

        def item_warnings(slot: str, base: str, *mods: str, level: int = 100, rarity: str = "RARE") -> list[str]:
            text = "\n".join((f"Rarity: {rarity}", "Test Item", base, f"Item Level: {level}", "Implicits: 0", *mods))
            return [w for w in t.equip_item(slot, text)["warnings"] if w.startswith(f"{slot}: ")]

        check("items: the example build is clean", not [w for w in t.list_items()["warnings"] if "tier" in w or "fixes" in w or "cannot roll" in w])
        jewel = "Jewel 2491"
        for name, want, args in (
            ("a legal jewel", "", (jewel, "Ruby", "12% increased Attack Damage", "12% increased Melee Damage")),
            ("a legal hybrid and plain line", "", ("Weapon 1", "Greatsword", "120% increased Physical Damage", "55% increased Physical Damage", "+100 to Accuracy Rating")),
            ("three prefixes in one line", "", ("Body Armour", "Vile Robe", "+28 to maximum Energy Shield", "190% increased Energy Shield", "+45 to maximum Life")),
            ("three prefixes, two of them hybrid", "", ("Body Armour", "Evangelist Garb", "59% increased Evasion and Energy Shield", "+33 to maximum Life", "+15 to Evasion Rating",
                                                        "+8 to maximum Energy Shield", "+56 to Spirit")),
            ("a sum above every tier", "above the highest tier", ("Body Armour", "Vile Robe", "400% increased Energy Shield", "+45 to maximum Life")),
            ("a value above every tier", "above the highest tier", (jewel, "Ruby", "13% increased Attack Damage")),
            ("a range above every tier", "above the highest tier", ("Weapon 1", "Greatsword", "Adds 53 to 92 Physical Damage")),
            ("a mod of another base", "cannot roll on", ("Amulet", "Crimson Amulet", "30% increased Movement Speed")),
            ("four suffixes", "4 suffixes", ("Amulet", "Crimson Amulet", "+20% to Fire Resistance", "+20% to Cold Resistance", "+20% to Lightning Resistance", "+20 to Dexterity")),
            ("two prefixes on a magic item", "2 prefixes", ("Amulet", "Crimson Amulet", "+40 to maximum Life", "+35 to Spirit")),
        ):
            rarity = "MAGIC" if "magic" in name else "RARE"
            got = item_warnings(*args, rarity=rarity)
            check(f"items: {name}", (len(got) == 1 and want in got[0]) if want else not got, got)
        armour = ("Body Armour", "Thane Mail", "+46% of Armour also applies to Elemental Damage")
        check("items: a tier above the item level", not item_warnings(*armour, level=81) and "needs item level 81" in "".join(item_warnings(*armour, level=80)))
        check("items: list_items repeats it", any("needs item level 81" in w for w in t.list_items()["warnings"]))

        # ---------------------------------------------------------------- 4. failed calls, item sets, slots, nodes
        load()
        for name, call in {
            "a class with another class's ascendancy": lambda: t.set_character(class_name="Warrior", ascendancy="Master at Arms"),
            "a class with a bad level": lambda: t.set_character(class_name="Warrior", level=0),
            "new_build with a bad ascendancy": lambda: t.new_build("Warrior", "Master at Arms", 90),
            "weapon_sets with a bad active_set": lambda: t.weapon_sets(items=[{"set": 1, "unique": "Hrimnor's Hymn"}], active_set=5),
            "set_skills with a bad main_group": lambda: t.set_skills([{"skill": "Earthquake"}], main_group=3),
            "set_skills with an unknown key": lambda: t.set_skills([{"skill": "Cyclone", "support": ["Heft"]}]),
            "set_skills with an unknown gem key": lambda: t.set_skills([{"gems": [{"name": "Cyclone", "lvl": 3}]}]),
            "weapon_sets with an unknown item key": lambda: t.weapon_sets(items=[{"set": 2, "slots": "Weapon 1", "unique": "Hrimnor's Hymn"}]),
            "weapon_sets with an unknown skill_groups key": lambda: t.weapon_sets(skill_groups=[{"group": 1, "sets": [1], "active": True}]),
        }.items():
            try:
                call()
                check(f"rejected: {name}", False)
            except PobError as exc:
                check(f"rejected: {name}, the build is unchanged", state() == before, exc)

        load()
        copy = "build.itemsTab:CopyItemSet(build.itemsTab.activeItemSetId, 'Copy') build.treeTab:CopyTree(1, 'Copy') return 1"
        t.eval_lua(copy)
        t.load_build(xml=t.engine.call("save_build_xml")["xml"])
        other = ("local it, spec = build.itemsTab, build.treeTab.specList[2] local jewels, nodes, items = 0, 0, 0 "
                 "for _, id in pairs(spec.jewels) do if id ~= 0 then jewels = jewels + 1 end end "
                 "for _ in pairs(spec.allocNodes) do nodes = nodes + 1 end for _ in pairs(it.items) do items = items + 1 end "
                 "return { it.itemSets[it.itemSetOrderList[2]].Helmet.selItemId, jewels, nodes, items }")
        old = t.eval_lua(other)["value"]
        jewel_slot = next(s["slot"] for s in t.list_items()["slots"] if s["slot"].startswith("Jewel") and "item" in s)
        t.equip_item("Helmet", unique="Black Sun Crest")
        t.equip_item(jewel_slot, "Rarity: RARE\nTest Jewel\nRuby\n+10% to Fire Resistance")
        now = t.eval_lua(other)["value"]
        t.equip_item("Helmet", unique="Black Sun Crest")
        check("items: another item set and tree spec keep a replaced item", now == [*old[:3], old[3] + 2] and t.eval_lua(other)["value"][3] == old[3] + 2,
              f"{old} -> {now}")

        load()
        charm = lambda: next(s for s in t.list_items()["slots"] if s["slot"] == "Charm 1")
        off = charm()
        stun = lambda: t.get_stats(preset="", keys=["StunAvoidChance"])["stats"]["StunAvoidChance"]  # the Stone Charm of the example
        before = stun()
        on = t.engine.call("equip_item", {"slot": "Charm 1", "active": True})
        t.load_build(xml=t.engine.call("save_build_xml")["xml"])
        check("items: a charm is switched on and stays on", off.get("active") is False and on.get("active") is True and before < 100 == stun()
              and charm().get("active") is True and charm()["item"]["name"] == off["item"]["name"], (before, stun(), on["summary"]))

        load()
        ws_node = t.eval_lua("for id, n in pairs(build.spec.allocNodes) do if n.allocMode == 1 then return id end end")["value"]
        moved = t.alloc_nodes([ws_node], weapon_set=2)
        check("nodes: a weapon set 1 passive is not reported as allocated in set 2", moved["ok"] is False and "weapon set 1" in moved["errors"][0]
              and t.alloc_nodes([ws_node], weapon_set=1)["ok"], moved["errors"])
        power = t.node_power(stat="PhysicalDamageReduction", max_distance=3, top_n=5)["nodes"]
        check("nodes: node_power sees a stat of the EHP pass", any(n["delta"] > 0 for n in power), [(n["name"], n["delta"]) for n in power])

        others = ["Flask buffs/false/+10 to Dexterity", "Aura/true/+5 to Intelligence"]
        for default in ("{ title = 'Default', enabled = true, text = '' }, ", ""):
            t.eval_lua("local cs = build.configTab.configSets[build.configTab.activeConfigSetId] cs.customModsList = { " + default +
                       "{ title = 'Flask buffs', enabled = false, text = '+10 to Dexterity' }, "
                       "{ title = 'Aura', enabled = true, text = '+5 to Intelligence' } } return 1")
            t.set_config(custom_mods="+10 to Strength")
            kept = t.eval_lua("local out = { } for _, b in ipairs(build.configTab.configSets[build.configTab.activeConfigSetId].customModsList) do "
                              "out[#out + 1] = b.title .. '/' .. tostring(b.enabled) .. '/' .. b.text end return out")["value"]
            check(f"config: custom_mods keeps the other blocks ({'with' if default else 'without'} a Default block)",
                  kept == ["Default/true/+10 to Strength"] + others, kept)
    finally:
        t.engine.close()

    print(f"\n{'ALL CHECKS PASSED' if not failures else f'{len(failures)} FAILED: {failures}'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
