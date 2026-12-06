import json
import re
import urllib.request

from .locres import translate

URL = "https://hungermap.app/"
ZONES = {"jacques": "Jacques Bridge", "sarlat": "Sarlat Farm", "sombre": "Sombre Forest"}
KINDS = {
    "ammo-box": "탄약 상자",
    "armor-rack": "갑옷 거치대",
    "ash-pile": "재 더미",
    "basket": "바구니",
    "beehive": "벌통",
    "bullion-box": "금괴 상자",
    "chest": "궤짝",
    "valuable-chest": "귀중품 궤짝",
    "chicken-coop": "닭장",
    "chinaware": "도자기",
    "civ-cupboard": "찬장",
    "civ-dresser": "서랍장",
    "civ-crate": "민가 나무 상자",
    "clothes": "옷 더미",
    "corpse-military": "병사 시체",
    "corpse-peasant": "농민 시체",
    "distillery": "증류기",
    "dungeon-chest": "던전 궤짝",
    "boss-chest": "보스 궤짝",
    "flour-sack": "밀가루 포대",
    "generic-crate": "나무 상자",
    "grave": "무덤",
    "fine-cupboard": "고급 찬장",
    "kindling": "불쏘시개 더미",
    "latrine": "변소",
    "ledger": "장부",
    "medical": "약품 상자",
    "military-crate": "군용 상자",
    "nest": "둥지",
    "oak-barrel": "참나무 통",
    "old-bucket": "낡은 양동이",
    "cairn": "오래된 돌무더기",
    "opium-box": "아편 상자",
    "powder-locker": "화약 보관함",
    "slop-bin": "음식물 통",
    "stove": "화덕",
    "tailors-trunk": "재단사 트렁크",
    "tinker-case": "땜장이 상자",
    "tooling-bin": "공구 통",
    "valuables-box": "귀중품 상자",
    "weapon-crate": "무기 상자",
    "workbench": "작업대",
    "copper": "구리 광맥",
    "gold": "금 광맥",
    "lead": "납 광맥",
    "silver": "은 광맥",
    "iron": "철 광맥",
    "cotton-plant": "목화",
    "cotton-basket": "목화 바구니",
    "dead-sheep": "죽은 양",
    "wool-pillow": "양모 베개",
    "silk-worms": "누에",
    "silk-banner": "비단 깃발",
    "saffron": "사프란",
    "clove-plant": "정향나무",
    "cinnamon-tree": "계피나무",
    "peppercorn-plant": "후추 덩굴",
    "harvest-peppercorn": "말린 후추",
    "poppy-plant": "양귀비",
    "dried-poppies": "말린 양귀비",
    "fungi": "버섯",
    "garlic-plant": "마늘",
    "hanging-garlic": "걸어 둔 마늘",
    "thermometer": "온도계",
    "telescope": "망원경",
    "mandolin": "만돌린",
    "blacksmith-bin": "대장간 통",
    "sextant": "육분의",
    "oil-lamp": "기름 등잔",
    "cannon-striker": "대포 격발기",
    "powder-keg": "화약통",
}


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
        here = [
            [round(row[1] / 1000, 4), round(row[2] / 1000, 4), chosen.index(row[0])] for row in rows if row[0] in chosen
        ]
        if here:
            points[zone] = here
    chance = {family: value for value, family in chances}
    english = [kinds[kind]["name"] if kind in kinds else kind.replace("-", " ").capitalize() for kind in chosen]
    return {
        "from": [name(kind, kinds, korean) for kind in chosen],
        "en": english,
        "chance": [chance.get(kind) for kind in chosen],
        "points": points,
    }


def name(kind, kinds, korean):
    english = kinds[kind]["name"] if kind in kinds else kind.replace("-", " ").capitalize()
    found = korean(english)
    return KINDS.get(kind, found) if found == english.strip() else found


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
            for item, *rest in step.get("i", []):
                if item not in finds:
                    finds[item] = sources(parsed, item, korean)
                    label = rest[1] if len(rest) > 1 and isinstance(rest[1], str) else ""
                    if finds[item] and label:
                        finds[item]["item"] = korean(label)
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
