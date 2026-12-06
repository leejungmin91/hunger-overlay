import json
import math
import time
import urllib.request

URL = "https://hungermap.wiki/"
ZONES = {"sarlat": "sarlat-farm", "jacques": "jacques-bridge", "sombre": "sombre-forest"}
ZOOM = 3
TILE = 256
CATS = (
    "extraction",
    "location",
    "boss",
    "dungeon_entrance",
    "door_locked",
    "quest",
    "container",
    "resource",
    "trap",
    "spawner",
    "player_spawn",
)


def get(url, timeout=60):
    request = urllib.request.Request(url, headers={"User-Agent": "hunger-overlay (personal use)"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def zone_url(slug, base=URL):
    return f"{base}maps/data/{slug}.json"


def tile_url(slug, z, x, y, base=URL):
    return f"{base}media/maps/{slug}/{z}/{x}/{y}.webp"


def tiles(zoom=ZOOM):
    side = 2**zoom
    return [(x, y) for x in range(side) for y in range(side)]


def number(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def parse(data, korean):
    if not isinstance(data, dict):
        raise ValueError("zone data is not an object")
    size = data.get("image_size")
    width, height = (number(size[0]), number(size[1])) if isinstance(size, list) and len(size) == 2 else (4096.0, 4096.0)
    if not width or not height or width <= 0 or height <= 0:
        raise ValueError("bad image size")
    kinds = []
    for kind in data.get("kinds") if isinstance(data.get("kinds"), list) else []:
        kind = kind if isinstance(kind, dict) else {}
        ref = kind.get("ref")
        name = kind.get("name") if isinstance(kind.get("name"), str) else ""
        kinds.append(
            {
                "cat": kind.get("cat") if isinstance(kind.get("cat"), str) else "",
                "sub": kind.get("sub") if isinstance(kind.get("sub"), str) else "",
                "name": korean(name),
                "name_en": name,
                "ref": ref.get("id", "") if isinstance(ref, dict) and isinstance(ref.get("id"), str) else "",
            }
        )
    markers = []
    for row in data.get("markers") if isinstance(data.get("markers"), list) else []:
        if not isinstance(row, list) or len(row) < 4 or type(row[1]) is not int or not 0 <= row[1] < len(kinds):
            continue
        x, y = number(row[2]), number(row[3])
        if x is None or y is None or not 0 <= x <= width or not 0 <= y <= height:
            continue
        floor = row[4] if len(row) > 4 and type(row[4]) is int else 0
        quests = [q for q in row[6] if isinstance(q, str)] if len(row) > 6 and isinstance(row[6], list) else []
        markers.append([row[1], round(x / width, 5), round(y / height, 5), floor] + ([quests] if quests else []))
    counts = {}
    for kind, *_ in markers:
        cat = kinds[kind]["cat"]
        counts[cat] = counts.get(cat, 0) + 1
    title = data.get("name") if isinstance(data.get("name"), str) else ""
    return {"name": korean(title) if title else "", "name_en": title, "kinds": kinds, "markers": markers, "counts": counts}


def whole(body):
    return len(body) >= 12 and body[:4] == b"RIFF" and body[8:12] == b"WEBP" and int.from_bytes(body[4:8], "little") + 8 == len(body)


def kept(path):
    try:
        return whole(path.read_bytes())
    except OSError:
        return False


def fetch_zone(slug, folder, korean, base=URL, fetch=get, pause=0.05, refresh=False):
    data = parse(json.loads(fetch(zone_url(slug, base))), korean)
    folder.mkdir(parents=True, exist_ok=True)
    got = 0
    for x, y in tiles():
        path = folder / f"{ZOOM}_{x}_{y}.webp"
        if not refresh and kept(path):
            continue
        body = fetch(tile_url(slug, ZOOM, x, y, base))
        if not whole(body):
            raise ValueError(f"broken map tile {x},{y}")
        part = path.with_suffix(".part")
        part.write_bytes(body)
        part.replace(path)
        got += 1
        if pause:
            time.sleep(pause)
    data["tiles"] = {"zoom": ZOOM, "size": TILE, "side": 2**ZOOM}
    data["fetched_tiles"] = got
    return data
