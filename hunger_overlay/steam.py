import re
import sys
from pathlib import Path

APP = "1752080"


def steam_roots():
    roots = []
    if sys.platform == "win32":
        import winreg

        for hive, path, value in (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
        ):
            try:
                with winreg.OpenKey(hive, path) as key:
                    roots.append(Path(winreg.QueryValueEx(key, value)[0]))
            except OSError:
                pass
        roots.append(Path(r"C:\Program Files (x86)\Steam"))
    return roots


def libraries(root):
    found = [root]
    vdf = root / "steamapps" / "libraryfolders.vdf"
    if vdf.exists():
        text = vdf.read_text(encoding="utf-8", errors="replace")
        found += [Path(path.replace("\\\\", "\\")) for path in re.findall(r'"path"\s+"([^"]+)"', text)]
    return found


def game_dirs(roots=None):
    seen = []
    for root in roots if roots is not None else steam_roots():
        for library in libraries(root):
            manifest = library / "steamapps" / f"appmanifest_{APP}.acf"
            name = "HUNGER"
            if manifest.exists():
                found = re.search(r'"installdir"\s+"([^"]+)"', manifest.read_text(encoding="utf-8", errors="replace"))
                name = found.group(1) if found else name
            folder = library / "steamapps" / "common" / name
            if folder.exists() and folder not in seen:
                seen.append(folder)
    return seen


def patch_paks(game):
    folder = Path(game) / "Hunger" / "Content" / "Paks"
    if not folder.exists():
        return []
    return sorted(
        (path for path in folder.rglob("*_P.pak") if not path.name.lower().startswith("hunger-windows")),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
