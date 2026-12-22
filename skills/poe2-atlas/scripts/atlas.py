# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=11"]
# ///
"""PoE2 atlas passive trees: download the data, list nodes, order and check a plan, render the page.

    uv run atlas.py fetch [--lang ru]
    uv run atlas.py list [TREE] [--lang ru] [--type notable,choice] [--search TEXT] [--json]
    uv run atlas.py route plan.json
    uv run atlas.py validate plan.json
    uv run atlas.py render plan.json -o index.html

Formats: ../references/data.md. Pillow only shrinks the main background during fetch; everything else is
standard library. Game data and art stay in the user's cache and never belong in a repository.
"""
from __future__ import annotations

import argparse
import base64
import heapq
import html
import http.client
import io
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

REPOE = "https://repoe-fork.github.io/poe2/"
REPOE_VERSION = "https://raw.githubusercontent.com/repoe-fork/poe2/HEAD/version.txt"
POE2DB = "https://poe2db.tw/"
CDN = "https://cdn.poe2db.tw/image/"
USER_AGENT = "poe2-atlas-skill/1.0"
TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "page.html"

# language code: (RePoE directory and stat key, poe2db code)
LANGS = {
    "en": ("English", "us"), "ru": ("Russian", "ru"), "de": ("German", "de"), "fr": ("French", "fr"),
    "es": ("Spanish", "sp"), "pt": ("Portuguese", "pt"), "ja": ("Japanese", "jp"), "ko": ("Korean", "kr"),
    "th": ("Thai", "th"), "zh": ("Traditional Chinese", "tw"),
}
# Files that hold the wording of the choice options in the current build.
STAT_FILES = ("atlas_variant_stat_descriptions", "atlas_stat_descriptions", "map_stat_descriptions")

CORE = "Core"
SCREEN = "Art/2DArt/UIImages/InGame/AtlasScreen/"
MAIN_BG = SCREEN + "PrecursorTheme/AtlasMainTreeBG"
MAIN_BG_PIXELS = 2560               # width kept in the cache; the original is 3839 px and 1.2 MB
MAIN_BG_PLACE = (0, -5180, 11517)   # centre x, y and width in tree units; not in the data, checked by eye
SUBTREE_BG_WIDTH = 2696
STRAIGHT = 2147483647               # special spline value on Abyss edges; meaning unknown, drawn straight
GATE_COST = 50                      # route: detour accepted to keep a node with a requirement off a path


class AtlasError(Exception):
    pass


# ---------------------------------------------------------------------- text
def plain(text: str) -> str:
    """Text without HTML and [Id|Shown text] markup."""
    text = re.sub(r"<br\s*/?>|\n", " ", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    text = re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def stat_line(text: str) -> str:
    """Line breaks in a stat are only wrapping, except after a colon, where they separate the entries of a list."""
    head, colon, entries = text.partition(":\n")
    return plain(head) + ": " + "; ".join(map(plain, entries.split("\n"))) if colon else plain(text)


def wording(text: str) -> str:
    """Text with every number and placeholder as '#', to compare an option with a stat description."""
    return re.sub(r"\+?\d+(?:\.\d+)?|\+?\{\d*(?::[^}]*)?\}", "#", plain(text)).lower()


def is_hidden(line: str) -> bool:
    return 'class="secondary"' in line or "class='secondary'" in line


def requirements(page: str) -> dict[str, tuple[str, list[str]]]:
    """Name and property lines of each passive on poe2db's Atlas_passive_skill page, by link. Links and the order
    of the lines are the same in every language."""
    found: dict[str, tuple[str, list[str]]] = {}
    for block in re.split(r'(?=<div class="passive-icon-container)', page)[1:]:
        link = re.search(r'<a class="PassiveSkills"[^>]*href="([^"]*)">([^<]*)<', block)
        if link:
            lines = re.findall(r'<div class="property">(.*?)</div>', block[link.end():], re.S)
            found.setdefault(link[1].rsplit("/", 1)[-1], (plain(link[2]), [plain(line) for line in lines]))
    return found


# ---------------------------------------------------------------------- merge
def position(group: dict, radius: int, slot: int, radii: list, per_orbit: list) -> tuple[float, float]:
    angle = 2 * math.pi * slot / per_orbit[radius]
    return (round(group["x"] + radii[radius] * math.sin(angle), 1),
            round(group["y"] - radii[radius] * math.cos(angle), 1))


def stat_text(line: str, descriptions: dict[str, list]) -> str | None:
    """Text of a raw 'stat id words [value]' line, if a description of that stat exists."""
    match = re.fullmatch(r"(.+) \[(-?\d+)\]", html.unescape(re.sub(r"<[^>]+>", "", line)).strip())
    if not match:
        return None
    value = int(match[2])
    for entry in descriptions.get(match[1].replace(" ", "_"), []):
        limits = (entry.get("condition") or [{}])[0]
        low, high = limits.get("min"), limits.get("max")
        handlers = entry.get("index_handlers") or [[]]
        if (low is None or value >= low) and (high is None or value <= high) and not any(handlers):
            return plain(entry["string"].replace("{0}", str(value)))
    return None


def merge(game: str, repoe: dict[str, dict], poe2db: dict[str, dict], pages: dict[str, str],
          stats: dict[str, list]) -> dict:
    """One data set from RePoE (nodes, text, layout) and poe2db (choice options, requirements), keyed by language."""
    base, langs, warnings = repoe["en"], list(repoe), []
    db = {lang: data["nodes"] for lang, data in poe2db.items()}

    known: set[str] = set()
    by_id: dict[str, dict[str, list]] = {lang: {} for lang in langs}
    for lang in langs:
        for entry in stats.get(lang, []):
            texts = entry.get(LANGS[lang][0]) or []
            if len(entry["ids"]) == 1:
                by_id[lang].setdefault(entry["ids"][0], texts)
            if lang == "en":
                known.update(wording(text["string"]) for text in texts)

    needs = {lang: requirements(page) for lang, page in pages.items()}
    if not needs.get("en"):
        warnings.append("No unlock requirements could be read from poe2db; they are unknown, not absent.")

    slugs = {name: slug for slug, (name, _) in needs.get("en", {}).items()}

    def needs_of(name: str) -> dict[str, list[str]]:
        if name not in slugs:
            return {}
        english = needs["en"][slugs[name]][1]
        keep = [i for i, line in enumerate(english) if line.startswith(("Requires ", "Applies to "))]
        lines = {lang: needs.get(lang, {}).get(slugs[name], ("", []))[1] for lang in langs}
        return {lang: [(lines[lang] if len(lines[lang]) == len(english) else english)[i] for i in keep]
                for lang in langs} if keep else {}

    nodes, edges = {}, []
    radii, per_orbit = base["orbit_radii"], base["skills_per_orbit"]
    for index, group in enumerate(base["groups"]):
        for spot in group["passives"]:
            key = str(spot["hash"])
            passive = base["passives"].get(key)
            if passive is None:
                raise AtlasError(f"RePoE: node {key} is in a group but has no passive entry; the format changed")
            x, y = position(group, spot["radius"], spot["position_clockwise"], radii, per_orbit)
            kind = ("start" if passive.get("is_atlas_root") else "choice" if passive.get("is_keystone")
                    else "notable" if passive.get("is_notable") else "small")
            node = {"tree": (passive.get("atlas_subtree") or {}).get("id") or CORE, "type": kind,
                    "x": x, "y": y, "gx": round(group["x"], 1), "gy": round(group["y"], 1), "group": index,
                    "orbit": spot["radius"], "icon": re.sub(r"\.dds$", "", passive.get("icon") or ""),
                    "name": {}, "stats": {}}
            if passive.get("is_free"):
                node["free"] = True
            for lang in langs:
                local = repoe[lang]["passives"].get(key, passive)
                node["name"][lang] = plain(local["name"])
                node["stats"][lang] = [stat_line(line) for line in local["stat_text"]]
            required = needs_of(node["name"]["en"]) if kind != "start" else {}
            if required:
                node["requires"] = required
            other = db["en"].get(key)
            effects = (other or {}).get("variantEffects") or []
            if kind == "choice" and not effects:
                warnings.append(f"{node['name']['en']} ({key}) has no options in poe2db.")
            if effects:
                same = ({(wording(s), *re.findall(r"\d+", plain(s))) for s in passive["stat_text"]}
                        == {(wording(s), *re.findall(r"\d+", plain(s))) for s in other["stats"]})
                node["options"] = [_option(key, effect, langs, db, by_id, known, same) for effect in effects]
            nodes[key] = node
            splines = spot.get("splines") or [0] * len(spot["connections"])
            edges += [[key, str(to), 0 if spline == STRAIGHT else spline]
                      for to, spline in zip(spot["connections"], splines)]
    edges = [edge for edge in edges if edge[1] in nodes]
    if len(nodes) != len(db["en"]) - ("root" in db["en"]):
        warnings.append(f"RePoE has {len(nodes)} nodes, poe2db {len(db['en']) - ('root' in db['en'])}; "
                        "poe2db is probably older than the current patch.")

    trees = {}
    for root in map(str, base["roots"]):
        node = nodes[root]
        members = [n for n in nodes.values() if n["tree"] == node["tree"]]
        tree = {"root": root, "nodes": len(members),
                "points": sum(n["type"] != "start" and not n.get("free") for n in members)}
        sub = base["passives"][root].get("atlas_subtree")
        if sub:
            offset = sub.get("illustration") or {}
            tree["background"] = {"art": sub["background"], "x": node["x"] + offset.get("x", 0),
                                  "y": node["y"] + offset.get("y", 0), "w": SUBTREE_BG_WIDTH}
            tree["start"] = sub["image"]
        else:
            x, y, w = MAIN_BG_PLACE
            tree["background"] = {"art": MAIN_BG, "x": x, "y": y, "w": w}
            tree["start"] = SCREEN + "StartingPointGeneral"
        trees[node["tree"]] = tree

    art = base["art"]
    frames = {kind: [art[f"{name}_frame"]["unallocated"], art[f"{name}_frame"]["allocated"]]
              for kind, name in (("small", "passive"), ("notable", "notable"), ("choice", "keystone"))}
    return {"game": game, "langs": langs, "orbit_radii": radii, "trees": trees, "nodes": nodes, "edges": edges,
            "frames": frames, "warnings": warnings}


def _option(key: str, effect: dict, langs: list, db: dict, by_id: dict, known: set, same: bool) -> dict:
    shown = [line for line in effect["stats"] if not is_hidden(line)]
    hidden = [plain(line) for line in effect["stats"] if is_hidden(line)]
    option = {"id": effect["effect"], "text": {}, "confirmed": same and all(wording(s) in known for s in shown)}
    for lang in langs:
        lines = shown
        for local in (db.get(lang, {}).get(key) or {}).get("variantEffects") or []:
            if local["effect"] == effect["effect"]:
                lines = [line for line in local["stats"] if not is_hidden(line)]
        option["text"][lang] = [plain(line) for line in lines]
    if not shown:   # the whole effect is a hidden stat, as for item rarity on The Journey Ahead
        for lang in langs:
            option["text"][lang] = [
                stat_text(line, by_id[lang]) or stat_text(line, by_id["en"]) or plain(line) for line in effect["stats"]]
        option["confirmed"] = same and all(stat_text(line, by_id["en"]) for line in effect["stats"])
    elif hidden:
        option["hidden"] = hidden
    return option


def art_paths(data: dict) -> list[str]:
    paths = {node["icon"] for node in data["nodes"].values() if node["icon"]}
    for tree in data["trees"].values():
        paths |= {tree["background"]["art"], tree["start"]}
    for pair in data["frames"].values():
        paths |= set(pair)
    return sorted(paths)


# ---------------------------------------------------------------------- download and cache
def cache_dir() -> Path:
    env = os.environ.get("POB_MCP_HOME")
    return (Path(env).expanduser() if env else Path.home() / ".cache" / "pobpoe2mcp") / "atlas"


def download(url: str) -> tuple[bytes, str]:
    """Body and Last-Modified; two more attempts if the server is busy or the connection breaks."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                return reply.read(), reply.headers.get("Last-Modified") or ""
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise AtlasError(f"{url} answered HTTP {exc.code}") from exc
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError) as exc:
            if attempt == 2:
                raise AtlasError(f"{url} is unreachable: {getattr(exc, 'reason', exc)}") from exc
        time.sleep(2 * (attempt + 1))
    raise AssertionError


def art_file(folder: Path, path: str) -> Path:
    if not re.fullmatch(r"Art/[\w /.-]+", path) or ".." in path:
        raise AtlasError(f"unexpected art path in the data: {path!r}")
    return folder / "art" / (path + ".webp")


def shrink(body: bytes, width: int) -> bytes:
    try:
        from PIL import Image
    except ImportError:
        return body
    image = Image.open(io.BytesIO(body))
    if image.width <= width:
        return body
    out = io.BytesIO()
    image.resize((width, round(image.height * width / image.width)), Image.LANCZOS).save(
        out, "WEBP", quality=75, method=5)
    return out.getvalue()


def fetch(langs: list[str], poe2db_version: str) -> dict:
    game = download(REPOE_VERSION)[0].decode().strip()
    if not re.fullmatch(r"\d+(\.\w+)+", game):
        raise AtlasError(f"unexpected game version from RePoE: {game[:60]!r}")
    folder = cache_dir() / game
    if (folder / "data.json").is_file():   # keep the languages that are there
        langs = langs + load(game)[0]["langs"]
    langs = ["en", *(lang for lang in dict.fromkeys(langs) if lang != "en")]
    urls = {}
    for lang in langs:
        directory, code = LANGS[lang]
        prefix = REPOE + ("" if lang == "en" else urllib.request.quote(directory) + "/")
        urls["repoe", lang] = prefix + "passive_skill_trees/Atlas.min.json"
        for name in STAT_FILES:
            urls[name, lang] = f"{prefix}stat_translations/{name}.min.json"
        urls["poe2db", lang] = f"{POE2DB}data/atlas-skill-tree/{poe2db_version}/data_{code}.json"
        urls["page", lang] = f"{POE2DB}{code}/Atlas_passive_skill"
    with ThreadPoolExecutor(4) as pool:   # at most four requests at a time
        replies = dict(zip(urls, pool.map(download, urls.values())))
        try:
            parsed = {key: (body.decode("utf-8") if key[0] == "page" else json.loads(body))
                      for key, (body, _) in replies.items()}
        except ValueError as exc:
            raise AtlasError(f"a source did not return the expected JSON: {exc}") from exc
        try:
            data = merge(game, *({lang: parsed[source, lang] for lang in langs} for source in ("repoe", "poe2db", "page")),
                         {lang: [entry for name in STAT_FILES for entry in parsed[name, lang]] for lang in langs})
        except (KeyError, IndexError, TypeError) as exc:
            raise AtlasError(f"the format of a source changed ({type(exc).__name__}: {exc})") from exc
        data["fetched"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        data["sources"] = [{"url": urls[key], "modified": replies[key][1]} for key in (("repoe", "en"), ("poe2db", "en"))]

        folder.mkdir(parents=True, exist_ok=True)

        def get_art(path: str) -> str | None:
            target = art_file(folder, path)
            if target.is_file():
                return None
            try:
                body = download(CDN + urllib.request.quote(path) + ".webp")[0]
            except AtlasError as exc:
                return str(exc)
            if body[8:12] != b"WEBP":
                return f"{path} is not a webp file"
            target.parent.mkdir(parents=True, exist_ok=True)
            replace(target, shrink(body, MAIN_BG_PIXELS) if path == MAIN_BG else body)
            return None

        lost = [error for error in pool.map(get_art, art_paths(data)) if error]
    data["warnings"] += [f"Art is missing, the page draws without it: {error}" for error in lost]
    replace(folder / "data.json", json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode())
    return data


def replace(target: Path, body: bytes) -> None:
    part = target.with_name(target.name + ".part")
    try:
        part.write_bytes(body)
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)


def load(game: str | None = None) -> tuple[dict, Path]:
    """The cached data of a game version, by default the one fetched last."""
    found = []
    for file in cache_dir().glob(f"{game or '*'}/data.json"):
        data = json.loads(file.read_text(encoding="utf-8"))
        found.append((data["fetched"], file.parent, data))
    if not found:
        raise AtlasError(f"no atlas data{f' for {game}' if game else ''} in {cache_dir()}; run 'fetch' first")
    _, folder, data = max(found, key=lambda item: item[0])
    return data, folder


# ---------------------------------------------------------------------- plan
def neighbours(data: dict) -> dict[str, set[str]]:
    linked: dict[str, set[str]] = {key: set() for key in data["nodes"]}
    for a, b, _ in data["edges"]:
        linked[a].add(b)
        linked[b].add(a)
    return linked


def costs_point(node: dict) -> bool:
    return node["type"] != "start" and not node.get("free")


def label(data: dict, key: str) -> str:
    node = data["nodes"].get(key)
    return f"{key} ({node['name']['en'] or node['type']})" if node else key


def read_plan(path: Path) -> dict:
    try:
        plan = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise AtlasError(f"cannot read {path}: {exc}") from exc
    if not isinstance(plan, dict) or not isinstance(plan.get("trees"), dict):
        raise AtlasError("the plan needs an object 'trees'")
    for name, entry in plan["trees"].items():
        if not isinstance(entry, dict):
            raise AtlasError(f"tree {name}: expected an object")
        for field, kind in (("allocated", list), ("targets", list), ("order", list), ("stages", list),
                            ("choices", dict), ("notes", dict)):
            if not isinstance(entry.get(field, kind()), kind):
                raise AtlasError(f"tree {name}: '{field}' must be a JSON {'list' if kind is list else 'object'}")
        for field in ("allocated", "targets", "order"):
            if field in entry:
                entry[field] = [str(key) for key in entry[field]]
        if entry.get("points", 0) is None:
            del entry["points"]
        if not isinstance(entry.get("fill", True), bool):
            raise AtlasError(f"tree {name}: 'fill' must be true or false")
        points = entry.get("points", 0)
        if (not isinstance(points, int) or isinstance(points, bool) or points < 0):
            raise AtlasError(f"tree {name}: 'points' must be a number of points")
        for stage in entry.get("stages", []):
            if not isinstance(stage, dict) or "until" not in stage or "title" not in stage:
                raise AtlasError(f"tree {name}: every stage needs 'title' and 'until' (a node id)")
    read_texts(plan)
    return plan


def read_texts(plan: dict) -> None:
    """The page builds tables and links from these fields, so a wrong type would break it."""
    for field in ("sections", "sources"):
        entries = plan.get(field, [])
        if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
            raise AtlasError(f"'{field}' must be a list of objects")
    for field in ("lang", "game_lang", "search"):
        if not isinstance(plan.get(field, ""), str):
            raise AtlasError(f"'{field}' must be a string")
    if not isinstance(plan.get("ui", {}), dict):
        raise AtlasError("'ui' must be an object")
    for section in plan.get("sections", []):
        where = f"section '{section.get('title', '')}'"
        if not isinstance(section.get("items", []), list):
            raise AtlasError(f"{where}: 'items' must be a list")
        table = section.get("table", {"head": [], "rows": []})
        if not (isinstance(table, dict) and isinstance(table.get("head"), list) and isinstance(table.get("rows"), list)
                and all(isinstance(row, list) for row in table["rows"])):
            raise AtlasError(f"{where}: 'table' needs the list 'head' and the list of lists 'rows'")


def validate(data: dict, plan: dict) -> tuple[list[str], list[str], list[str]]:
    """Errors, warnings and a per-tree report."""
    nodes, linked = data["nodes"], neighbours(data)
    errors, warnings, report = [], [], []
    if plan.get("game") and plan["game"] != data["game"]:
        warnings.append(f"the plan was made for game version {plan['game']}, the data is {data['game']}")
    for name, entry in plan["trees"].items():
        tree = data["trees"].get(name)
        if not tree:
            errors.append(f"{name}: no such tree; there are {', '.join(data['trees'])}")
            continue
        seen, cost, gates = {tree["root"]}, 0, []
        allocated, order = entry.get("allocated", []), entry.get("order", [])
        if entry.get("targets") and not order:
            errors.append(f"{name}: there are targets but no order; run 'route' first")
            continue
        waiting = set(allocated)

        def place(key: str, where: str) -> bool:
            nonlocal cost
            node = nodes.get(key)
            if node is None or node["tree"] != name:
                errors.append(f"{name}, {where}: {label(data, key)} is not a node of this tree")
                return False
            if key == tree["root"]:
                errors.append(f"{name}, {where}: {key} is the start node, leave it out")
                return False
            if key in seen:
                errors.append(f"{name}, {where}: {label(data, key)} is listed twice")
                return False
            joined = bool(linked[key] & seen)
            seen.add(key)
            cost += costs_point(node)
            return joined

        # the player's existing nodes have no order, so take whichever is reachable
        while waiting:
            ready = [key for key in waiting if key in linked and linked[key] & seen]
            if not ready:
                break
            for key in ready:
                place(key, "allocated")
                waiting.discard(key)
        for key in sorted(waiting):
            if place(key, "allocated") is False and key in nodes and nodes[key]["tree"] == name and key != tree["root"]:
                errors.append(f"{name}, allocated: {label(data, key)} is not connected to the start")
        if len(set(allocated)) != len(allocated):
            errors.append(f"{name}, allocated: a node is listed twice")
        for step, key in enumerate(order, 1):
            before = len(errors)
            joined = place(key, f"step {step}")
            if not joined and len(errors) == before:
                errors.append(f"{name}, step {step}: {label(data, key)} touches no earlier node")
            for line in (nodes.get(key, {}).get("requires") or {}).get("en", []):
                if line.startswith("Requires") and line not in (gate for _, gate in gates):
                    gates.append((step, line))
        limit = entry.get("points", tree["points"])
        if limit > tree["points"]:
            errors.append(f"{name}: 'points' is {limit}, the tree holds {tree['points']}")
        if cost > limit:
            errors.append(f"{name}: the plan costs {cost} points, {limit} are available")
        for key in entry.get("targets", []):
            if key not in seen:
                warnings.append(f"{name}: the order does not reach the target {label(data, key)}; "
                                "if points allow it, run 'route' again")
        ends = [order.index(str(stage["until"])) for stage in entry.get("stages", []) if str(stage["until"]) in order]
        if ends != sorted(set(ends)):
            errors.append(f"{name}: the stages do not follow the order of the nodes that end them")
        for stage in entry.get("stages", []):
            if str(stage["until"]) not in order:
                errors.append(f"{name}: stage '{stage['title']}' ends at {label(data, str(stage['until']))}, "
                              "which is not in the order")
        for key, option in entry.get("choices", {}).items():
            node = nodes.get(key)
            options = {str(o["id"]): o for o in (node or {}).get("options", [])}
            if node is None or node["tree"] != name or node["type"] != "choice":
                errors.append(f"{name}: choice for {label(data, key)}, which is not a choice node of this tree")
            elif str(option) not in options:
                errors.append(f"{name}: {label(data, key)} has no option {option}; it has {', '.join(options)}")
            else:
                if key not in seen:
                    warnings.append(f"{name}: choice for {label(data, key)}, which the plan does not take")
                if not options[str(option)]["confirmed"]:
                    warnings.append(f"{name}: the text of option {option} of {label(data, key)} may be out of date")
        for key in entry.get("notes", {}):
            if key not in seen:
                warnings.append(f"{name}: note for {label(data, key)}, which the plan does not take")
        for key in [*allocated, *order]:
            if nodes.get(key, {}).get("type") == "choice" and key not in entry.get("choices", {}):
                warnings.append(f"{name}: no option chosen in {label(data, key)}")
        report.append(f"{name}: {len(allocated)} allocated + {len(order)} planned, {cost} of {limit} points")
        report += [f"  from step {step}: {gate}" for step, gate in gates]
    return errors, warnings, report


def route(data: dict, name: str, allocated: list[str], targets: list[str], limit: int, fill: bool) -> list[str]:
    """Allocation order that reaches the targets one after another by the cheapest paths. With fill, the rest of
    the tree follows: notables and choice nodes before small ones, nodes without a requirement first."""
    nodes, linked = data["nodes"], neighbours(data)
    members = {key for key, node in nodes.items() if node["tree"] == name}
    unknown = [key for key in [*allocated, *targets] if key not in members]
    if unknown:
        raise AtlasError(f"{name}: not nodes of this tree: {', '.join(label(data, key) for key in unknown)}")
    seen, order = {data["trees"][name]["root"], *allocated}, []

    def gated(key: str) -> bool:
        return any(line.startswith("Requires") for line in (nodes[key].get("requires") or {}).get("en", []))

    def paths() -> dict[str, tuple[int, list[str]]]:
        """Cheapest way to every node: a requirement counts only if the way leads through the node."""
        best: dict[str, tuple[int, list[str]]] = {}
        queue = [(0, 0, [key]) for key in sorted(seen)]
        while queue:
            cost, _, way = heapq.heappop(queue)
            here = way[-1]
            if here in best:
                continue
            best[here] = (cost, [key for key in way if key not in seen])
            through = cost + (GATE_COST if here not in seen and gated(here) else 0)
            for key in linked[here] & members - best.keys():
                heapq.heappush(queue, (through + costs_point(nodes[key]), len(way), [*way, key]))
        return best

    def take(way: list[str]) -> bool:
        nonlocal spent
        for key in way:
            if spent + costs_point(nodes[key]) > limit:
                return False
            spent += costs_point(nodes[key])
            seen.add(key)
            order.append(key)
        return True

    spent = sum(costs_point(nodes[key]) for key in set(allocated))
    for target in targets:
        if target in seen:
            continue
        ways = paths()
        if target not in ways:
            raise AtlasError(f"{name}: {label(data, target)} cannot be reached")
        if not take(ways[target][1]):
            return order
    while fill:
        ways = paths()
        rest = [key for key in ways if key not in seen and costs_point(nodes[key])]
        if not rest:
            break
        nearest = min(rest, key=lambda key: (
            nodes[key]["type"] == "small", gated(key), ways[key][0], int(key)))
        if not take(ways[nearest][1]):
            break
    return order


# ---------------------------------------------------------------------- page
def render(data: dict, folder: Path, plan: dict) -> str:
    lang = plan.get("lang", "en")
    game = plan.get("game_lang", "en")
    if game not in data["langs"]:
        raise AtlasError(f"no text in '{game}' in the cache; run 'fetch --lang {game}'")
    second = lang if lang != game else "en"
    images, lost = {}, []
    for path in art_paths(data):
        file = art_file(folder, path)
        if file.is_file():
            images[path] = "data:image/webp;base64," + base64.b64encode(file.read_bytes()).decode()
        else:
            lost.append(path)
    if lost:
        print(f"WARNING {len(lost)} art files are missing in the cache; run 'fetch' again", file=sys.stderr)
    nodes = {}
    for key, node in data["nodes"].items():
        item = {k: node[k] for k in ("tree", "type", "x", "y", "gx", "gy", "group", "orbit", "icon")}
        item |= {"name": node["name"][game], "stats": node["stats"][game]}
        if node["name"].get(second, item["name"]) != item["name"]:
            item["second"] = node["name"][second]
        if node.get("free"):
            item["free"] = True
        if node.get("requires"):
            item["requires"] = node["requires"][game]
        if node.get("options"):
            item["options"] = [{"id": o["id"], "text": o["text"][game], "ok": o["confirmed"]} for o in node["options"]]
        nodes[key] = item
    names = [name for name in plan["trees"]] + [name for name in data["trees"] if name not in plan["trees"]]
    trees = [{"id": name, **{k: data["trees"][name][k] for k in ("root", "points", "background", "start")},
              "plan": plan["trees"].get(name)} for name in names]
    payload = {"game": data["game"], "fetched": data["fetched"][:10], "radii": data["orbit_radii"], "nodes": nodes,
               "edges": data["edges"], "frames": data["frames"], "trees": trees,
               "plan": {key: value for key, value in plan.items() if key != "trees"}}

    def embed(value: object) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")

    search = html.escape(plan.get("search", ""))
    parts = {"LANG": html.escape(lang), "TITLE": html.escape(str(plan.get("title") or "PoE2 atlas plan")),
             "SEARCH": f'\n<meta name="claude:search" content="{search}">' if search else "",
             "DATA": embed(payload), "IMAGES": embed(images)}
    return re.sub(r"\{\{([A-Z]+)\}\}", lambda match: parts[match[1]], TEMPLATE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------- commands
def cmd_fetch(args) -> int:
    data = fetch(args.lang, args.poe2db_version)
    folder = cache_dir() / data["game"]
    options = [o for node in data["nodes"].values() for o in node.get("options", [])]
    print(f"Game version {data['game']}, languages {', '.join(data['langs'])}, in {folder}")
    for source in data["sources"]:
        print(f"  {source['url']} (modified {source['modified'] or 'unknown'})")
    print(f"{len(data['nodes'])} nodes, {len(data['edges'])} connections, {len(options)} choice options, "
          f"{sum(not o['confirmed'] for o in options)} of them not confirmed for this version")
    for name, tree in data["trees"].items():
        print(f"  {name}: {tree['points']} points")
    for warning in data["warnings"]:
        print("WARNING " + warning)
    return 0


def cmd_list(args) -> int:
    data, _ = load(args.game)
    lang = args.lang
    if lang not in data["langs"]:
        raise AtlasError(f"no text in '{lang}' in the cache; run 'fetch --lang {lang}'")
    if args.tree and args.tree not in data["trees"]:
        raise AtlasError(f"no tree '{args.tree}'; there are {', '.join(data['trees'])}")
    if not (args.tree or args.search or args.type):
        print(f"Game version {data['game']}, fetched {data['fetched']}")
        for name, tree in data["trees"].items():
            kinds = [node["type"] for node in data["nodes"].values() if node["tree"] == name]
            print(f"{name}: {tree['points']} points, {kinds.count('notable')} notables, "
                  f"{kinds.count('choice')} choice nodes, start {tree['root']}")
        return 0
    linked, away = neighbours(data), {tree["root"]: 0 for tree in data["trees"].values()}
    queue = list(away)
    for key in queue:
        for other in sorted(linked[key] - away.keys()):
            away[other] = away[key] + 1
            queue.append(other)
    kinds = [kind.strip() for kind in args.type.split(",")] if args.type else []
    if set(kinds) - {"small", "notable", "choice", "start"}:
        raise AtlasError(f"--type takes small, notable, choice and start, not {args.type!r}")
    result = {}
    for key, node in sorted(data["nodes"].items(), key=lambda item: (away.get(item[0], 999), int(item[0]))):
        if (args.tree and node["tree"] != args.tree) or (kinds and node["type"] not in kinds):
            continue
        if args.search and args.search.lower() not in json.dumps(
                [node["name"], node["stats"], node.get("options"), node.get("requires")], ensure_ascii=False).lower():
            continue
        result[key] = node | {"distance": away.get(key), "linked": sorted(linked[key], key=int)}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0
    for key, node in result.items():
        name = node["name"][lang] + (f" / {node['name']['en']}" if lang != "en" else "")
        print(f"{key} {name} [{node['tree']}, {node['type']}{', free' if node.get('free') else ''}, "
              f"distance {node['distance']}, next to {' '.join(node['linked'])}]")
        for line in (node.get("requires") or {}).get(lang, []) + node["stats"][lang]:
            print("    " + line)
        for option in node.get("options", []):
            extra = [f"hidden: {line}" for line in option.get("hidden", [])]
            flag = "" if option["confirmed"] else " (possibly out of date)"
            print(f"    - {option['id']}: {'; '.join(option['text'][lang] + extra)}{flag}")
    return 0


def report_validation(data: dict, plan: dict) -> bool:
    errors, warnings, report = validate(data, plan)
    for line in report:
        print(line)
    for line in warnings:
        print("WARNING " + line)
    for line in errors:
        print("ERROR " + line)
    print(f"{'FAILED' if errors else 'OK'}: {len(errors)} errors, {len(warnings)} warnings, game version {data['game']}")
    return not errors


def cmd_validate(args) -> int:
    data, _ = load(args.game)
    return 0 if report_validation(data, read_plan(args.plan)) else 1


def cmd_route(args) -> int:
    data, _ = load(args.game)
    plan = read_plan(args.plan)
    for name, entry in plan["trees"].items():
        if "targets" not in entry:
            continue
        if name not in data["trees"]:
            raise AtlasError(f"no tree '{name}'; there are {', '.join(data['trees'])}")
        limit = min(entry.get("points", data["trees"][name]["points"]), data["trees"][name]["points"])
        entry["order"] = route(data, name, entry.get("allocated", []), entry["targets"], limit, entry.get("fill", True))
    plan["game"] = data["game"]
    replace(args.plan, (json.dumps(plan, ensure_ascii=False, indent=1) + "\n").encode())
    return 0 if report_validation(data, plan) else 1


def cmd_render(args) -> int:
    data, folder = load(args.game)
    plan = read_plan(args.plan)
    if not report_validation(data, plan):
        return 1
    page = render(data, folder, plan).encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    replace(args.output, page)
    print(f"{args.output.resolve()}: {len(page) / 1e6:.2f} MB")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="PoE2 atlas passive trees: data, plan, page")
    commands = parser.add_subparsers(dest="command", required=True)

    sub = commands.add_parser("fetch", help="download data and art into the cache")
    sub.add_argument("--lang", action="append", default=[], choices=list(LANGS), help="extra text language, repeatable")
    sub.add_argument("--poe2db-version", default="1.0", help="version in poe2db's data address (default: 1.0)")
    sub.set_defaults(run=cmd_fetch)

    def with_data(name: str, run, text: str) -> argparse.ArgumentParser:
        command = commands.add_parser(name, help=text)
        command.add_argument("--game", help="cached game version (default: the one fetched last)")
        command.set_defaults(run=run)
        return command

    sub = with_data("list", cmd_list, "print the trees or the nodes of a tree")
    sub.add_argument("tree", nargs="?")
    sub.add_argument("--lang", default="en", choices=list(LANGS))
    sub.add_argument("--type", help="comma-separated: small, notable, choice, start")
    sub.add_argument("--search", help="text in any language that is in the cache")
    sub.add_argument("--json", action="store_true")
    with_data("route", cmd_route, "turn 'targets' into a complete 'order' in the plan file").add_argument("plan", type=Path)
    with_data("validate", cmd_validate, "check a plan").add_argument("plan", type=Path)
    sub = with_data("render", cmd_render, "write the page")
    sub.add_argument("plan", type=Path)
    sub.add_argument("-o", "--output", type=Path, default=Path("index.html"))

    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except AtlasError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
    except (OSError, UnicodeError) as exc:
        print(f"ERROR {type(exc).__name__}: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
