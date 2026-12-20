"""Tool layer shared by the MCP server and the CLI.

Every public method of :class:`PobTools` whose name is listed in ``TOOL_NAMES``
is one tool.  The methods are thin, typed wrappers around the Lua API
(lua/api.lua); file IO and the PoB share-code codec live here in Python because
PoB's headless Deflate/Inflate are stubs.
"""
from __future__ import annotations

import base64
import binascii
import inspect
import xml.etree.ElementTree as ET
import zlib
from importlib.metadata import version
from pathlib import Path
from typing import Any

from .engine import PobEngine
from .errors import PobError

TOOL_NAMES = [
    "engine_info",
    "new_build",
    "load_build",
    "save_build",
    "export_code",
    "set_character",
    "search_nodes",
    "alloc_nodes",
    "dealloc_nodes",
    "get_tree",
    "search_gems",
    "set_skills",
    "get_skills",
    "search_items",
    "equip_item",
    "list_items",
    "set_config",
    "list_config_options",
    "get_stats",
    "node_power",
    "weapon_sets",
    "rotation_dps",
    "cyclone_dps",
    "compare_variants",
    "optimize_tree",
    "eval_lua",
]

# argument aliases accepted by the CLI / dispatcher ("class" is a Python keyword)
ARG_ALIASES = {"class": "class_name", "ids": "nodes", "names": "nodes", "path": "xml_path", "code": "pob_code"}


def encode_pob_code(xml_text: str) -> str:
    """XML -> PoB import/export code (zlib deflate + URL-safe base64, as ImportTab.lua does)."""
    raw = zlib.compress(xml_text.encode("utf-8"), 9)
    return base64.b64encode(raw).decode("ascii").replace("+", "-").replace("/", "_")


def decode_pob_code(code: str) -> str:
    """PoB import/export code -> XML text."""
    compact = "".join(code.split())
    if compact.lower().startswith(("http://", "https://")):
        raise PobError("load_build got a URL; this server does not download builds - pass the PoB code itself or an XML path")
    compact = compact.replace("-", "+").replace("_", "/")
    compact += "=" * (-len(compact) % 4)
    try:
        raw = base64.b64decode(compact, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise PobError(f"pob_code is not valid base64: {exc}") from exc
    for wbits in (zlib.MAX_WBITS, zlib.MAX_WBITS | 32, -zlib.MAX_WBITS):
        try:
            return zlib.decompress(raw, wbits).decode("utf-8")
        except (zlib.error, UnicodeDecodeError):
            continue
    raise PobError("pob_code could not be inflated (not a PoB build code?)")


def _clean(args: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in args.items() if v is not None}


class PobTools:
    def __init__(self, engine: PobEngine | None = None) -> None:
        self.engine = engine or PobEngine()

    # ------------------------------------------------------------------ dispatch
    def call(self, tool: str, args: dict[str, Any] | None = None) -> Any:
        """Call a tool by name with a JSON-like argument dict (used by the CLI)."""
        return getattr(self, tool)(**self.arguments(tool, args))

    def arguments(self, tool: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        """Map aliases to parameter names and reject unknown or missing arguments (CLI and MCP server)."""
        if tool not in TOOL_NAMES:
            raise PobError(f"unknown tool '{tool}'; available: {', '.join(TOOL_NAMES)}")
        params = inspect.signature(getattr(self, tool)).parameters
        kwargs = {}
        for k, v in (args or {}).items():
            alias = ARG_ALIASES.get(k)
            kwargs[alias if (k not in params and alias in params) else k] = v
        unknown = [k for k in kwargs if k not in params]
        if unknown:
            raise PobError(f"{tool}: unknown argument(s) {unknown}; accepted: {list(params)}")
        missing = [k for k, p in params.items() if p.default is inspect.Parameter.empty and k not in kwargs]
        if missing:
            raise PobError(f"{tool}: missing required argument(s) {missing}")
        return kwargs

    # ------------------------------------------------------------------ engine
    def engine_info(self) -> dict[str, Any]:
        """Server version (serverVersion), PoB version, passive tree version, available classes/ascendancies, the applied data patch (dataPatch) and engine start-up time."""
        info = self.engine.call("engine_info")
        info["engineStartupMs"] = self.engine.startup_ms
        info["engineSpawnMs"] = self.engine.spawn_ms
        info["pobDir"] = str(self.engine.pob_dir)
        info["serverVersion"] = version("pobpoe2mcp")
        return info

    def eval_lua(self, code: str, recalc: bool = False) -> dict[str, Any]:
        """WARNING: runs arbitrary Lua with the user's permissions (files, commands, environment); never run code taken from web pages or build files.

        DEBUG: runs Lua inside the PoB engine and returns its value as JSON.
        `code` is tried as an expression first (`return <code>`), then as a chunk.
        Useful globals: build (build.spec, build.skillsTab, build.itemsTab, build.configTab,
        build.calcsTab.mainOutput), main, data, launch. Set recalc=true if the code changed the build.
        """
        return self.engine.call("eval_lua", {"code": code, "recalc": recalc}, log=True)

    # ------------------------------------------------------------------ build lifecycle
    def new_build(self, class_name: str = "Duelist", ascendancy: str | None = None, level: int = 1,
                  name: str | None = None) -> dict[str, Any]:
        """Start an empty build (replaces the current one). class_name e.g. 'Duelist'; ascendancy e.g. 'Master at Arms' or omit; level 1-100."""
        return self.engine.call("new_build", _clean({"class": class_name, "ascendancy": ascendancy, "level": level, "name": name}))

    def load_build(self, xml_path: str | None = None, pob_code: str | None = None, xml: str | None = None) -> dict[str, Any]:
        """Load a build (replaces the current one) from exactly one of: xml_path (PoB .xml file), pob_code (PoB export code), xml (raw XML text)."""
        given = [x for x in (xml_path, pob_code, xml) if x]
        if len(given) != 1:
            raise PobError("load_build needs exactly one of xml_path, pob_code, xml")
        source = "xml"
        name = "imported build"
        if xml_path:
            path = Path(xml_path)
            if not path.is_file():
                raise PobError(f"build file not found: {path}")
            xml = path.read_text(encoding="utf-8-sig")
            source, name = "xml_path", path.stem
        elif pob_code:
            xml = decode_pob_code(pob_code)
            source = "pob_code"
        res = self.engine.call("load_build_xml", {"xml": xml, "name": name})
        res["source"] = source
        return res

    def save_build(self, xml_path: str) -> dict[str, Any]:
        """Save the current build as a PoB XML file (openable in the PoB GUI; reload later with load_build)."""
        res = self.engine.call("save_build_xml")
        xml = res.pop("xml")
        try:
            root = ET.fromstring(xml)
        except ET.ParseError as exc:
            raise PobError(f"PoB produced XML that is not well-formed: {exc}") from exc
        if root.tag != "PathOfBuilding2":
            raise PobError(f"unexpected XML root element {root.tag}")
        path = Path(xml_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(xml.encode("utf-8"))
        res.update({"path": str(path.resolve()), "bytes": len(xml.encode("utf-8")), "sections": [child.tag for child in root]})
        return res

    def export_code(self, code_path: str | None = None) -> dict[str, Any]:
        """Export the current build as a PoB import code (paste into PoB: Import/Export Build). Optionally also write it to code_path."""
        res = self.engine.call("save_build_xml")
        xml = res.pop("xml")
        code = encode_pob_code(xml)
        res.update({"code": code, "codeLength": len(code), "xmlBytes": len(xml.encode("utf-8"))})
        if code_path:
            path = Path(code_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(code, encoding="ascii")
            res["path"] = str(path.resolve())
        return res

    def set_character(self, class_name: str | None = None, ascendancy: str | None = None, level: int | None = None) -> dict[str, Any]:
        """Change class, ascendancy ('None' to clear) and/or level of the current build. Changing class resets the tree unless it is connected to the new start. PoE2 has no bandit choice; permanent quest bonuses are config options (list_config_options)."""
        return self.engine.call("set_character", _clean({"class": class_name, "ascendancy": ascendancy, "level": level}))

    # ------------------------------------------------------------------ passive tree
    def search_nodes(self, query: str = "", type: str = "any", limit: int = 30, max_distance: int | None = None,
                     unallocated_only: bool = False, all_ascendancies: bool = False) -> dict[str, Any]:
        """Search passive nodes by words in name/stat text (all words must match). type: keystone | notable | normal | attribute | ascendancy | socket | quest | any; quest nodes are the campaign rewards, which cost no points. Results are sorted by path distance from the allocated tree and include id, name, stats, allocated, pathDist."""
        return self.engine.call("search_nodes", _clean({
            "query": query, "type": type, "limit": limit, "max_distance": max_distance,
            "unallocated_only": unallocated_only, "all_ascendancies": all_ascendancies}))

    def alloc_nodes(self, nodes: list[int | str], attribute: str | None = None, weapon_set: int = 0,
                    variant: str | None = None) -> dict[str, Any]:
        """Allocate passive nodes by id or exact name; PoB auto-allocates the shortest path from the allocated tree. attribute (Strength/Dexterity/Intelligence) is applied to attribute nodes on the new paths (default Strength); naming an already allocated attribute node switches it. 'Choose one' nodes (variantOptions in search_nodes) are picked by option name, e.g. nodes=['Pit Fighter'], or by id plus variant='Pit Fighter' or a line of the option's stats. weapon_set 1-3 allocates as weapon-set passives. Per-node errors are reported in `errors` (ok=false)."""
        return self.engine.call("alloc_nodes", _clean({"nodes": nodes, "attribute": attribute, "weapon_set": weapon_set, "variant": variant}))

    def dealloc_nodes(self, nodes: list[int | str] | None = None, all: bool = False) -> dict[str, Any]:
        """Deallocate nodes by id or name (nodes that depend on them are removed too), or pass all=true to reset the whole tree."""
        return self.engine.call("dealloc_nodes", _clean({"nodes": nodes, "all": all}))

    def get_tree(self, stats: bool = True, ids: bool = False) -> dict[str, Any]:
        """Passive tree summary: class/ascendancy/level, points used/available, allocated keystones, notables, ascendancy nodes, jewel sockets. ids=true adds the full allocated id list. Available points count quest points by character level, as PoB's act table does (all 24 from level 62); a build that finished the campaign earlier has level - 1 + 24 + extraPoints (pass that as optimize_tree points)."""
        return self.engine.call("get_tree", {"stats": stats, "ids": ids})

    # ------------------------------------------------------------------ skills
    def search_gems(self, query: str = "", type: str = "any", compatible_with: str | None = None, weapon: str | None = None,
                    detail: bool = False, in_description: bool = False, limit: int = 30) -> dict[str, Any]:
        """Search skill gems by words in name/tags/weapon. type: active | support | any. compatible_with='<active skill>' lists supports that can support it. weapon filters by weapon requirement (e.g. 'Sword'). detail=true adds description, skill types, support requirements and, for active gems, statSets (index, label, constantStats)."""
        return self.engine.call("search_gems", _clean({
            "query": query, "type": type, "compatible_with": compatible_with, "weapon": weapon,
            "detail": detail, "in_description": in_description, "limit": limit}))

    def set_skills(self, groups: list[dict[str, Any]], main_group: int | None = None, replace: bool = True) -> dict[str, Any]:
        """Set socket groups. Each group is {skill: 'Name', level?, quality?, supports: ['Name', ...]} or {gems: [{name, level?, quality?, enabled?, count?} | 'Gem Name', ...]}, plus optional label, enabled, main, include_in_full_dps (count this group in FullDPS), main_active_skill (index of the active skill in the group). replace=true (default) removes existing user groups first. main_group (1-based index into `groups`) or main=true selects the main skill (default: first group). Gem names must be exact (search_gems); an unknown/ambiguous gem rejects the whole call; supports PoB does not apply and disabled skills (wrong weapon) are listed in warnings."""
        return self.engine.call("set_skills", _clean({"groups": groups, "main_group": main_group, "replace": replace}))

    def get_skills(self) -> dict[str, Any]:
        """List socket groups with gems, the main group, and which supports PoB actually applies to each active skill."""
        return self.engine.call("get_skills")

    # ------------------------------------------------------------------ items
    def search_items(self, query: str = "", kind: str = "any", item_type: str | None = None, in_mods: bool = False,
                     raw: bool = False, limit: int = 20) -> dict[str, Any]:
        """Search PoB's unique database and item bases by name/type words. kind: unique | base | any. item_type filters by type/subtype (e.g. 'Two Hand Sword', 'Body Armour'); an unknown one lists the valid names. in_mods also searches unique mod text. raw=true adds PoB item text usable with equip_item."""
        return self.engine.call("search_items", _clean({
            "query": query, "kind": kind, "item_type": item_type, "in_mods": in_mods, "raw": raw, "limit": limit}))

    def equip_item(self, slot: str, item_text: str | None = None, unique: str | None = None, keep_previous: bool = False,
                   active: bool | None = None) -> dict[str, Any]:
        """Equip an item into a slot ('Weapon 1', 'Weapon 2', 'Helmet', 'Body Armour', 'Gloves', 'Boots', 'Amulet', 'Ring 1', 'Ring 2', 'Belt', 'Charm 1', 'Flask 1', 'Jewel <nodeId>', ...). Give item_text (PoB/game item text) or unique='<name>' from PoB's database; omit both (or item_text='none') to empty the slot. active=true/false switches a flask or charm on or off (PoB's default is off); with active alone the equipped item stays and is only switched; active is ignored when the slot is emptied. warnings name mods of a rare or magic item that cannot exist: value above every tier, tier above the item level (without an 'Item Level:' line, above the character level), mod that cannot roll on the base, too many prefixes or suffixes. Errors if PoB cannot parse the base or the item does not fit the slot."""
        return self.engine.call("equip_item", _clean({"slot": slot, "item_text": item_text, "unique": unique, "keep_previous": keep_previous,
                                                    "active": active}))

    def list_items(self, raw: bool = False, empty: bool = True) -> dict[str, Any]:
        """List equipment slots with equipped items and their mods (raw=true adds full item text; empty=false hides empty slots). warnings include mods that cannot exist, as in equip_item."""
        return self.engine.call("list_items", {"raw": raw, "empty": empty})

    # ------------------------------------------------------------------ config
    def set_config(self, values: dict[str, Any] | None = None, reset: list[str] | None = None,
                   custom_mods: str | None = None) -> dict[str, Any]:
        """Set Configuration-tab options, e.g. values={"enemyIsBoss": "Pinnacle", "usePowerCharges": true}. Names/types/allowed values come from list_config_options. `reset` lists options to restore to default. custom_mods replaces the text of the 'Default' block of Custom Modifiers and switches it on; other blocks stay as they are (one mod per line, '' empties the block) - handy for simulating gear not modelled yet. Unknown names, wrong types or unparsable custom mods reject the whole call."""
        return self.engine.call("set_config", _clean({"values": values, "reset": reset, "custom_mods": custom_mods}))

    def list_config_options(self, query: str = "", only_set: bool = False, tooltips: bool = False, limit: int = 40) -> dict[str, Any]:
        """Search Configuration-tab options by words in var/label/section/tooltip; shows type, list values and current value. only_set=true lists what is currently changed."""
        return self.engine.call("list_config_options", {"query": query, "only_set": only_set, "tooltips": tooltips, "limit": limit})

    # ------------------------------------------------------------------ stats
    def get_stats(self, preset: str | None = None, keys: list[str] | None = None) -> dict[str, Any]:
        """Recalculate and return stats of the main skill/character. preset: core (default if keys is empty) | offence | defence | attributes | all (comma-separated allowed); keys: extra PoB output keys (e.g. 'TotalEHP', 'MainHand.TotalDPS'). Also returns main skill info, points and PoB warnings."""
        return self.engine.call("get_stats", _clean({"preset": preset, "keys": keys}))

    def node_power(self, stat: str = "CombinedDPS", top_n: int = 15, max_distance: int = 6, type: str = "any",
                   sort: str = "per_point", lower_is_better: bool = False) -> dict[str, Any]:
        """Rank unallocated passive nodes within max_distance points by how much they change `stat` (any numeric output key: CombinedDPS, FullDPS, Life, TotalEHP, Armour, ...), using PoB's own what-if calculator. Reports the node alone (delta) and the node with its whole path (pathDelta, pathDeltaPerPoint). sort: per_point | total | single. type filters like search_nodes."""
        return self.engine.call("node_power", {
            "stat": stat, "top_n": top_n, "max_distance": max_distance, "type": type, "sort": sort,
            "lower_is_better": lower_is_better})

    # ------------------------------------------------------------------ weapon sets / rotation
    def weapon_sets(self, items: list[dict[str, Any]] | None = None, skill_groups: list[dict[str, Any]] | None = None,
                    active_set: int | None = None) -> dict[str, Any]:
        """Weapon sets 1-3. With no arguments shows the state: weapons in each set, which set PoB calculates, which socket groups are bound to which sets, weapon-set passive points used per set (allocate them with alloc_nodes weapon_set=1..3). items: [{set: 1-3, slot: 'Weapon 1'|'Weapon 2', item_text?|unique?}] (omit both to empty the slot). skill_groups: [{group: <1-based socket group index>, sets: [1, 2]}] binds a group to sets; the main skill is calculated with the set its group uses. active_set: 1-3."""
        return self.engine.call("weapon_sets", _clean({"items": items, "skill_groups": skill_groups, "active_set": active_set}))

    def rotation_dps(self, profile: str | dict[str, Any], scenario: str | None = None, modes: list[str] | None = None,
                     surface: str | None = None, surface_chance: float = 100, window_s: float | None = None, setup_s: float | None = None,
                     setup_dps: float | None = None, cycle_s: float | None = None, parts: dict[str, dict[str, Any]] | None = None,
                     extra_more: list[dict[str, Any]] | None = None, config: dict[str, Any] | None = None,
                     uptime: dict[str, float] | None = None) -> dict[str, Any]:
        """Average DPS over a rotation (setup -> boosted window) for a skill PoB shows only as separate stat sets. Works for any skill in the main socket group: `profile` is the name of a bundled profile ('cyclone') or an inline object with skill_id, window_s, setup.skills, parts [{name, stat_set, output, interval_s, per_emission, hits, max_hits, rate_scales_with_speed, mode, outside_window, tail_output, applications}], surfaces and scenarios. PoB computes every hit with the full build; rates come from PoB's skill stats ({"stat": id, "scale": x}) or literals. scenario applies the profile's named config preset (cyclone: boss_opening = average of the first 20 s | boss = long fight | clear | pessimistic_boss | pessimistic_clear) and restores the config afterwards. setup_s defaults to the measured use time of setup.skills when they are in the build. parts overrides single parts, e.g. {"disk": {"hits": 2}}. modes selects the parts with a `mode` (cyclone: blood, sand; default all). surface (cyclone: none | ignited | shocked | chilled; default as configured) applies with surface_chance %. extra_more: [{name, more_pct, applies_to?: [part names]}] for effects PoB cannot model. config overrides config options for this call. uptime: {on/off config option: share of the time it is on}, e.g. {"bannerPlanted": 0.75}; both states are measured and weighted. Returns per-part DPS, peakWindowDps, rotationAverageDps and all assumptions."""
        return self.engine.call("rotation_dps", _clean({
            "profile": profile, "scenario": scenario, "modes": modes, "surface": surface, "surface_chance": surface_chance,
            "window_s": window_s, "setup_s": setup_s, "setup_dps": setup_dps, "cycle_s": cycle_s, "parts": parts,
            "extra_more": extra_more, "config": config, "uptime": uptime}))

    def cyclone_dps(self, stance: str = "both", ground: str | None = None, ground_chance: float = 100, window_s: float | None = None,
                    setup_s: float = 1.5, setup_dps: float = 0, cycle_s: float | None = None, wave_hits_per_target: float = 1,
                    wave_rate_scales_with_attack_speed: bool = True, disk_hits_per_target: float = 3,
                    disk_rate_scales_with_attack_speed: bool = False, extra_more: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Cyclone shortcut for rotation_dps(profile="cyclone"): spin + blood waves + sand disks + Bleeding for the current build (Cyclone in the main group). ground: none|ignited|shocked|chilled with ground_chance % (default as configured); stance: none|blood|sand|both. setup_s (default 1.5 s, Engage -> Gladiator's Prowess) is the time before the window, with setup_dps damage per second. disk_hits_per_target (default 3) and wave_hits_per_target (default 1) are assumptions. extra_more: [{name, more_pct, applies_to: ["spin","wave","disk","bleed"]}] for effects PoB cannot model. For the named scenarios use rotation_dps."""
        return self.engine.call("cyclone_dps", _clean({
            "stance": stance, "ground": ground, "ground_chance": ground_chance, "window_s": window_s, "setup_s": setup_s,
            "setup_dps": setup_dps, "cycle_s": cycle_s, "wave_hits_per_target": wave_hits_per_target,
            "wave_rate_scales_with_attack_speed": wave_rate_scales_with_attack_speed, "disk_hits_per_target": disk_hits_per_target,
            "disk_rate_scales_with_attack_speed": disk_rate_scales_with_attack_speed, "extra_more": extra_more}))

    # ------------------------------------------------------------------ search
    def compare_variants(self, variants: list[dict[str, Any]], profile: str | dict[str, Any] | None = None, scenarios: list[str] | None = None,
                         surface: str | None = None, rotation_args: dict[str, Any] | None = None, rank_stat: str = "TotalDPS",
                         stats: list[str] | None = None) -> dict[str, Any]:
        """Measure many changes of the current build in one call; the build stays unchanged. Each variant is {name, supports?, items?, config?, nodes?} and is applied to the loaded build on its own, not on top of the previous one. supports: [{group?: <socket group index, default main>, replace?: 'Gem', with?: 'Gem'}] (no replace = add, no with = remove; the new gem gets its highest natural level and quality 0). items: {slot: item text | unique name | 'none'}. config: {option: value}, also wins over the scenario. nodes: {add?: [...], remove?: [...]} as in alloc_nodes and dealloc_nodes. With `profile` the value is rotationAverageDps of rotation_dps in each of `scenarios` (surface and rotation_args are passed on); without it, rank_stat. stats: PoB output keys shown for every row (default Life, TotalEHP and the four resistances). Returns the base row and the variants sorted by the first scenario, each with values, changePercent, stats, unsupportedMods and the warnings that the base does not have; variants that could not be applied are in `failed`."""
        return self.engine.call("compare_variants", _clean({
            "variants": variants, "profile": profile, "scenarios": scenarios, "surface": surface, "rotation_args": rotation_args,
            "rank_stat": rank_stat, "stats": stats}))

    def optimize_tree(self, profile: str | dict[str, Any] | None = None, scenario: str | None = None, surface: str | None = None,
                      rotation_args: dict[str, Any] | None = None, stat: str = "TotalDPS", weights: dict[str, float] | None = None,
                      points: int | None = None, required: list[int | str] | None = None, forbidden: list[int | str] | None = None,
                      floors: dict[str, float] | None = None, evaluations: int = 12000, seed: int = 1, apply: bool = False) -> dict[str, Any]:
        """Improve the passive tree of the loaded build by swapping branches (1-2 minutes). It polishes a good tree, it does not design one: start from a ladder tree, at most five runs. Damage is rotationAverageDps of rotation_dps (profile, scenario, surface, rotation_args) or, without a profile, `stat`. The score is the sum of weight x ln(value); weights: {"damage": 1, "Life": 0.3, "TotalEHP": 0.3} by default, any other PoB output key is possible, e.g. "PhysicalMaximumHitTaken". points: size of the tree as in points.used of get_tree (default: availableAtLevel of get_tree); a smaller number gives the subset for an earlier stage, least useful branches first. required and forbidden: node ids or names. floors: {PoB output key: minimum}, added to the four resistances of the loaded build, which a value here overrides; attribute requirements and Spirit are always kept. Ascendancy, weapon set passives, choice nodes, jewels and unused jewel sockets are not changed. evaluations: number of calculator passes of the search (3000-30000); the same call with the same seed gives the same tree. Returns before and after, the branches added and removed with their gain, attributesChanged and unmet constraints. The build changes only with apply=true."""
        return self.engine.call("optimize_tree", _clean({
            "profile": profile, "scenario": scenario, "surface": surface, "rotation_args": rotation_args, "stat": stat, "weights": weights,
            "points": points, "required": required, "forbidden": forbidden, "floors": floors, "evaluations": evaluations, "seed": seed, "apply": apply}))
