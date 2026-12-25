"""Saved conversations: one private file each, on this computer only."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

KEEP = 300


def folder() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "claude-terminal" / "conversations"


def _file(i: str) -> Path:
    if not re.fullmatch(r"[0-9a-z-]{8,40}", i):
        raise ValueError("bad conversation id")
    return folder() / f"{i}.json"


def save(chat: dict) -> None:
    f = _file(chat["id"])
    f.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = f.with_suffix(".tmp")
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as h:
        json.dump(chat, h)
    tmp.replace(f)
    for old in sorted(folder().glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[KEEP:]:
        old.unlink(missing_ok=True)


def listing() -> list[dict]:
    out = []
    try:
        files = sorted(folder().glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)
    except OSError:
        return []
    for f in files:
        try:
            c = json.loads(f.read_text())
            words = " ".join(t.get("question", "") for t in c.get("turns", []))[:3000]
            out.append({"id": c["id"], "title": c.get("title", ""), "cwd": c.get("cwd", ""), "when": int(f.stat().st_mtime), "model": c.get("model", ""), "words": words})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


def load(i: str) -> dict:
    return json.loads(_file(i).read_text())


def delete(i: str) -> None:
    _file(i).unlink(missing_ok=True)


def clear() -> None:
    for f in folder().glob("*.json"):
        f.unlink(missing_ok=True)
