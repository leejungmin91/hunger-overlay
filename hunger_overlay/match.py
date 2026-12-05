import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import NamedTuple

PROGRESS = re.compile(r"(\d+)\s*/\s*(\d+)")


def normalize(text):
    text = PROGRESS.sub(" ", text.lower())
    text = re.sub(r"[^a-z0-9\uac00-\ud7a3 ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def readable(text):
    text = normalize(text)
    return len(text) >= (2 if re.search(r"[\uac00-\ud7a3]", text) else 4)


def similarity(a, b):
    a, b = normalize(a), normalize(b)
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def progress(text):
    found = PROGRESS.search(text)
    if not found:
        return None
    return int(found.group(1)), int(found.group(2))


class Row(NamedTuple):
    text: str
    middle: float


@dataclass
class Step:
    index: int
    score: float
    progress: tuple | None

    @property
    def finished(self):
        return self.progress is not None and self.progress[0] >= self.progress[1]


@dataclass
class Result:
    quest: dict
    score: float
    steps: list


@dataclass
class Group:
    result: Result
    lines: list
    hidden: int


def split(rows, wide=1.35):
    rows = sorted((row for row in rows if readable(row.text)), key=lambda row: row.middle)
    if not rows:
        return []
    gaps = [below.middle - above.middle for above, below in zip(rows, rows[1:])]
    usual = sorted(gaps)[(len(gaps) - 1) // 4] if gaps else 0.0
    blocks = [[rows[0].text]]
    for gap, row in zip(gaps, rows[1:]):
        if gap > usual * wide:
            blocks.append([row.text])
        else:
            blocks[-1].append(row.text)
    return blocks


def best(line, candidates):
    scores = [similarity(line, candidate) for candidate in candidates]
    if not scores:
        return 0.0, -1
    top = max(scores)
    return top, scores.index(top)


def read_steps(lines, quest, threshold):
    texts = [objective["text"] for objective in quest.get("objectives", [])]
    steps = {}
    for line in lines:
        score, index = best(line, texts)
        if score >= threshold and (index not in steps or score > steps[index].score):
            steps[index] = Step(index, score, progress(line))
    found = [steps[index] for index in sorted(steps)]
    return [step for step in found if not step.finished] or found


def rejoin(blocks, quests, quest_threshold=0.72, step_threshold=0.8):
    names = [quest["name"] for quest in quests]
    joined, above = [], None
    for block in blocks:
        score, index = best(block[0], names)
        if above is not None:
            texts = [objective["text"] for objective in above.get("objectives", [])]
            step_score = best(block[0], texts)[0]
            if step_score >= step_threshold and step_score > score:
                joined[-1] = joined[-1] + block
                continue
        joined.append(block)
        above = quests[index] if score >= quest_threshold else None
    return joined


def find_all(blocks, quests, quest_threshold=0.72, objective_threshold=0.6):
    names = [quest["name"] for quest in quests]
    results = {}
    for name, *lines in rejoin(blocks, quests):
        score, index = best(name, names)
        if score >= quest_threshold and (index not in results or score > results[index].score):
            results[index] = Result(quests[index], score, read_steps(lines, quests[index], objective_threshold))
    return list(results.values())


def known(name, lines, quests):
    for quest in quests:
        score = similarity(name, quest["name"])
        if score >= 0.9 or (score >= 0.72 and read_steps(lines, quest, 0.8)):
            return True
    return False


def new_quests(blocks, quests):
    added = []
    for name, *lines in rejoin(blocks, quests):
        if lines and not known(name, lines, quests + added):
            added.append({
                "name": name,
                "giver": "",
                "objectives": [
                    {"text": PROGRESS.sub("", line).strip(), "map": "", "x": None, "y": None, "note": ""}
                    for line in lines
                ],
            })
    return added


def closest(name, quests, threshold=0.6):
    score, index = best(name, [quest["name"] for quest in quests])
    return index if score >= threshold else -1


def describe(blocks, found):
    lines = []
    for block in blocks:
        lines.append("| " + block[0])
        lines += ["|   " + line for line in block[1:]]
    if not found:
        return lines + ["no quest matched"]
    for result in found:
        lines.append(f"quest: {result.quest['name']} ({result.score:.2f})")
        lines += [f"  objective: {s.index + 1} ({s.score:.2f}) progress: {s.progress}" for s in result.steps]
    return lines


def spots(result):
    found = [dict(spot, label=spot.get("label", "")) for spot in result.quest.get("spots", [])]
    for step in result.steps:
        objective = result.quest["objectives"][step.index]
        if objective.get("map") and objective.get("x") is not None:
            found.append({"map": objective["map"], "x": objective["x"], "y": objective["y"], "label": ""})
        found += objective.get("spots", [])
    return found


def finds(result, sources, zone):
    points, seen = [], set()
    for step in result.steps:
        for item in result.quest["objectives"][step.index].get("items", []):
            if item not in seen:
                seen.add(item)
                source = sources.get(item) or {}
                names = source.get("from") or []
                for point in source.get("points", {}).get(zone, []):
                    known = len(point) > 2 and type(point[2]) is int and 0 <= point[2] < len(names)
                    points.append((names[point[2]] if known else ", ".join(names), point[0], point[1]))
    return points


def choose_map(results, prefer="", sources=None):
    counts = {}
    for result in results:
        for spot in spots(result):
            counts[spot["map"]] = counts.get(spot["map"], 0) + 1
        zones = set()
        for step in result.steps:
            for item in result.quest["objectives"][step.index].get("items", []):
                zones |= set((sources or {}).get(item, {}).get("points", {}))
        home = set(result.quest.get("maps") or [])
        if prefer in zones:
            return prefer
        for zone in zones & home if zones & home else zones:
            counts[zone] = counts.get(zone, 0) + 1
    if prefer and prefer in counts:
        return prefer
    return max(counts, key=counts.get) if counts else ""


def fit(results, capacity):
    groups = []
    for result in results:
        lines = []
        for step in result.steps:
            lines.append(("step", step))
            note = result.quest["objectives"][step.index].get("note")
            if note:
                lines.append(("note", note))
        groups.append(Group(result, lines, 0))
    while sum(1 + len(group.lines) for group in groups) > capacity:
        longest = max(reversed(groups), key=lambda group: len(group.lines), default=None)
        if longest is None or not longest.lines:
            break
        kind, _ = longest.lines.pop()
        longest.hidden += kind == "step"
    return groups
