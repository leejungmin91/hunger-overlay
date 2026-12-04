import argparse
import sys

from . import match, store


def read_lines(args):
    from . import ocr

    config = store.load_config()
    reader = ocr.Reader(config["language"])
    if args.image:
        image = ocr.load(args.image)
        if not args.whole:
            image = ocr.crop(image, config["region"])
    else:
        from PyQt6.QtGui import QGuiApplication

        app = QGuiApplication.instance() or QGuiApplication(sys.argv)
        image = ocr.grab(ocr.pick_screen(config["monitor"]), config["region"])
    return reader.lines(image)


def read(args):
    lines = read_lines(args)
    for line in lines:
        print("|", line)
    found = match.find_all(lines, store.load_quests())
    if not found:
        print("no quest matched")
        return 1
    for result in found:
        print(f"quest: {result.quest['name']} ({result.quest_score:.2f})")
        print(f"  objective: {result.objective_index + 1} ({result.objective_score:.2f}) progress: {result.progress}")
    return 0


def learn(args):
    lines = [line for line in read_lines(args) if match.readable(line)]
    if not lines:
        print("nothing read")
        return 1
    quests = store.load_quests() if (store.DATA / "quests.json").exists() else []
    name = lines[0]
    if any(match.similarity(name, quest["name"]) >= 0.9 for quest in quests):
        print("already known:", name)
        return 1
    quests.append({
        "name": name,
        "giver": "",
        "objectives": [
            {"text": match.PROGRESS.sub("", line).strip(), "map": "", "x": None, "y": None, "note": ""}
            for line in lines[1:]
        ],
    })
    store.save_quests(quests)
    print("added:", name, "with", len(lines) - 1, "objectives")
    return 0


def main():
    parser = argparse.ArgumentParser(prog="hunger_overlay")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run")
    commands.add_parser("calibrate")
    for name in ("read", "learn"):
        command = commands.add_parser(name)
        command.add_argument("--image")
        command.add_argument("--whole", action="store_true")
    marker = commands.add_parser("mark")
    marker.add_argument("quest")
    marker.add_argument("objective", type=int)
    marker.add_argument("map")
    args = parser.parse_args()
    if args.command == "run":
        from . import app

        return app.run()
    if args.command == "calibrate":
        from . import pick

        return pick.calibrate()
    if args.command == "mark":
        from . import pick

        return pick.mark(args.quest, args.objective, args.map)
    return read(args) if args.command == "read" else learn(args)


if __name__ == "__main__":
    sys.exit(main())
