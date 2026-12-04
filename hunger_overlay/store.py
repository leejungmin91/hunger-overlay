import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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
    return json.loads(quests_path().read_text(encoding="utf-8"))


def save_quests(quests):
    (DATA / "quests.json").write_text(json.dumps(quests, ensure_ascii=False, indent=1), encoding="utf-8")


def map_image(name):
    if not name:
        return None
    for suffix in (".png", ".jpg", ".jpeg"):
        path = DATA / "maps" / (name + suffix)
        if path.exists():
            return path
    return None
