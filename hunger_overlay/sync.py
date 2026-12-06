import datetime
from pathlib import Path

from . import locres, site, steam, store, wiki


def korean_table(config):
    if config.get("language") == "en":
        return {}, None
    paths = [Path(config["patch_pak"])] if config.get("patch_pak") else []
    if not paths:
        paths = [path for game in steam.game_dirs() for path in steam.patch_paks(game)]
    for path in paths:
        if path.name.lower().startswith("hunger-windows"):
            continue
        try:
            found = locres.table(path.read_bytes())
        except OSError:
            continue
        if found:
            return found, path
    return {}, None


def run(config, html=None, fetch=None):
    html = html if html is not None else site.fetch(config.get("site_url", site.URL))
    found, patch = korean_table(config)
    data = site.build(site.parse(html), found)
    data.update(
        source=config.get("site_url", site.URL),
        fetched=datetime.datetime.now().isoformat(timespec="seconds"),
        patch=str(patch) if patch else "",
    )
    store.save_site(data)
    if config.get("wiki", True):
        data["wiki"] = maps(config, found, fetch or wiki.get)
    return data


def maps(config, found, fetch):
    korean = lambda text: locres.translate(text, found) or locres.translate(text.replace(" (quest objective)", ""), found) or text.strip()
    base = config.get("wiki_url", wiki.URL)
    done, failed = {}, {}
    for zone, slug in wiki.ZONES.items():
        try:
            data = wiki.fetch_zone(slug, store.wiki_dir() / zone, korean, base, fetch, config.get("wiki_pause", 0.05))
            store.save_wiki(zone, data)
        except Exception as error:
            failed[zone] = f"{type(error).__name__}: {error}"
            continue
        done[zone] = len(data["markers"])
    return {"zones": done, "failed": failed}


def summary(data):
    lines = [f"퀘스트 {len(data['quests'])}개를 받았어요."]
    if data.get("patch"):
        lines.append(f"한글 {data['translated']}/{data['texts']}줄을 한글 패치에서 찾았어요.")
        lines.append(data["patch"])
    else:
        lines.append("한글 패치 파일을 못 찾아 영어로 저장했어요.")
    spots = sum(len(q["spots"]) + sum(len(o["spots"]) for o in q["objectives"]) for q in data["quests"])
    lines.append(f"지도 위치 {spots}곳, 재료가 나오는 곳이 있는 재료 {len(data.get('sources', {}))}종")
    maps = data.get("wiki")
    if maps:
        if maps["zones"]:
            lines.append(f"위키 지도 {len(maps['zones'])}곳, 지도 표시 {sum(maps['zones'].values()):,}개")
        if maps["failed"]:
            lines.append("위키 지도를 못 받은 곳: " + ", ".join(site.ZONES.get(zone, zone) for zone in maps["failed"]))
    return "\n".join(lines)
