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
    found = match.find_all(blocks, store.load_quests())
    text = "\n".join(match.describe(blocks, found))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
    print(text)
    return 0 if found else 1


def learn(args):
    blocks = match.split(read_rows(args))
    if not blocks:
        print("nothing read")
        return 1
    quests = store.own_quests()
    added = match.new_quests(blocks, store.load_quests())
    if not added:
        print("no new quest with steps")
        return 1
    store.save_quests(quests + added)
    for quest in added:
        print("added:", quest["name"], "with", len(quest["objectives"]), "objectives")
    return 0


def main():
    parser = argparse.ArgumentParser(prog="hunger_overlay")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("run")
    commands.add_parser("calibrate")
    for name in ("read", "learn"):
        command = commands.add_parser(name)
        command.add_argument("--image")
        command.add_argument("--whole", action="store_true")
        command.add_argument("--out")
    commands.add_parser("sync")
    marker = commands.add_parser("mark")
    marker.add_argument("quest")
    marker.add_argument("objective", type=int)
    marker.add_argument("map")
    args = parser.parse_args()
    if args.command in (None, "run"):
        from . import app

        return app.run()
    if args.command == "sync":
        from . import sync

        print(sync.summary(sync.run(store.load_config())))
        return 0
    if args.command == "calibrate":
        from . import pick

        return pick.calibrate()
    if args.command == "mark":
        from . import pick

        return pick.mark(args.quest, args.objective, args.map)
    return read(args) if args.command == "read" else learn(args)


if __name__ == "__main__":
    sys.exit(main())
