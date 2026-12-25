"""The side panels: git changes and files. Everything runs in a background thread and answers with plain data."""
from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

LIMIT = 2_000_000


class Problem(Exception):
    pass


def git(root: str, *args: str, ok=(0,), stdin: str | None = None, wait=30) -> str:
    env = dict(os.environ, GIT_LITERAL_PATHSPECS="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", LC_ALL="C.UTF-8")
    try:    # a repo's own settings must not start programs just because you look at it
        p = subprocess.run(["git", "-c", "core.fsmonitor=false", "-c", "core.quotePath=false", *args], cwd=root, env=env, input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", errors="surrogateescape", timeout=wait)
    except FileNotFoundError:
        raise Problem("Git isn't installed, or the folder is gone.") from None
    except subprocess.TimeoutExpired:
        raise Problem("Git took too long.") from None
    if p.returncode not in ok:
        raise Problem((p.stderr or p.stdout).strip()[-800:] or f"git ended with code {p.returncode}")
    return p.stdout


def _numbers(text: str) -> dict:
    out, parts, i = {}, text.split("\0"), 0
    while i < len(parts) and parts[i]:
        a, d, path = parts[i].split("\t", 2)
        if not path:                       # renamed: old and new name follow
            path = parts[i + 2]
            i += 2
        out[path] = [int(a) if a.isdigit() else 0, int(d) if d.isdigit() else 0]
        i += 1
    return out


def changes(cwd: str) -> dict:
    try:
        root = git(cwd, "rev-parse", "--show-toplevel").rstrip("\n")
    except Problem as e:
        if "not a git repository" in str(e):
            return {"root": "", "files": []}
        raise
    parts = git(root, "status", "--porcelain=v2", "-z", "--branch", "--untracked-files=all").split("\0")
    out, files, i = {"root": root, "branch": "", "ahead": 0, "behind": 0, "first": False}, [], 0
    while i < len(parts):
        s = parts[i]
        if s.startswith("# branch.head"):
            out["branch"] = s.split(" ", 2)[2]
        elif s.startswith("# branch.oid"):
            out["first"] = s.endswith("(initial)")
        elif s.startswith("# branch.ab"):
            out["ahead"], out["behind"] = abs(int(s.split()[2])), abs(int(s.split()[3]))
        elif s[:2] in ("1 ", "2 ", "u "):
            f = s.split(" ", {"1": 8, "2": 9, "u": 10}[s[0]])
            files.append({"path": f[-1], "x": f[1][0], "y": f[1][1], "conflict": s[0] == "u"})
            if s[0] == "2":
                i += 1
                files[-1]["old"] = parts[i]
        elif s.startswith("? "):
            files.append({"path": s[2:], "x": ".", "y": "?"})
        i += 1
    work, index = _numbers(git(root, "diff", "--no-ext-diff", "--no-textconv", "--numstat", "-z")), _numbers(git(root, "diff", "--no-ext-diff", "--no-textconv", "--cached", "--numstat", "-z"))
    for f in files:
        f["work"], f["index"] = work.get(f["path"], [0, 0]), index.get(f["path"], [0, 0])
    return {**out, "files": files[:2000], "more": max(0, len(files) - 2000)}


def diff(root: str, path: str, staged: bool, new: bool) -> str:
    a = ["diff", "--no-ext-diff", "--no-textconv", "--no-color"]
    text = git(root, *a, "--no-index", "--", "/dev/null", path, ok=(0, 1)) if new else git(root, *a, *(["--cached"] if staged else []), "--", path)
    return text if len(text) < 400_000 else text[:400_000] + "\n[... the rest is left out ...]"


def stage(root: str, paths: list[str]) -> None:
    git(root, "add", "-A", "--", *paths)


def unstage(root: str, paths: list[str], first: bool) -> None:
    git(root, *(["rm", "--cached", "-r", "-q"] if first else ["restore", "--staged"]), "--", *paths)


def discard(root: str, path: str, new: bool) -> None:
    if not new:
        git(root, "restore", "--", path)
        return
    p = subprocess.run(["gio", "trash", "--", os.path.join(root, path)], capture_output=True, text=True, timeout=20)
    if p.returncode:
        raise Problem(p.stderr.strip() or "Couldn't move it to the trash.")


def commit(root: str, message: str) -> str:
    if not message.strip():
        raise Problem("Write a message first.")
    return git(root, "commit", "-F", "-", stdin=message, wait=180).strip()


def files(path: str) -> list[dict]:
    out = []
    try:
        for e in os.scandir(path):
            out.append({"name": e.name, "dir": e.is_dir()})
    except OSError as e:
        raise Problem(e.strerror) from None
    out.sort(key=lambda x: (not x["dir"], x["name"].lower()))
    return out[:3000]


def read(path: str) -> dict:
    try:
        st = os.stat(path)
        if not stat.S_ISREG(st.st_mode):
            raise Problem("This isn't a normal file.")
        if st.st_size > LIMIT:
            raise Problem("Too big to open here (over 2 MB).")
        data = Path(path).read_bytes()
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Problem("This isn't a text file.") from None
    except OSError as e:
        raise Problem(e.strerror) from None
    if "\0" in text:
        raise Problem("This isn't a text file.")
    crlf = "\r\n" in text
    if "\r" in (text.replace("\r\n", "") if crlf else text) or crlf and "\n" in text.replace("\r\n", ""):
        return {"text": text, "stamp": str(st.st_mtime_ns), "crlf": False, "fixed": True}     # mixed line ends: saving would change them
    return {"text": text.replace("\r\n", "\n"), "stamp": str(st.st_mtime_ns), "crlf": crlf, "fixed": not os.access(path, os.W_OK)}


def write(path: str, text: str, stamp: str, crlf: bool, force: bool) -> dict:
    try:
        if not force and str(os.stat(path).st_mtime_ns) != stamp:
            return {"changed": True}
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text.replace("\n", "\r\n") if crlf else text)
        return {"stamp": str(os.stat(path).st_mtime_ns)}
    except OSError as e:
        raise Problem(e.strerror) from None
