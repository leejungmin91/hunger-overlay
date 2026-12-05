import json
import re
import urllib.request

from .locres import translate

URL = "https://hungermap.app/"
ZONES = {"jacques": "Jacques Bridge", "sarlat": "Sarlat Farm", "sombre": "Sombre Forest"}


def fetch(url=URL, timeout=60):
    request = urllib.request.Request(url, headers={"User-Agent": "hunger-overlay (personal use)"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8")


def script(html, name):
    found = re.search(r'<script[^>]*id="%s"[^>]*>(.*?)</script>' % name, html, re.S)
    return json.loads(found.group(1)) if found else None


def constant(html, name):
    found = re.search(r"const %s\s*=\s*(?=\{)" % name, html)
    if not found:
        return {}
    try:
        return json.JSONDecoder().raw_decode(html, found.end())[0]
    except ValueError:
        return {}


def parse(html):
    quests = script(html, "questData")
    if not quests or not quests.get("quests"):
        raise ValueError("no quest data on the page")
    zones = dict(re.findall(r'\{\s*id:"([a-z]+)",\s*name:"([^"]+)"', html)) or dict(ZONES)
    nodes = {}
    found = re.search(r"const NODE_FOR\s*=\s*\{(.*?)\};", html, re.S)
    for item, kinds in re.findall(r'"?([\w-]+)"?\s*:\s*\[([^\]]*)\]', found.group(1) if found else ""):
        nodes[item] = re.findall(r'"([^"]+)"', kinds)
    return {
        "loot": script(html, "lootData") or {"families": [], "items": {}},
        "markers": script(html, "markerData") or {},
        "nodes": nodes,
        "quests": quests["quests"],
        "places": constant(html, "PLACES"),
        "links": constant(html, "QLOCS"),
        "objects": constant(html, "QUEST_OBJS"),
        "zones": zones,
    }


def spot(zone, x, y, label=""):
    return {"map": zone, "x": round(x / 1000, 4), "y": round(y / 1000, 4), "label": label}


def sources(parsed, item, korean, best=20.0, fallback=10.0):
    kinds = {family["id"]: family for family in parsed["loot"].get("families", [])}
    present = {row[0] for rows in parsed["markers"].values() for row in rows}
    chances = [
        (chance, family)
        for family, _, chance in parsed["loot"].get("items", {}).get(item, [])
        if family in present and kinds.get(family, {}).get("kind") != "enemy"
    ]
    chosen = [family for chance, family in chances if chance >= best]
    if not chosen and chances:
        chance, family = max(chances)
        chosen = [family] if chance >= fallback else []
    chosen += [kind for kind in parsed["nodes"].get(item, []) + [item] if kind in present and kind not in chosen]
    if not chosen:
        return None
    points = {}
    for zone, rows in parsed["markers"].items():
        here = [[round(row[1] / 1000, 4), round(row[2] / 1000, 4)] for row in rows if row[0] in chosen]
        if here:
            points[zone] = here
    names = [korean(kinds[kind]["name"]) if kind in kinds else korean(kind.replace("-", " ").capitalize()) for kind in chosen]
    return {"from": names, "points": points}


def build(parsed, found=None):
    found = found or {}
    korean = lambda text: translate(text, found) or text.strip()
    places = {}
    for zone, rows in parsed["places"].items():
        for name, _, x, y in rows:
            places.setdefault(name, []).append((zone, x, y))
    objects = {}
    for zone, rows in parsed["objects"].items():
        for x, y, quest, label in rows:
            objects.setdefault(quest, []).append(spot(zone, x, y, korean(label)))
    built, translated, total, finds = [], 0, 0, {}
    for quest in parsed["quests"]:
        maps = quest.get("maps") or list(parsed["zones"])
        steps = []
        for step in quest.get("o", []):
            text = korean(step["t"])
            translated += text != step["t"].strip()
            items = []
            for item, *_ in step.get("i", []):
                if item not in finds:
                    finds[item] = sources(parsed, item, korean)
                if finds[item]:
                    items.append(item)
            steps.append({"text": text, "text_en": step["t"].strip(), "note": "", "spots": [], "items": items})
        for index, name in parsed["links"].get(quest["id"], []):
            if 0 <= index < len(steps):
                steps[index]["spots"] += [spot(z, x, y, korean(name)) for z, x, y in places.get(name, []) if z in maps]
        name = korean(quest["n"])
        translated += name != quest["n"].strip()
        total += 1 + len(steps)
        built.append({
            "id": quest["id"],
            "name": name,
            "name_en": quest["n"].strip(),
            "giver": quest.get("g", ""),
            "maps": maps,
            "objectives": steps,
            "spots": objects.get(quest["id"], []),
        })
    finds = {item: value for item, value in finds.items() if value}
    return {"zones": parsed["zones"], "quests": built, "sources": finds, "translated": translated, "texts": total}
