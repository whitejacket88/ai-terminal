"""The side panels: git changes and files. Everything runs in a background thread and answers with plain data."""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import time
from pathlib import Path

import system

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
    trash([os.path.join(root, path)])


def commit(root: str, message: str) -> str:
    if not message.strip():
        raise Problem("Write a message first.")
    return git(root, "commit", "-F", "-", stdin=message, wait=180).strip()


def files(path: str) -> list[dict]:
    out = []
    try:
        for e in os.scandir(path):
            try:
                st = e.stat()
                size, when = st.st_size, int(st.st_mtime)
            except OSError:                # a link to nothing
                size, when = 0, 0
            out.append({"name": e.name, "dir": e.is_dir(), "link": e.is_symlink(), "size": size, "when": when})
    except OSError as e:
        raise Problem(e.strerror) from None
    out.sort(key=lambda x: (not x["dir"], x["name"].lower()))
    return out[:3000]


# changing files. Nothing here ever writes over something that exists, and deleting means the trash.
def _name(name: str) -> str:
    name = name.strip()
    if not name or name in (".", "..") or "/" in name or "\0" in name:
        raise Problem("That name can't be used.")
    if len(os.fsencode(name)) > 255:
        raise Problem("That name is too long.")
    return name


def _movable(path: str) -> str:
    path = os.path.normpath(path)
    if not os.path.isabs(path) or not os.path.lexists(path):
        raise Problem(f"{os.path.basename(path)} isn't there any more.")
    if os.path.realpath(path) in ("/", os.path.realpath(Path.home())) or os.path.ismount(path):
        raise Problem("This folder can't be moved, renamed or deleted from here.")
    return path


def make(folder: str, name: str, is_dir: bool) -> str:
    path = os.path.join(folder, _name(name))
    try:
        if is_dir:
            os.mkdir(path)
        else:
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666))
    except FileExistsError:
        raise Problem(f"There is already something called {name.strip()} here.") from None
    except OSError as e:
        raise Problem(e.strerror) from None
    return path


def rename(path: str, name: str) -> str:
    path = _movable(path)
    to = os.path.join(os.path.dirname(path), _name(name))
    if to == path:
        return path
    if os.path.lexists(to) and not (os.path.samefile(path, to) and path.lower() == to.lower()):
        raise Problem(f"There is already something called {name.strip()} here.")
    try:
        os.rename(path, to)
    except OSError as e:
        raise Problem(e.strerror) from None
    return to


def _free(folder: str, name: str) -> str:
    """a name that isn't taken: notes.txt, notes (copy).txt, notes (copy 2).txt"""
    to = os.path.join(folder, name)
    stem, ext = os.path.splitext(name)
    if stem.endswith(".tar"):
        stem, ext = stem[:-4], ".tar" + ext
    n = 1
    while os.path.lexists(to):
        to = os.path.join(folder, f"{stem} (copy{f' {n}' if n > 1 else ''}){ext}")
        n += 1
    return to


def transfer(paths: list[str], folder: str, move: bool) -> dict:
    """Copies or moves into a folder. Stops at the first problem and says what was done: {done: [[from, to]], error}"""
    done, error = [], ""
    for p in paths:
        try:
            p = _movable(p) if move else os.path.normpath(p)
            name, real = os.path.basename(p), os.path.realpath(p)
            if os.path.isdir(p) and not os.path.islink(p) and (os.path.realpath(folder) + "/").startswith(real + "/"):
                raise Problem(f"{name} can't go inside itself.")
            if move:
                if os.path.dirname(p) == os.path.normpath(folder):
                    continue
                to = os.path.join(folder, name)
                if os.path.lexists(to):
                    raise Problem(f"There is already something called {name} there. Nothing was replaced.")
                shutil.move(p, to)
            else:
                to = _free(folder, name)
                if os.path.isdir(p) and not os.path.islink(p):
                    shutil.copytree(p, to, symlinks=True)
                elif os.path.islink(p) or os.path.isfile(p):
                    shutil.copy2(p, to, follow_symlinks=False)
                else:
                    raise Problem(f"{name} isn't a normal file.")
            done.append([p, to])
        except Problem as e:
            error = str(e)
            break
        except (OSError, shutil.Error) as e:
            error = f"{os.path.basename(p)}: {getattr(e, 'strerror', None) or 'some of it could not be copied.'}"
            break
    return {"done": done, "error": error}


def trash(paths: list[str]) -> None:
    for p in paths:
        r = subprocess.run([*system.TRASH, _movable(p)], capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise Problem(r.stderr.strip() or "Couldn't move it to the trash.")


SKIP = {".git", "node_modules", "__pycache__", ".venv", "venv"}


def search(root: str, words: str, hidden: bool) -> dict:
    """Files and folders whose name (or path below root) has every word. Closest first."""
    want, out, end = words.lower().split(), [], time.monotonic() + 6
    more = False
    for at, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and (hidden or d[0] != "."))
        for n, is_dir in [(d, True) for d in dirs] + [(f, False) for f in names if hidden or f[0] != "."]:
            rel = os.path.relpath(os.path.join(at, n), root)
            low = rel.lower()
            if all(w in low for w in want) and any(w in n.lower() for w in want):
                out.append({"path": os.path.join(at, n), "rel": rel, "name": n, "dir": is_dir})
        if len(out) >= 300 or time.monotonic() > end:
            more = True
            break
    first = want[0] if want else ""
    out.sort(key=lambda f: (not f["name"].lower().startswith(first), f["rel"].count("/"), f["rel"].lower()))
    return {"files": out[:300], "more": more}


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
