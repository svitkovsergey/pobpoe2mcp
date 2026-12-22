"""Checks of the poe2-atlas skill script; no network, no Path of Building, no real game data.

    uv run python tests/atlas_checks.py

The fixture is a made-up atlas: a core tree and one mechanic tree in the formats of RePoE and poe2db.
"""
from __future__ import annotations

import contextlib
import copy
import http.client
import importlib.util
import io
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "poe2-atlas" / "scripts" / "atlas.py"
spec = importlib.util.spec_from_file_location("atlas", SCRIPT)
atlas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(atlas)

failures: list[str] = []
count = 0


def check(name: str, ok: bool, detail: object = "") -> None:
    global count
    count += 1
    print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail != "" else ""))
    if not ok:
        failures.append(name)


def error_of(fn, *args, **kwargs) -> str:
    try:
        fn(*args, **kwargs)
    except atlas.AtlasError as exc:
        return str(exc)
    return ""


# ---------------------------------------------------------------------- fixture
RADII, PER_ORBIT = [0, 100, 200], [1, 12, 24]
FRAME = {"unallocated": "Art/F/Off", "allocated": "Art/F/On"}
SUB = {"id": "Moon", "background": "Art/B/Moon", "image": "Art/S/Moon", "illustration": {"x": 5, "y": -50}}

# id: (name, kind, texts, connections with spline). Core 1-2-3-4 with the free node 5 and the branch 2-6-7;
# Moon 11-12-13-14 with the branch 12-15.
NODES = {
    1: ("", "root", [], [(2, 0)]),
    2: ("First Step", "small", ["5% increased [Tablet|Tablets]\nfound"], [(3, 1), (6, 0)]),
    3: ("Gate's Watch?", "notable", ["10% increased Waystones"], [(4, 0)]),
    4: ("Fork", "choice", ["Select one"], [(5, 0)]),
    5: ("Gift", "free", ["Free </script> text"], []),
    6: ("Side Step", "small", ["5% increased Tablets"], [(7, -1)]),
    7: ("Side Prize", "notable", ["Select:\nOne thing\nAnother thing"], []),
    11: ("", "root", [], [(12, 2147483647)]),
    12: ("Moon Dust", "small", ["1% increased Moons"], [(13, 0), (15, 0)]),
    13: ("Locked Moon", "notable", ["Moons are locked"], [(14, 0)]),
    14: ("Far Side", "choice", ["Old wording 5"], []),
    15: ("Near Side", "notable", ["Moons are near"], []),
}
OPTIONS = {
    4: [(41, ["<span class='mod-value'>25</span>% more [Loot|Loot]"]),
        (42, ['<span class="secondary">map secret rarity +% [15]</span>']),
        (43, ["Tainted", '<span class="secondary">map queen chance +% [20]</span>']),
        (44, ["Wording that is gone"])],
    14: [(141, ["25% more Loot"])],
}


def repoe(prefix: str = "") -> dict:
    groups, passives = [], {}
    for number, (key, (name, kind, texts, links)) in enumerate(NODES.items()):
        groups.append({"x": number * 300, "y": -100, "flag": 0, "passives": [
            {"hash": key, "radius": number % 3, "position_clockwise": number % 3 * 3,
             "connections": [to for to, _ in links], "splines": [spline for _, spline in links]}]})
        passives[str(key)] = {
            "hash": key, "name": prefix + name if name else "", "icon": f"Art/I/Icon{key % 2}.dds" if name else "",
            "stat_text": [prefix + text for text in texts], "is_atlas_root": kind == "root",
            "is_keystone": kind == "choice", "is_notable": kind in ("notable", "free"), "is_free": kind == "free"}
        if key > 10:
            passives[str(key)]["atlas_subtree"] = SUB
    return {"orbit_radii": RADII, "skills_per_orbit": PER_ORBIT, "roots": [1, 11], "groups": groups,
            "passives": passives, "art": {f"{kind}_frame": FRAME for kind in ("passive", "notable", "keystone")}}


def poe2db(prefix: str = "") -> dict:
    nodes = {"root": {}}
    for key, (name, _, texts, _) in NODES.items():
        nodes[str(key)] = {"skill": key, "name": name, "stats": ["New wording 5"] if key == 14 else texts}
        if key in OPTIONS:
            nodes[str(key)]["variantEffects"] = [
                {"effect": effect, "stats": [s if "secondary" in s else prefix + s for s in stats]}
                for effect, stats in OPTIONS[key]]
    return {"nodes": nodes}


def page(watch: str, moon: str) -> str:
    def block(slug: str, name: str, *lines: str) -> str:
        props = "".join(f'<div class="property"><span>{line}</span></div>' for line in lines)
        return (f'<div class="passive-icon-container x"></div><a class="PassiveSkills" data-hover="?s=1" '
                f'href="{slug}">{name}</a>{props}<div class="separator"></div>')
    return (block("Gates_Watch", "Gate&#039;s Watch?", *watch.split("|")) + block("First_Step", "First Step", "Quantity: 2")
            + block("Locked_Moon", "Locked Moon", moon, "SubTree: Moon"))


def descriptions(language: str, prefix: str = "") -> list:
    def entry(stat: str, text: str) -> dict:
        return {"ids": [stat], language: [
            {"condition": [{"min": 1}], "index_handlers": [[]], "string": prefix + text},
            {"condition": [{"max": -1}], "index_handlers": [["negate"]], "string": prefix + "less " + text}]}
    return [entry("loot", "{0}% more [Loot]"), entry("map_secret_rarity_+%", "{0}% increased Rarity"), entry("t", "Tainted")]


PAGES = {"en": page("Applies to Level 70+ Areas|Requires opening the Gate", "Requires a Moon"),
         "ru": page("Уровень 70+|Требует открыть врата", "Требует луну")}


def merged() -> dict:
    data = atlas.merge("9.9.9", {"en": repoe(), "ru": repoe("РУ ")}, {"en": poe2db(), "ru": poe2db("РУ ")}, PAGES,
                       {"en": descriptions("English"), "ru": descriptions("Russian", "РУ ")})
    return data | {"fetched": "2030-01-01T00:00:00+00:00", "sources": []}


# ---------------------------------------------------------------------- checks
def check_merge(data: dict) -> None:
    nodes = data["nodes"]
    x, y = atlas.position({"x": 10, "y": 20}, 1, 3, RADII, PER_ORBIT)
    check("position: a quarter turn is to the right", (x, y) == (110, 20), (x, y))
    x, y = atlas.position({"x": 0, "y": 0}, 2, 2, RADII, PER_ORBIT)
    check("position: 30 degrees", math.isclose(x, 100) and math.isclose(y, -173.2), (x, y))
    check("trees and points without start and free nodes",
          {name: tree["points"] for name, tree in data["trees"].items()} == {"Core": 5, "Moon": 4}, data["trees"].keys())
    moon = data["trees"]["Moon"]["background"]
    check("the background is placed relative to the start", (moon["x"], moon["y"]) ==
          (nodes["11"]["x"] + 5, nodes["11"]["y"] - 50), moon)
    check("node types", [nodes[k]["type"] for k in "1234"] == ["start", "small", "notable", "choice"])
    check("markup and wrapped lines are cleaned", nodes["2"]["stats"]["en"] == ["5% increased Tablets found"])
    check("lists stay readable", nodes["7"]["stats"]["en"] == ["Select: One thing; Another thing"], nodes["7"]["stats"])
    check("the unknown spline value becomes a straight line", ["11", "12", 0] in data["edges"])
    options = {o["id"]: o for o in nodes["4"]["options"]}
    check("option text without HTML", options[41]["text"] == {"en": ["25% more Loot"], "ru": ["РУ 25% more Loot"]})
    check("an option with only a hidden stat gets its description",
          options[42]["text"] == {"en": ["15% increased Rarity"], "ru": ["РУ 15% increased Rarity"]}, options[42])
    check("other hidden stats are kept apart", options[43]["hidden"] == ["map queen chance +% 20"]
          and options[43]["text"]["en"] == ["Tainted"], options[43])
    check("options with known wording are confirmed, others not",
          [options[i]["confirmed"] for i in (41, 42, 43, 44)] == [True, True, True, False])
    check("options of a node with changed text are not confirmed", not nodes["14"]["options"][0]["confirmed"])
    check("requirements in both languages", nodes["3"]["requires"] == {
        "en": ["Applies to Level 70+ Areas", "Requires opening the Gate"],
        "ru": ["Уровень 70+", "Требует открыть врата"]}, nodes["3"].get("requires"))
    check("other properties are no requirement", "requires" not in nodes["2"])
    without = atlas.merge("9.9.9", {"en": repoe()}, {"en": poe2db()}, {"en": "<html>"}, {"en": []})
    check("a page without requirements gives a warning", any("requirements" in w for w in without["warnings"]))


def good_plan() -> dict:
    return {"title": "Test <b>", "lang": "ru", "game": "9.9.9", "trees": {
        "Moon": {"order": ["12", "15"], "points": 2},
        "Core": {"order": ["2", "3", "4", "6", "7"], "choices": {"4": 41}, "notes": {"3": "Because </script>"},
                 "stages": [{"title": "Start", "until": "3"}]}}}


def check_validate(data: dict) -> None:
    def broken(tree: str = "Core", **change) -> str:
        plan = copy.deepcopy(good_plan())
        plan["trees"].setdefault(tree, {}).update(change)
        return "\n".join(atlas.validate(data, plan)[0])

    errors, warnings, report = atlas.validate(data, good_plan())
    check("a good plan has no errors or warnings", not errors and not warnings, errors + warnings)
    check("the report names the step of a requirement", "  from step 2: Requires opening the Gate" in report, report)
    check("disconnected step", "step 1: 3 (Gate's Watch?) touches no earlier node" in broken(order=["3", "2"], stages=[]))
    check("over the budget", "costs 5 points, 4 are available" in broken(points=4))
    check("budget above the tree", "the tree holds 5" in broken(points=6))
    check("free nodes cost nothing", not broken(order=["2", "3", "4", "5", "6", "7"]))
    check("unknown node", "99 is not a node of this tree" in broken(order=["2", "3", "99"]))
    check("node of another tree", "is not a node of this tree" in broken(order=["2", "3", "12"]))
    check("repeated node", "listed twice" in broken(order=["2", "3", "2"]))
    check("start node", "leave it out" in broken(order=["1", "2", "3"]))
    check("unknown option", "has no option 5; it has 41, 42, 43, 44" in broken(choices={"4": 5}))
    check("choice for an ordinary node", "not a choice node" in broken(choices={"3": 41}))
    check("unknown stage end", "not in the order" in broken(stages=[{"title": "x", "until": "99"}]))
    check("stages in the wrong sequence", "do not follow the order" in broken(
        stages=[{"title": "b", "until": "4"}, {"title": "a", "until": "3"}]))
    check("unknown tree", "no such tree" in broken("Sun", order=[]))
    check("allocated nodes connect in any order", not broken(allocated=["3", "2"], order=["4"], stages=[]))
    check("allocated node without a connection",
          "4 (Fork) is not connected" in broken(allocated=["4"], order=["2"], stages=[], notes={}))
    check("targets without an order", "run 'route' first" in broken(targets=["7"], order=[]))
    plan = good_plan()
    plan["trees"]["Core"].update(targets=["7"], order=["2", "3", "4"])
    check("a warning for a target that the order misses",
          "does not reach the target 7" in "\n".join(atlas.validate(data, plan)[1]))
    plan = good_plan() | {"game": "1.0"}
    plan["trees"]["Core"]["choices"] = {"4": 44}
    text = "\n".join(atlas.validate(data, plan)[1])
    check("warnings for another version and an unconfirmed option",
          "made for game version 1.0" in text and "may be out of date" in text, text)


def check_route(data: dict) -> None:
    check("route: targets in order, then notables before small nodes",
          atlas.route(data, "Core", [], ["7"], 5, True) == ["2", "6", "7", "3", "4"])
    check("route: nodes with a requirement come last",
          atlas.route(data, "Moon", [], [], 4, True) == ["12", "15", "13", "14"],
          atlas.route(data, "Moon", [], [], 4, True))
    check("route: from allocated nodes, without filling up",
          atlas.route(data, "Core", ["2", "6"], ["4"], 5, False) == ["3", "4"])
    check("route: stops at the budget", atlas.route(data, "Core", [], ["7"], 2, True) == ["2", "6"])
    check("route: unknown target", "not nodes of this tree" in error_of(atlas.route, data, "Core", [], ["12"], 5, True))


def run(*args: str) -> tuple[int, str]:
    out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = atlas.main(list(args))
    out.seek(0)
    return code, out.read()


def check_download() -> None:
    class Broken:
        headers: dict = {}
        tries = 0

        def __enter__(self): return self
        def __exit__(self, *_): return False

        def read(self) -> bytes:
            Broken.tries += 1
            if Broken.tries < 3:
                raise http.client.IncompleteRead(b"x")
            return b"done"

    urlopen, sleep = atlas.urllib.request.urlopen, atlas.time.sleep
    atlas.urllib.request.urlopen, atlas.time.sleep = lambda *_, **__: Broken(), lambda _: None
    try:
        check("a download that breaks off is tried again", atlas.download("http://x/")[0] == b"done" and Broken.tries == 3)
    finally:
        atlas.urllib.request.urlopen, atlas.time.sleep = urlopen, sleep


def check_commands(home: Path) -> None:
    """fetch, list, route, validate and render against fake downloads."""
    webp = b"RIFF\x00\x00\x00\x00WEBPfake"
    asked: list[str] = []

    def fake_download(url: str) -> tuple[bytes, str]:
        asked.append(url)
        russian = "/Russian/" in url or "/ru/" in url or url.endswith("_ru.json")
        prefix = "РУ " if russian else ""
        if url == atlas.REPOE_VERSION:
            return b"9.9.9\n", ""
        if url.startswith(atlas.CDN):
            if "Moon" in url:
                raise atlas.AtlasError(f"{url} answered HTTP 404")
            return webp, ""
        if url.endswith("Atlas_passive_skill"):
            return PAGES["ru" if russian else "en"].encode(), ""
        if "stat_descriptions" in url:
            body = descriptions("Russian" if russian else "English", prefix)
        else:
            body = repoe(prefix) if "Atlas.min.json" in url else poe2db(prefix)
        return json.dumps(body).encode(), "yesterday"

    original, atlas.download = atlas.download, fake_download
    atlas.shrink = lambda body, width: body
    try:
        check("commands ask for fetch when the cache is empty", "run 'fetch' first" in run("list")[1])
        code, text = run("fetch", "--lang", "ru")
        check("fetch works and names the version", code == 0 and "Game version 9.9.9" in text, text.splitlines()[0])
        check("fetch reports missing art and goes on", "Art is missing" in text)
        check("fetch reports unconfirmed options", "2 of them not confirmed" in text, text)
        asked.clear()
        code, text = run("fetch")
        check("a second fetch keeps the language and the art",
              code == 0 and "en, ru" in text and not any("Icon" in url for url in asked), asked[-3:])

        def unreachable(url: str) -> tuple[bytes, str]:
            raise atlas.AtlasError(f"{url} is unreachable: no network")
        atlas.download = unreachable
        code, text = run("fetch")
        check("an unreachable source is named and the cache stays",
              code == 1 and atlas.REPOE_VERSION in text and run("list")[0] == 0, text.strip())
    finally:
        atlas.download = original

    text = run("list", "Core", "--lang", "ru", "--type", "choice")[1]
    check("list shows options, both names and flags",
          "Fork" in text and "41: РУ 25% more Loot" in text and "possibly out of date" in text and "Side" not in text, text)
    check("list --type allows spaces and rejects unknown types",
          "Fork" in run("list", "Core", "--type", "small, choice")[1] and run("list", "--type", "notables")[0] == 1)
    check("list --json", json.loads(run("list", "Moon", "--json")[1])["13"]["distance"] == 2)

    plan = home / "plan.json"
    plan.write_text(json.dumps({"lang": "ru", "trees": {"Core": {"targets": ["7", 4], "choices": {"4": 41}}}}), encoding="utf-8")
    code, text = run("route", str(plan))
    done = json.loads(plan.read_text(encoding="utf-8"))
    check("route writes a valid order into the plan",
          code == 0 and done["trees"]["Core"]["order"] == ["2", "6", "7", "3", "4"] and done["game"] == "9.9.9", text)

    plan.write_text(json.dumps(good_plan()), encoding="utf-8")
    output = home / "out" / "index.html"
    code, text = run("render", str(plan), "-o", str(output))
    html = output.read_text(encoding="utf-8") if output.is_file() else ""
    check("render writes the page", code == 0 and html.startswith("<!DOCTYPE html>"), text.splitlines()[-1:])
    check("render fills every placeholder", not re.search(r"\{\{[A-Z]+\}\}", html))
    check("render escapes texts", html.count("</script>") == 1 and "<title>Test &lt;b&gt;</title>" in html)
    match = re.search(r"const T=(\{.*\}),IMAGES=(\{.*\});\n", html)
    payload, images = (json.loads(match[1]), json.loads(match[2])) if match else ({}, {})
    check("the page has all trees, nodes and the art of the cache",
          [t["id"] for t in payload.get("trees", [])] == ["Moon", "Core"] and len(payload["nodes"]) == len(NODES)
          and "Art/I/Icon0" in images and "Art/B/Moon" not in images)
    check("the page loads nothing", not re.search(r'(?:src|href)="|url\(|@import|fetch\(', html))
    check("the page has the notice", "isn't affiliated with or endorsed by Grinding Gear Games in any way" in html)

    check("sources open without target=_blank", "_blank" not in html)
    node = payload["nodes"]["3"]
    check("game text is English, the player's language is the second name",
          node["name"] == "Gate's Watch?" and node["second"].startswith("РУ ")
          and node["requires"] == ["Applies to Level 70+ Areas", "Requires opening the Gate"]
          and "РУ" not in json.dumps([[n["stats"], n.get("options")] for n in payload["nodes"].values()], ensure_ascii=False))
    check("no search description by default", "claude:search" not in html)

    def rendered(**change) -> tuple[str, dict]:
        page_html = atlas.render(json.loads(data_file.read_text(encoding="utf-8")), data_file.parent, good_plan() | change)
        return page_html, json.loads(re.search(r"const T=(\{.*\}),IMAGES=", page_html)[1])["nodes"]

    data_file = next(home.rglob("data.json"))
    local = rendered(game_lang="ru")[1]
    check("game_lang switches the game text",
          local["3"]["name"].startswith("РУ ") and local["3"]["second"] == "Gate's Watch?"
          and local["4"]["options"][0]["text"] == ["РУ 25% more Loot"])
    other, nodes = rendered(lang="nl")
    check("a page language without game text works", '<html lang="nl">' in other and "second" not in nodes["3"])
    check("search description after the title",
          '</title>\n<meta name="claude:search" content="A &quot;b&quot; &lt;c&gt;">\n' in rendered(search='A "b" <c>')[0])
    check("game_lang needs its texts in the cache", "fetch --lang de" in error_of(rendered, game_lang="de"))

    output.unlink()
    plan.write_text(json.dumps({"trees": {"Core": {"order": ["3"]}}}), encoding="utf-8")
    code, text = run("render", str(plan), "-o", str(output))
    check("render refuses a broken plan", code == 1 and not output.exists() and "ERROR Core" in text)
    plan.write_text('{"trees": []}', encoding="utf-8")
    check("a malformed plan gives a clear error", "needs an object 'trees'" in run("validate", str(plan))[1])
    for name, change, text in (
            ("items", {"sections": [{"title": "T", "items": "x"}]}, "'items' must be a list"),
            ("table", {"sections": [{"title": "T", "table": [["a"]]}]}, "'table' needs"),
            ("sources", {"sources": ["https://x"]}, "'sources' must be"),
            ("search", {"search": ["x"]}, "'search' must be a string"),
            ("fill", {"trees": {"Core": {"fill": "false"}}}, "'fill' must be")):
        plan.write_text(json.dumps(good_plan() | change), encoding="utf-8")
        check(f"a malformed {name} field gives a clear error", text in run("render", str(plan), "-o", str(output))[1])
    plan.write_text(json.dumps({"trees": {"Core": {"points": None, "order": ["2"]}}}), encoding="utf-8")
    check("points: null means the whole tree", "1 of 5 points" in run("validate", str(plan))[1])
    code, text = run("render", str(plan), "-o", str(home))
    check("an unwritable output gives an error and leaves no file",
          code == 1 and "ERROR" in text and not home.with_name(home.name + ".part").exists(), text.splitlines()[-1:])
    check_download()
    check("art paths cannot leave the cache",
          "unexpected art path" in error_of(atlas.art_file, home, "Art/../../x"))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    data = merged()
    check_merge(data)
    check_validate(data)
    check_route(data)
    before = os.environ.get("POB_MCP_HOME")
    with tempfile.TemporaryDirectory() as folder:
        os.environ["POB_MCP_HOME"] = folder
        try:
            check_commands(Path(folder))
        finally:
            if before is None:
                del os.environ["POB_MCP_HOME"]
            else:
                os.environ["POB_MCP_HOME"] = before
    print(f"\n{count - len(failures)}/{count} checks passed" + (f"; failed: {', '.join(failures)}" if failures else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
