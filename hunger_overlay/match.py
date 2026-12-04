import re
from dataclasses import dataclass
from difflib import SequenceMatcher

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


@dataclass
class Result:
    quest: dict
    quest_score: float
    objective_index: int
    objective_score: float
    progress: tuple | None


def best(lines, candidates):
    top = (0.0, -1, "")
    for line in lines:
        for index, candidate in enumerate(candidates):
            score = similarity(line, candidate)
            if score > top[0]:
                top = (score, index, line)
    return top


def find_all(lines, quests, quest_threshold=0.72, objective_threshold=0.6):
    lines = [line for line in lines if readable(line)]
    if not lines or not quests:
        return []
    names = [quest["name"] for quest in quests]
    blocks = []
    for line in lines:
        score, index, _ = best([line], names)
        if blocks and score < 1.0:
            own = [o["text"] for o in quests[blocks[-1][0]].get("objectives", [])]
            if own and best([line], own)[0] >= max(score, objective_threshold):
                blocks[-1][2].append(line)
                continue
        if score >= quest_threshold:
            blocks.append([index, score, []])
        elif blocks:
            blocks[-1][2].append(line)
    results, seen = [], set()
    for index, score, rest in blocks:
        if index in seen:
            continue
        seen.add(index)
        quest = quests[index]
        texts = [o["text"] for o in quest.get("objectives", [])]
        chosen = None
        for line in rest:
            o_score, o_index, _ = best([line], texts) if texts else (0.0, -1, "")
            if o_score < objective_threshold:
                continue
            done = progress(line)
            candidate = Result(quest, score, o_index, o_score, done)
            if done is None or done[0] < done[1]:
                chosen = candidate
                break
            chosen = chosen or candidate
        results.append(chosen or Result(quest, score, -1, 0.0, None))
    return results


def find(lines, quests, quest_threshold=0.72, objective_threshold=0.6):
    found = find_all(lines, quests, quest_threshold, objective_threshold)
    return found[0] if found else None
