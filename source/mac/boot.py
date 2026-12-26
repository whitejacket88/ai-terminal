"""Sealed in the app. Finds what to start in ~/.local/share/claude-terminal/app, which is where updates go.
find: prints the folder with the modules and the program to run. Code 3: it has to be set up first.
setup: puts the version that came with the app in place, and gets the modules it needs."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PYTHON = HERE / "python/bin/python3"
BASE = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "claude-terminal" / "app"
SITE = f"lib/python{sys.version_info[0]}.{sys.version_info[1]}/site-packages"


def version(folder: Path) -> tuple:
    try:
        m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", (folder / "VERSION").read_text().strip())
    except OSError:
        return ()
    return tuple(map(int, m.groups())) if m else ()


def ready(folder: Path) -> Path | None:
    """its modules, if this version can start"""
    env = (folder / ".venv").resolve()
    if not (folder / "app/main.py").is_file() or not (env / ".done").exists() or not (env / SITE).is_dir():
        return None
    p = env / "bin/python"
    if not p.exists() or p.resolve() != PYTHON.resolve():       # the app was moved, or replaced by a newer one
        for old in (env / "bin").glob("python*"):               # venv leaves links that are there, also when they lead nowhere
            old.unlink()
        r = subprocess.run([str(PYTHON), "-B", "-m", "venv", "--upgrade", "--without-pip", str(env)], capture_output=True)
        if r.returncode or not p.exists():
            return None
    return env


def find() -> int:
    try:
        skip = json.loads((BASE / "updates.json").read_text()).get("skip")
    except (OSError, ValueError, AttributeError):
        skip = None
    now, own = (BASE / "current").resolve(), HERE / "first"
    if version(own) > version(now) and skip != ".".join(map(str, version(own))):
        return 3
    for folder in (now, (BASE / "previous").resolve()):
        if version(folder) and (env := ready(folder)):
            print(env, folder / "app/main.py", sep="\n")
            return 0
    return 3


if __name__ == "__main__":
    if sys.argv[1:] == ["find"]:
        sys.exit(find())
    os.execv(PYTHON, [str(PYTHON), "-B", str(HERE / "first/app/updates.py"), "--setup"])
