import json
import os
import subprocess
import sys
from pathlib import Path

exe, image = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
home = exe.parent
failed = []


def run(*command):
    code = subprocess.run([str(exe), *command], timeout=300).returncode
    print(command[0], "exit", code)
    return code


if run("learn", "--image", str(image), "--whole") != 0:
    failed.append("learn exit")
names = [quest["name"] for quest in json.loads((home / "data" / "quests.json").read_text(encoding="utf-8"))]
print("learned", names)
if len(names) != 5:
    failed.append("learn count")
for language in ("korean", "en"):
    (home / "config.json").write_text(json.dumps({"language": language}), encoding="utf-8")
    out = home / f"read-{language}.txt"
    if run("read", "--image", str(image), "--whole", "--out", str(out)) != 0:
        failed.append(f"read {language} exit")
    text = out.read_text(encoding="utf-8") if out.exists() else ""
    print(text)
    if text.count("quest: ") != 5:
        failed.append(f"read {language} quests")
if os.environ.get("SITE_CHECK") == "1":
    (home / "config.json").write_text(json.dumps({"language": "korean"}), encoding="utf-8")
    if run("sync") != 0:
        failed.append("sync exit")
    site = home / "data" / "site.json"
    count = len(json.loads(site.read_text(encoding="utf-8"))["quests"]) if site.exists() else 0
    print("site quests", count)
    if count < 50:
        failed.append("sync quests")
shot = home / "map.png"
need = ["--need-tiles"] if os.environ.get("SITE_CHECK") == "1" else []
if run("mapshot", "--out", str(shot), *need) != 0:
    failed.append("mapshot exit")
if not shot.exists() or shot.stat().st_size < 20000:
    failed.append("mapshot picture")
print("failed", failed)
sys.exit(1 if failed else 0)
