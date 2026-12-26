"""The installed copy of this app, and updating it from GitHub releases.

~/.local/share/claude-terminal/app/
    versions/0.10.0/     one complete copy each
    python/<id>/         the Python packages, shared by versions that need the same ones
    current -> versions/0.10.0      what the apps menu starts
    previous -> versions/0.9.9      to go back to
On a Mac, Claude Terminal.app (made by mac/build.py) starts `current` with the Python inside it. It is signed, and nothing here ever writes to it.
A new version is put next to the old one and has to start by itself before `current` points to it. Any problem before that changes nothing."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zlib
from pathlib import Path

import github
from project import Problem
import system

REPO = "whitejacket88/ai-terminal"
HERE = Path(__file__).resolve().parent.parent
_held = []
APP = Path(os.environ["CT_APP"]) if os.environ.get("CT_APP") else None        # the signed Mac app that started this
os.environ.pop("CT_APP", None)                                                  # not for the programs in your tabs


def _read_version(folder: Path) -> str:
    try:
        v = (folder / "VERSION").read_text().strip()
    except OSError:
        return ""
    return v if parts(v) else ""


def parts(v: str) -> tuple[int, ...]:
    m = re.fullmatch(r"v?(\d{1,6})\.(\d{1,6})\.(\d{1,6})", v or "")
    return tuple(int(x) for x in m.groups()) if m else ()


VERSION = _read_version(HERE) or "0.0.0"


def base() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "claude-terminal" / "app"


def _at(link: str) -> Path | None:
    p = (base() / link).resolve()
    return p if p.parent == (base() / "versions").resolve() and p.is_dir() else None


def _point(link: str, to: Path) -> None:       # in one step: there is never a moment without it
    tmp = base() / f".{link}.new"
    tmp.unlink(missing_ok=True)
    tmp.symlink_to(Path("versions") / to.name)
    tmp.replace(base() / link)


def _memory(**more) -> dict:
    f = base() / "updates.json"
    try:
        d = json.loads(f.read_text())
        d = d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        d = {}
    if more:
        d.update(more)
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d))
        tmp.replace(f)
    return d


def running() -> None:
    """Marks this version as in use, so another window's update doesn't clean it away."""
    if HERE.parent == (base() / "versions").resolve():
        try:
            f = open(HERE / ".in-use", "a")
            fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
            _held.append(f)
        except OSError:
            pass


def status() -> dict:
    """{version, installed: is this the installed copy, current, previous, latest, url, new, checked}"""
    now, old, m = _at("current"), _at("previous"), _memory()
    have = _read_version(now) if now else ""
    latest = m.get("latest", "")
    return {"version": VERSION, "installed": HERE.parent == (base() / "versions").resolve(), "current": have, "previous": _read_version(old) if old and old != now else "", "latest": latest, "url": m.get("url", ""),
            "new": bool(have and parts(latest) > parts(have) and latest != m.get("skip")), "checked": m.get("checked", 0)}


def check(fresh: bool = False) -> dict:
    """Asks GitHub for the newest release: at most once a day, unless you ask."""
    if not fresh and (not _at("current") or time.time() - _memory().get("checked", 0) < 86400):
        return status()
    try:
        r = json.loads(github.gh("api", f"repos/{REPO}/releases/latest"))      # leaves out drafts and pre-releases
        v = r["tag_name"].removeprefix("v")
        if not parts(v):
            raise Problem(f"The newest release is called {r['tag_name']}. It has to be a version like v1.2.3.")
        more = {"latest": v, "tag": r["tag_name"], "url": r["html_url"]}
    except Problem as e:
        if "404" not in str(e):
            raise
        more = {"latest": "", "tag": "", "url": ""}
    _memory(checked=time.time(), **more, **({"skip": ""} if fresh else {}))
    return status()


# putting a version in place
def _python(folder: Path) -> Path:
    """the packages this version needs; made once, then shared"""
    lock = (folder / "requirements-lock.txt").read_bytes()
    maker = [str(APP / "Contents/Resources/python/bin/python3"), "-B"] if APP else ["/usr/bin/env", "python3"]
    to = base() / "python" / hashlib.sha256(lock + sys.version.encode()).hexdigest()[:16]
    if (to / ".done").exists():
        return to
    shutil.rmtree(to, ignore_errors=True)
    for cmd in ([*maker, "-m", "venv", str(to)], [str(to / "bin/python"), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(folder / "requirements-lock.txt")]):
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", start_new_session=True)
        if p.returncode:
            shutil.rmtree(to, ignore_errors=True)
            raise Problem("Couldn't install the Python packages it needs: " + (p.stderr or p.stdout).strip()[-400:])
    (to / ".done").write_text("")
    return to


def _starts(folder: Path) -> None:
    """opens the new version once, invisibly and with empty settings of its own"""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:      # its browser part can still be writing for a moment
        env = {k: v for k, v in os.environ.items() if not k.startswith(("XDG_CONFIG", "XDG_DATA_HOME", "QT_", "PYTHON"))}
        env.update(HOME=d, GH_CONFIG_DIR=d + "/gh", QT_QPA_PLATFORM="offscreen", QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu", PYTHONDONTWRITEBYTECODE="1")
        if system.MAC:
            env.update(SHELL="/bin/zsh")            # always there, and it has the input box this waits for
            env.pop("ZDOTDIR", None)
        try:
            p = subprocess.run([str(folder / ".venv/bin/python"), str(folder / "app/main.py"), "--check"], cwd=d, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=90, start_new_session=True)
        except subprocess.TimeoutExpired:
            raise Problem("The new version didn't start in time, so nothing was changed.") from None
    if p.returncode or "started fine" not in p.stdout:
        raise Problem("The new version doesn't start on this computer, so nothing was changed. " + "\n".join(x for x in p.stderr.splitlines() if "Vulkan" not in x and "GLX" not in x)[-400:])


def _clean() -> None:
    keep = {p for p in (_at("current"), _at("previous"), HERE) if p}
    for v in (base() / "versions").iterdir():
        if v in keep or v.resolve() in keep:
            continue
        try:
            with open(v / ".in-use", "a") as f:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:                # another window is still running it
            continue
        except OSError:
            pass
        shutil.rmtree(v, ignore_errors=True)
    used = {(v / ".venv").resolve() for v in (base() / "versions").iterdir()}
    for p in (base() / "python").iterdir():
        if p.resolve() not in used:
            shutil.rmtree(p, ignore_errors=True)


def _place(source: Path, version: str) -> None:
    for need in ("app/main.py", "run.sh", "requirements-lock.txt"):
        if not (source / need).is_file():
            raise Problem(f"This version is not complete: {need} is missing. Nothing was changed.")
    if _read_version(source) != version:
        raise Problem(f"The release says {version}, but the VERSION file in it says {_read_version(source) or 'nothing'}. Nothing was changed.")
    try:
        needs = int((source / "mac/NEEDS").read_text())
    except (OSError, ValueError):
        needs = 0
    if APP and needs > plistlib.loads((APP / "Contents/Info.plist").read_bytes()).get("CTStarter", 0):
        raise Problem(f"Version {version} needs a newer Claude Terminal app. Get that first. Nothing was changed.")
    b = base()
    (b / "versions").mkdir(parents=True, exist_ok=True)
    (b / "python").mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".new-", dir=b))
    try:
        new = tmp / version
        shutil.copytree(source, new, symlinks=True, ignore=shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache", ".git", ".in-use"))
        (new / ".venv").symlink_to(_python(new))
        _starts(new)
        old, to = _at("current"), b / "versions" / version
        if to.exists():                        # the same version again: put the old files aside first
            to.rename(tmp / "old")
        new.rename(to)
        if old and old.name != version:
            _point("previous", old)
        _point("current", to)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    _memory(skip="")
    _clean()


class _Only:
    """one update at a time, also with two windows open"""
    def __enter__(self):
        base().mkdir(parents=True, exist_ok=True)
        self.f = open(base() / ".lock", "a")
        try:
            fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.f.close()
            raise Problem("Another window is already updating.") from None

    def __exit__(self, *a):
        self.f.close()


def update() -> dict:
    """Gets the newest release and switches to it. The running window stays on the old one until you restart."""
    with _Only():
        s = check(True)
        if not s["current"]:
            raise Problem("Install the app first.")
        if parts(s["latest"]) <= parts(s["current"]):
            return s
        with tempfile.TemporaryDirectory(dir=base()) as d:
            github.gh("release", "download", _memory()["tag"], "--repo", REPO, "--archive=tar.gz", "--dir", d + "/dl")
            try:
                with tarfile.open(next(Path(d, "dl").glob("*.tar.gz"))) as t:
                    t.extractall(d + "/out", filter="data")
                source = next(Path(d, "out").iterdir()) / "source"
            except (tarfile.TarError, StopIteration, OSError, EOFError, ValueError, zlib.error):      # cut off, or not an archive
                raise Problem("The download is damaged. Nothing was changed. Try again.") from None
            _place(source, s["latest"])
    return status()


def back() -> dict:
    """Goes back to the version before. The one you leave is not offered again until there is a newer one."""
    with _Only():
        now, old = _at("current"), _at("previous")
        if not now or not old or now == old:
            raise Problem("There is no earlier version to go back to.")
        _point("current", old)
        _point("previous", now)
        _memory(skip=_read_version(now))
    return status()


def _menu_entry(app: Path | None = None) -> None:
    app = app or base() / "current"
    if system.MAC:
        if (Path.home() / "Applications/Claude Terminal.app/Contents/Resources/boot.py").exists():      # the signed one: it finds `current` by itself
            return
        system.app_bundle(Path.home() / "Applications", "Claude Terminal", app / "run.sh", app / "app/icon.svg", _read_version(app) or VERSION)
        return
    d = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications"
    d.mkdir(parents=True, exist_ok=True)
    (d / "claude-terminal.desktop").write_text(f'[Desktop Entry]\nType=Application\nName=Claude Terminal\nComment=Terminal with AI help\nExec="{app}/run.sh"\nIcon={app}/app/icon.svg\nStartupWMClass=Claude Terminal\nCategories=System;TerminalEmulator;\n')


def install() -> dict:
    """Makes this copy the installed one and points the apps menu to it."""
    with _Only():
        if HERE.parent != (base() / "versions").resolve():
            _place(HERE, VERSION)
        _menu_entry()
    return status()


def setup() -> None:
    """The signed app starts for the first time, came with something newer, or misses modules."""
    with _Only():
        now = _at("current")
        if not now or parts(VERSION) > parts(_read_version(now)):
            return _place(HERE, VERSION)
        env = _python(now)
        link = now / ".venv"
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to(env)


def restart_command() -> list[str]:
    return ["/usr/bin/open", "-n", str(APP)] if APP else [str(base() / "current" / "run.sh")]


if __name__ == "__main__":
    if sys.argv[1:] == ["--setup"]:            # mac/boot.py
        try:
            sys.exit(setup())
        except (Problem, OSError) as e:
            sys.exit(str(e))
    if sys.argv[1:] == ["--menu"]:             # run.sh --add-to-menu on macOS
        _menu_entry(HERE)
        print("Added to Applications in your home folder.")
        sys.exit()
    try:
        print("Installing. The first time this takes a few minutes...", flush=True)
        r = install()
        print(f"Installed {r['current']}. Start Claude Terminal from {'Applications in your home folder' if system.MAC else 'your apps menu'}.")
    except (Problem, OSError) as e:
        sys.exit(f"Not installed: {e}")
