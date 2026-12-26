"""What Tab offers in the input box: programs, files, and whatever the system's bash-completion knows (git, apt and so on)."""
from __future__ import annotations

import os
import re
import signal
import subprocess
from pathlib import Path

import system

HELPER = Path(__file__).resolve().parent / "shell" / "complete.bash"
_SPECIAL = re.compile(r"([\s'\"\\$`&|;<>()\[\]{}*?!#~])")


def programs() -> list[str]:
    names = set()
    for d in os.environ.get("PATH", "").split(os.pathsep):
        try:
            names.update(os.listdir(d or "."))
        except OSError:
            pass
    return sorted(names)


def _files(word: str, cwd: str, only_dirs: bool) -> list[str]:
    plain = re.sub(r"\\(.)", r"\1", word)
    head, _, start = plain.rpartition("/")
    head = head + "/" if "/" in plain else ""
    base = os.path.join(cwd, os.path.expanduser(head))
    out = []
    try:
        for e in os.scandir(base):
            if e.name.startswith(start) and (start.startswith(".") or not e.name.startswith(".")):
                is_dir = e.is_dir()
                if is_dir or not only_dirs:
                    keep = head if head.startswith("~") else _SPECIAL.sub(r"\\\1", head)
                    out.append(keep + _SPECIAL.sub(r"\\\1", e.name) + ("/" if is_dir else ""))
    except OSError:
        pass
    return sorted(out)


def _from_bash(segment: str, cwd: str) -> list[str]:
    if not (bash := system.bash()):
        return []
    try:
        p = subprocess.Popen([bash, "--norc", str(HELPER), segment], cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True, errors="replace", start_new_session=True)
    except OSError:
        return []
    try:
        out, _ = p.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return []
    return [x.rstrip() for x in out.splitlines() if x.strip()]


def complete(line: str, cwd: str, names: list[str]) -> dict:
    """line = the text up to the cursor. -> {start: where the word begins, items: what can replace it}"""
    m = re.search(r"(?:\\.|[^\s\\])*$", line)
    start, word = m.start(), m.group()
    segment = re.split(r"[|;&(]", line)[-1].lstrip()
    if word.startswith("@"):
        return {"start": start, "items": ["@" + f for f in _files(word[1:], cwd, False)][:300]}
    if segment == word and "/" not in word:
        items = sorted(n for n in set(names) if word and n.startswith(word))
    else:
        first = segment.split()[0] if segment.split() else ""
        items = []
        if segment != word and not word.startswith(("/", "~", ".")):
            for x in _from_bash(segment, cwd):
                if x.startswith(word):
                    here = os.path.join(cwd, os.path.expanduser(x))
                    items.append(x + "/" if os.path.isdir(here) and not x.endswith("/") else x)
        items = sorted(set(items)) or _files(word, cwd, first in ("cd", "pushd", "rmdir"))
    return {"start": start, "items": items[:300]}


def _zsh_lines(data: bytes) -> list[str]:
    """zsh writes some bytes in two parts (0x83, then the byte xor 32), may put the time first, and ends the lines of one command with a backslash"""
    text = re.sub(rb"\x83(.)", lambda m: bytes([m[1][0] ^ 32]), data, flags=re.S).decode("utf-8", "replace")
    return [re.sub(r"^: \d+:\d+;", "", x).replace("\\\n", "\n") for x in re.split(r"(?<!\\)\n", text)]


def history(limit: int = 3000) -> list[str]:
    """Commands from the shell's history file, oldest first, each once."""
    try:
        f = system.history_file()
        lines = _zsh_lines(f.read_bytes()) if "zsh" in f.name or "zhist" in f.name else f.read_text(errors="replace").splitlines()
    except OSError:
        return []
    seen = dict.fromkeys(x for x in reversed(lines) if x.strip() and not re.fullmatch(r"#\d+", x))
    return list(seen)[:limit][::-1]


def branch(cwd: str) -> str:
    for d in (Path(cwd), *Path(cwd).parents):
        g = d / ".git"
        try:
            if g.is_file():
                g = d / g.read_text().split("gitdir:", 1)[1].strip()
            head = (g / "HEAD").read_text().strip()
            return head.split("refs/heads/", 1)[1] if "refs/heads/" in head else head[:7]
        except (OSError, IndexError):
            continue
    return ""
