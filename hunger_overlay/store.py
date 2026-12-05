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
}


def load_config():
    config = dict(DEFAULTS)
    if CONFIG.exists():
        config.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    return config


def save_config(config):
    CONFIG.write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8")


def quests_path():
    own = DATA / "quests.json"
    return own if own.exists() else DATA / "quests.example.json"


def load_quests():
    path = quests_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def own_quests():
    path = DATA / "quests.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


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
    for quest in quests:
        for objective in quest.get("objectives", []) if quest.get("name") == name else []:
            if objective.get("text") == text:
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
