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
    return {
        "quests": quests["quests"],
        "places": constant(html, "PLACES"),
        "links": constant(html, "QLOCS"),
        "objects": constant(html, "QUEST_OBJS"),
        "zones": zones,
    }


def spot(zone, x, y, label=""):
    return {"map": zone, "x": round(x / 1000, 4), "y": round(y / 1000, 4), "label": label}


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
    built, translated, total = [], 0, 0
    for quest in parsed["quests"]:
        maps = quest.get("maps") or list(parsed["zones"])
        steps = []
        for step in quest.get("o", []):
            text = korean(step["t"])
            translated += text != step["t"].strip()
            steps.append({"text": text, "text_en": step["t"].strip(), "note": "", "spots": []})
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
    return {"zones": parsed["zones"], "quests": built, "translated": translated, "texts": total}
