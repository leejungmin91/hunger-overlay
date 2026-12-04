import argparse
import sys

from . import match, store


def read_rows(args):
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
    return reader.rows(image)


def read(args):
    blocks = match.split(read_rows(args))
    for block in blocks:
        print("|", "\n|   ".join(block))
    found = match.find_all(blocks, store.load_quests())
    if not found:
        print("no quest matched")
        return 1
    for result in found:
        print(f"quest: {result.quest['name']} ({result.score:.2f})")
        for step in result.steps:
            print(f"  objective: {step.index + 1} ({step.score:.2f}) progress: {step.progress}")
    return 0


def learn(args):
    blocks = match.split(read_rows(args))
    if not blocks:
        print("nothing read")
        return 1
    quests = store.load_quests() if (store.DATA / "quests.json").exists() else []
    added = match.new_quests(blocks, quests)
    if not added:
        print("no new quest with steps")
        return 1
    store.save_quests(quests + added)
    for quest in added:
        print("added:", quest["name"], "with", len(quest["objectives"]), "objectives")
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
