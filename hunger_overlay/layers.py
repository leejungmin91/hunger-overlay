import re

from . import match, names, site

LAYERS = [
    ("extraction", "탈출", "balloon", "#45b883", True),
    ("location", "지명", "map-pin", "#d9c79a", True),
    ("boss", "보스", "skull", "#e5534b", True),
    ("dungeon_entrance", "던전 입구", "arrow-down-to-line", "#a3a9b0", True),
    ("door_locked", "잠긴 문", "lock", "#efe3bf", True),
    ("quest", "퀘스트 목표", "scroll-text", "#e9a23b", True),
    ("container", "상자", "package", "#b08a5a", False),
    ("resource", "자원", "sprout", "#7fb069", False),
    ("trap", "함정", "triangle-alert", "#c084fc", False),
    ("spawner", "적", "swords", "#d0605e", False),
    ("player_spawn", "시작 지점", "footprints", "#8fb3d9", False),
]
DENSE = {"container", "resource", "spawner"}
FLOORS = ("all", "surface", "dungeon")
NEAR = 0.012
HANGUL = re.compile("[가-힣]")
LABELS = {cat: label for cat, label, _, _, _ in LAYERS}
KIND_COLORS = ["#4f8fe8", "#f0c35a", "#5fbf8f", "#e07a5f", "#b392f0", "#7dd3fc", "#f9a8d4", "#a3e635"]


def defaults():
    return [cat for cat, _, _, _, on in LAYERS if on]


def on_floor(marker, floor):
    return floor == "all" or (marker[3] == 0) == (floor == "surface")


def visible(zone, shown, floor="all"):
    kinds = zone.get("kinds", [])
    return [m for m in zone.get("markers", []) if kinds[m[0]]["cat"] in shown and on_floor(m, floor)]


def counts(zone, floor="all"):
    found = {}
    for m in zone.get("markers", []):
        if on_floor(m, floor):
            cat = zone["kinds"][m[0]]["cat"]
            found[cat] = found.get(cat, 0) + 1
    return found


def cluster(points, cell):
    cells = {}
    for point in points:
        cells.setdefault((int(point[0] // cell), int(point[1] // cell)), []).append(point)
    groups = []
    for items in cells.values():
        n = len(items)
        groups.append((sum(p[0] for p in items) / n, sum(p[1] for p in items) / n, items))
    return groups


def radius(n):
    return 9 if n < 5 else 11 if n < 10 else 13 if n < 20 else 15


def wiki_points(zone, english, floor="all"):
    wanted = english.strip().lower()
    kinds = zone.get("kinds", [])
    found = [m for m in zone.get("markers", []) if kinds[m[0]].get("name_en", "").strip().lower() == wanted]
    if not found:
        return None
    return [(m[1], m[2]) for m in found if on_floor(m, floor)]


def item_kinds(result, sources, zone_name, zone, floor="all"):
    found = {}
    for step in result.steps:
        for item in result.quest["objectives"][step.index].get("items", []):
            source = sources.get(item) or {}
            names = source.get("from") or []
            english = source.get("en") or []
            chances = source.get("chance") or []
            app = source.get("points", {}).get(zone_name, [])
            for index, label in enumerate(names):
                chance = chances[index] if index < len(chances) else None
                if label in found:
                    if item not in [entry[0] for entry in found[label]["items"]]:
                        found[label]["items"].append((item, source.get("item") or item, chance))
                    continue
                points = wiki_points(zone, english[index], floor) if index < len(english) and english[index] else None
                if points is None:
                    points = [] if floor == "dungeon" else [(p[0], p[1]) for p in app if (p[2] if len(p) > 2 and type(p[2]) is int else 0) == index]
                if points:
                    found[label] = {"name": label, "chance": chance, "items": [(item, source.get("item") or item, chance)], "points": points}
    return list(found.values())


def quest_spots(result, zone_name, zone, floor="all"):
    spots = [(s["x"], s["y"]) for s in match.spots(result) if s["map"] == zone_name] if floor != "dungeon" else []
    quest = result.quest.get("id")
    if quest:
        spots += [(m[1], m[2]) for m in zone.get("markers", []) if len(m) > 4 and quest in m[4] and on_floor(m, floor)]
    kept = []
    for x, y in spots:
        if all(abs(x - a) > NEAR or abs(y - b) > NEAR for a, b in kept):
            kept.append((x, y))
    return kept


def tracked(results, sources, zone_name, zone, floor="all"):
    quests = []
    for number, result in enumerate(results, 1):
        kinds = item_kinds(result, sources, zone_name, zone, floor)
        quests.append({"number": number, "result": result, "spots": quest_spots(result, zone_name, zone, floor), "kinds": kinds})
    return quests


def kind_name(kind):
    name = kind.get("name") or ""
    english = kind.get("name_en") or name
    if HANGUL.search(name):
        return name
    plain = english.replace(" (quest objective)", "").strip()
    found = names.korean(english) or site.KINDS.get(re.sub(r"[^a-z0-9]+", "-", english.lower()).strip("-"))
    return found or plain


def tip(kind, marker, quest_names):
    label = LABELS.get(kind.get("cat"), "")
    quests = [quest_names[q] for q in (marker[4] if len(marker) > 4 else []) if q in quest_names]
    objective = "(quest objective)" in (kind.get("name_en") or "")
    name = "" if objective and quests else kind_name(kind)
    lines = [name if name.startswith(label) else f"{label}: {name}" if name else label]
    lines += [f"퀘스트: {quest}" for quest in quests]
    return "\n".join(line for line in lines if line)


def group_tip(cat, names):
    found = {}
    for name in names:
        found[name] = found.get(name, 0) + 1
    top = sorted(found.items(), key=lambda pair: -pair[1])
    lines = [f"{LABELS.get(cat, cat)} {len(names)}개"] + [f"{name} {count}" for name, count in top[:4]]
    if len(top) > 4:
        lines.append(f"+{len(top) - 4}종")
    return "\n".join(lines)
