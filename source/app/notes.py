"""Notes: one plain text file each, on this computer only. index.json remembers which folder a note is pinned to."""
from __future__ import annotations

import json
import os
import re
import threading
import unicodedata
from pathlib import Path

import project

_lock = threading.Lock()


def folder() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "claude-terminal" / "notes"


def _file(i: str) -> Path:
    if not i.endswith(".md") or i[0] == "." or "/" in i or "\0" in i:
        raise ValueError("bad note name")
    return folder() / i


def _index() -> dict:
    try:
        d = json.loads((folder() / "index.json").read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _put(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_name(f".{path.name}.tmp")
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8", newline="") as f:
        f.write(text)
    tmp.replace(path)


def _title(text: str) -> str:
    return next((t for line in text.split("\n") if (t := line.strip().lstrip("#").strip())), "")[:90]


def _new_name(text: str) -> str:
    words = unicodedata.normalize("NFKD", _title(text)).encode("ascii", "ignore").decode().lower()
    stem = re.sub(r"[^a-z0-9]+", "-", words)[:50].strip("-") or "note"
    name, n = stem + ".md", 1
    while (folder() / name).exists():
        n += 1
        name = f"{stem}-{n}.md"
    return name


def listing() -> list[dict]:
    pins, out = _index(), []
    for f in folder().glob("*.md"):
        if f.name[0] == ".":
            continue
        try:
            text, when = f.read_text(encoding="utf-8", errors="replace"), f.stat().st_mtime
        except OSError:
            continue
        rest = [s for line in text.split("\n") if (s := line.strip())][1:2]
        out.append({"id": f.name, "title": _title(text) or "Empty note", "second": (rest or [""])[0][:90], "words": text[:20000], "when": when, "folder": pins.get(f.name, "")})
    return sorted(out, key=lambda n: -n["when"])


def load(i: str) -> dict:
    f = _file(i)
    try:
        return {"id": i, "text": f.read_text(encoding="utf-8", errors="strict"), "stamp": str(f.stat().st_mtime_ns), "folder": _index().get(i, "")}
    except FileNotFoundError:
        raise ValueError("This note isn't there any more.") from None
    except UnicodeDecodeError:
        raise ValueError("This note isn't plain text any more, so it can't be opened here.") from None


def save(i: str, text: str, stamp: str, pin_to: str = "") -> dict:
    """i is empty for a new note. Never writes over a version you haven't seen: then what you typed becomes a note of its own."""
    with _lock:
        apart = False
        if i:
            try:
                apart = str(_file(i).stat().st_mtime_ns) != stamp
            except FileNotFoundError:
                apart = True
        if not i or apart:
            pin_to = _index().get(i, pin_to)
            i = _new_name(text)
        _put(_file(i), text)
        if pin_to and i not in _index():
            _put(folder() / "index.json", json.dumps({**_index(), i: pin_to}, indent=2))
        return {"id": i, "stamp": str(_file(i).stat().st_mtime_ns), "apart": apart}


def pin(i: str, to: str) -> None:
    _file(i)
    with _lock:
        d = _index()
        d.pop(i, None)
        _put(folder() / "index.json", json.dumps({**d, i: to} if to else d, indent=2))


def trash(i: str) -> None:
    project.trash([str(_file(i))])
    pin(i, "")
