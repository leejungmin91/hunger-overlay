import json
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CONFIG = ROOT / "config.json"
DEFAULTS = {
    "monitor": 1,
    "language": "korean",
    "region": [0.72, 0.18, 0.27, 0.34],
    "panel": [0.72, 0.56],
    "interval_ms": 2000,
    "map_size": 260,
    "panel_map": False,
    "panel_show": False,
    "map_hotkey": "Ctrl+M",
}


def load_config():
    config = dict(DEFAULTS)
    if CONFIG.exists():
        config.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    return config


def save_config(config):
    CONFIG.write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8")


SITE = "site.json"
LOAD_LINES = 240
cache = {}


def read_json(path):
    stamp = path.stat().st_mtime_ns
    if cache.get(path, (None,))[0] != stamp:
        cache[path] = (stamp, json.loads(path.read_text(encoding="utf-8")))
    return cache[path][1]


def quests_path():
    own = DATA / "quests.json"
    return own if own.exists() else DATA / "quests.example.json"


def site_data():
    path = DATA / SITE
    return read_json(path) if path.exists() else {}


def wiki_dir():
    return DATA / "wiki"


def wiki_zone(zone):
    path = wiki_dir() / f"{zone}.json"
    try:
        return read_json(path) if path.exists() else {}
    except (OSError, ValueError):
        return {}


def save_wiki(zone, data):
    folder = wiki_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{zone}.json"
    part = path.with_suffix(".part")
    part.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    part.replace(path)


def wiki_tile(zone, x, y, zoom=3):
    return wiki_dir() / zone / f"{zoom}_{x}_{y}.webp"


def save_site(data):
    ensure()
    (DATA / SITE).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def own_quests():
    path = DATA / "quests.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def load_quests():
    site = site_data().get("quests", [])
    own_path = DATA / "quests.json"
    own = read_json(own_path) if own_path.exists() else []
    if not site and not own:
        example = DATA / "quests.example.json"
        return read_json(example) if example.exists() else []
    return merge(site, own)


def merge(site, own):
    by_id = {quest["id"]: quest for quest in own if quest.get("id")}
    by_name = {quest["name"]: quest for quest in own}
    merged, used = [], set()
    for quest in site:
        match = by_id.get(quest.get("id")) or by_name.get(quest["name"]) or by_name.get(quest.get("name_en"))
        if match:
            used.add(id(match))
        steps = {}
        for step in (match or {}).get("objectives", []):
            steps.setdefault(step.get("text"), step)
            if step.get("text_en"):
                steps[("en", step["text_en"])] = step
        objectives = []
        for objective in quest.get("objectives", []):
            joined = dict(objective)
            step = steps.get(("en", objective.get("text_en"))) or steps.get(objective["text"]) or steps.get(objective.get("text_en"))
            if step:
                joined["note"] = step.get("note") or ""
                if step.get("map") and step.get("x") is not None:
                    joined.update(map=step["map"], x=step["x"], y=step["y"])
            objectives.append(joined)
        merged.append({**quest, "objectives": objectives})
    return merged + [quest for quest in own if id(quest) not in used]


def skeleton(quest):
    return {
        "id": quest.get("id", ""),
        "name": quest["name"],
        "objectives": [
            {"text": step["text"], "text_en": step.get("text_en", ""), "note": ""} for step in quest.get("objectives", [])
        ],
    }


def find_own(own, quest):
    for mine in own:
        if quest.get("id") and mine.get("id") == quest["id"]:
            return mine
    names = {quest.get("name"), quest.get("name_en")} - {None, ""}
    return next((mine for mine in own if mine.get("name") in names), None)


def ensure_own(names):
    own = own_quests()
    added = []
    for quest in site_data().get("quests", []):
        if quest["name"] in names and find_own(own + added, quest) is None:
            added.append(skeleton(quest))
    if added:
        save_quests(added + own)
    return len(added)


def note_load(line):
    if not line:
        return
    import time

    try:
        DATA.mkdir(parents=True, exist_ok=True)
        path = DATA / "load.log"
        old = path.read_text(encoding="utf-8").splitlines()[-LOAD_LINES:] if path.exists() else []
        path.write_text("\n".join(old + [time.strftime("%Y-%m-%d %H:%M  ") + line]) + "\n", encoding="utf-8")
    except OSError:
        pass


def ensure():
    (DATA / "maps").mkdir(parents=True, exist_ok=True)
    return DATA


def map_names():
    folder = DATA / "maps"
    if not folder.exists():
        return []
    return sorted({path.stem for path in folder.iterdir() if path.suffix.lower() in (".png", ".jpg", ".jpeg")})


def set_spot(name, text, map_name, x, y):
    quests = own_quests()
    source = next((q for q in site_data().get("quests", []) if q["name"] == name), {"name": name})
    mine = find_own(quests, source)
    if mine is None and source.get("objectives"):
        mine = skeleton(source)
        quests.append(mine)
    if mine is None:
        return False
    english = {step.get("text_en") for step in source.get("objectives", []) if step["text"] == text} - {None, ""}
    for objective in mine.get("objectives", []):
        if objective.get("text") == text or english & {objective.get("text"), objective.get("text_en")}:
            objective.update(map=map_name, x=x, y=y)
            save_quests(quests)
            return True
    return False


def save_quests(quests):
    ensure()
    (DATA / "quests.json").write_text(json.dumps(quests, ensure_ascii=False, indent=1), encoding="utf-8")


def map_image(name):
    if not name:
        return None
    for suffix in (".png", ".jpg", ".jpeg"):
        path = DATA / "maps" / (name + suffix)
        if path.exists():
            return path
    return None
