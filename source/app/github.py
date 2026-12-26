"""GitHub, through GitHub's own program (gh). It keeps the login; this app never sees or stores a password or token."""
from __future__ import annotations

import base64
import json
import os
import re
import shlex
import shutil
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import project
from project import Problem, git

HOST = "github.com"
# gh renews its login by itself, and being cut off in the middle of that can lose the login: so never a short limit
PATIENT = 900
_login: dict = {}
_lock = threading.Lock()


def _gh() -> str:
    if not (g := shutil.which("gh")):
        raise Problem("GitHub's program isn't installed. Install the package “gh” (on Kali, Debian and Ubuntu: sudo apt install gh).")
    return g


def _env() -> dict:
    return dict(os.environ, GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", GH_HOST=HOST, NO_COLOR="1", CLICOLOR_FORCE="0", GIT_TERMINAL_PROMPT="0")


def gh(*args: str, cwd: str | None = None) -> str:
    try:
        p = subprocess.run([_gh(), *args], cwd=cwd, env=_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=PATIENT, start_new_session=True)
    except subprocess.TimeoutExpired:
        raise Problem("GitHub took too long to answer.") from None
    if p.returncode:
        raise Problem(_plain(p.stderr or p.stdout))
    return p.stdout


def _plain(text: str) -> str:
    text = re.sub(r"(https?://)[^/\s@]+@", r"\1", text.strip())[-800:]
    low = text.lower()
    if "error connecting" in low or "could not resolve host" in low or "dial tcp" in low or "no such host" in low:
        return "Can't reach GitHub. Check your internet connection."
    if "gh auth login" in low or "http 401" in low or "could not read username" in low or "authentication failed" in low:
        return "You're not signed in to GitHub, or the login has run out. Sign in again."
    return text or "GitHub's program gave no reason."


# the account and its picture
def _cache() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "claude-terminal" / "github.json"


def signed_in() -> bool:
    """asks gh on this computer only, without the internet. What it prints is the token, so that goes nowhere."""
    try:
        return subprocess.run([_gh(), "auth", "token", "--hostname", HOST], env=_env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=PATIENT).returncode == 0
    except (Problem, subprocess.TimeoutExpired):
        return False


def _picture(url: str) -> str:
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or not (u.hostname or "").endswith(".githubusercontent.com"):
        return ""
    q = urllib.parse.urlencode({**dict(urllib.parse.parse_qsl(u.query)), "s": "96"})
    try:
        with urllib.request.urlopen(urllib.parse.urlunsplit(u._replace(query=q)), timeout=20) as r:
            data = r.read(1_000_001)
    except (OSError, ValueError):
        return ""
    kind = "png" if data[:4] == b"\x89PNG" else "jpeg" if data[:2] == b"\xff\xd8" else "gif" if data[:4] == b"GIF8" else "webp" if data[8:12] == b"WEBP" else ""
    return f"data:image/{kind};base64,{base64.b64encode(data).decode()}" if kind and len(data) <= 1_000_000 else ""


def account(fresh: bool = False) -> dict:
    """{installed, login, name, picture, offline?}. Remembers the last answer for a day, so starting the app is quick and works offline."""
    if not shutil.which("gh"):
        return {"installed": False, "login": ""}
    if not signed_in():
        _cache().unlink(missing_ok=True)
        return {"installed": True, "login": ""}
    try:
        old = json.loads(_cache().read_text())
        old = old if isinstance(old, dict) and old.get("login") else {}
    except (OSError, ValueError):
        old = {}
    if old and not fresh and time.time() - old.get("when", 0) < 86400:
        return {"installed": True, **old}
    try:
        u = json.loads(gh("api", "user"))
    except Problem as e:
        if old and "Can't reach" in str(e):
            return {"installed": True, **old, "offline": True}
        return {"installed": True, "login": "", "problem": str(e)}
    out = {"login": u["login"], "name": u.get("name") or "", "when": time.time()}
    out["picture"] = _picture(u.get("avatar_url") or "") or (old.get("picture", "") if old.get("login") == u["login"] else "")
    _cache().parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(os.open(_cache(), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(out, f)
    return {"installed": True, **out}


def login() -> dict:
    """Starts signing in: {code, url}. The rest happens in your browser; login_wait() tells when it's done."""
    login_stop()
    p = subprocess.Popen([_gh(), "auth", "login", "--hostname", HOST, "--git-protocol", "https", "--web"], env=_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True)
    seen, code = "", ""
    timer = threading.Timer(40, p.kill)          # nothing has been signed in yet at this point
    timer.start()
    for line in p.stdout:
        seen += line
        if m := re.search(r"\b([A-Z0-9]{4}-[A-Z0-9]{4})\b", line):
            code = m[1]
        if code and "github.com/login/device" in seen:
            break
    timer.cancel()
    if not code:
        p.wait()
        raise Problem(_plain(seen))
    with _lock:
        _login.update(p=p)
    return {"code": code, "url": f"https://{HOST}/login/device"}


def login_wait() -> dict:
    p = _login.get("p")
    if not p:
        raise Problem("Signing in was stopped.")
    rest = p.stdout.read()
    p.wait()
    with _lock:
        stopped = _login.get("p") is not p
        if not stopped:
            _login.clear()
    if stopped:
        raise Problem("Signing in was stopped.")
    if p.returncode:
        raise Problem(_plain(rest))
    return account(True)


def login_stop() -> None:
    with _lock:
        p = _login.pop("p", None)
    if p and p.poll() is None:
        p.terminate()


def logout(name: str) -> dict:
    gh("auth", "logout", "--hostname", HOST, "--user", name)
    _cache().unlink(missing_ok=True)
    return account()


# repositories
FULL = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+")


def _full(name: str) -> str:
    name = re.sub(r"^(https://github\.com/|git@github\.com:|github\.com/)", "", name.strip()).rstrip("/").removesuffix(".git")
    if not FULL.fullmatch(name) or name.split("/")[1] in (".", ".."):
        raise Problem("Write it as owner/name, like octocat/hello-world.")
    return name


def repos() -> list[dict]:
    found = json.loads(gh("api", "user/repos?per_page=100&sort=pushed"))
    return [{"name": r["full_name"], "about": r.get("description") or "", "private": bool(r.get("private")), "fork": bool(r.get("fork")), "url": r["html_url"], "when": r.get("pushed_at") or ""} for r in found]


def _auth() -> list[str]:
    """git asks gh for the login, for github.com only and only for this one command: your git settings stay as they are"""
    key = f"credential.https://{HOST}.helper"
    return ["-c", f"{key}=", "-c", f"{key}=!{shlex.quote(_gh())} auth git-credential"] if shutil.which("gh") else []


def _net(root: str, *args: str) -> str:
    try:
        return git(root, *_auth(), *args, wait=PATIENT)
    except Problem as e:
        text = str(e)
        if "non-fast-forward" in text or "fetch first" in text:
            raise Problem("GitHub has commits you don't have yet. Pull first, then push.") from None
        if "Not possible to fast-forward" in text or "divergent branches" in text:
            raise Problem("DIVERGED") from None
        if args[0] == "pull" and git(root, "ls-files", "-u"):
            raise Problem("You and GitHub changed the same lines. The files marked ! below have both versions in them: open each one, keep what is right, stage it, then commit. To go back to before the pull, run: git merge --abort") from None
        if "would be overwritten" in text:
            raise Problem("Commit or undo your changes first: this would write over them.") from None
        raise Problem(_plain(text)) from None


def clone(name: str, folder: str) -> str:
    name, folder = _full(name), os.path.abspath(os.path.expanduser(folder.strip() or "~"))
    if not os.path.isdir(folder):
        raise Problem("That folder doesn't exist.")
    to = os.path.join(folder, name.split("/")[1])
    if os.path.lexists(to):
        raise Problem(f"There is already something called {os.path.basename(to)} in that folder.")
    _net(folder, "clone", "--", f"https://{HOST}/{name}.git", to)
    return to


def _slug(root: str) -> str:
    try:
        url = git(root, "config", "--get", "remote.origin.url").strip()
    except Problem:
        return ""
    m = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$", url)
    return m[1] if m and FULL.fullmatch(m[1]) else ""


def where(root: str) -> dict:
    """what the git panel shows about the other side: {remote, slug, upstream, branches}"""
    remotes = git(root, "remote").split()
    refs = [r.split("\t") for r in git(root, "for-each-ref", "--sort=-committerdate", "--format=%(refname)\t%(HEAD)\t%(upstream:short)\t%(symref)", "refs/heads", "refs/remotes").splitlines()]
    local = [{"name": r[0][11:], "on": r[1] == "*", "up": r[2]} for r in refs if r[0].startswith("refs/heads/")]
    have = {b["name"] for b in local}
    away = [n for r in refs if r[0].startswith("refs/remotes/origin/") and not r[3] and (n := r[0][20:]) not in have]
    return {"remote": bool(remotes), "slug": _slug(root), "upstream": next((b["up"] for b in local if b["on"]), ""), "local": local, "away": away[:200]}


def _branch(root: str) -> str:
    b = git(root, "branch", "--show-current").strip()
    if not b:
        raise Problem("You're not on a branch right now. Switch to one first.")
    return b


def fetch(root: str) -> None:
    _net(root, "fetch", "--prune")


def push(root: str) -> None:
    b = _branch(root)
    up = next((x["up"] for x in where(root)["local"] if x["on"]), "")
    if up:
        _net(root, "push")
        return
    names = git(root, "remote").split()
    if not names:
        raise Problem("This project isn't on GitHub yet. Publish it first.")
    _net(root, "push", "-u", "origin" if "origin" in names else names[0], f"refs/heads/{b}:refs/heads/{b}")


def pull(root: str, merge: bool = False) -> None:
    _branch(root)
    _net(root, "pull", *(["--no-rebase", "--no-edit"] if merge else ["--ff-only"]))


def switch(root: str, name: str, how: str) -> None:
    """how: local, away (one that is only on GitHub) or new"""
    name = name.strip()
    git_ok = subprocess.run(["git", "check-ref-format", "--branch", name], capture_output=True, cwd=root).returncode == 0 and name[:1] != "-" and "@{" not in name
    if not git_ok:
        raise Problem("A branch can't have that name. Letters, numbers, - and / always work.")
    _net(root, "switch", *(["-c", name] if how == "new" else ["--track", f"origin/{name}"] if how == "away" else [name]))


def publish(root: str, name: str, private: bool) -> str:
    """Makes a new repository and sends this branch's commits. Only what you committed goes along."""
    name = name.strip()
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", name) or name in (".", ".."):
        raise Problem("Use letters, numbers, dots and dashes for the name.")
    b = _branch(root)
    try:
        git(root, "rev-parse", "--verify", "-q", "HEAD")
    except Problem:
        raise Problem("Commit something first: only commits are published.") from None
    if "origin" in git(root, "remote").split():
        raise Problem("This project already has a place it is pushed to.")
    out = gh("repo", "create", name, "--private" if private else "--public")
    m = re.search(r"https://github\.com/(\S+/\S+)", out)
    full = _full(m[1]) if m else f"{account()['login']}/{name}"
    git(root, "remote", "add", "origin", f"https://{HOST}/{full}.git")
    try:
        _net(root, "push", "-u", "origin", f"refs/heads/{b}:refs/heads/{b}")
    except Problem as e:
        raise Problem(f"{full} was made on GitHub, but sending the commits didn't work: {e} Use Push to try again.") from None
    return full


# pull requests
def _on_github(root: str) -> str:
    if not (s := _slug(root)):
        raise Problem("This project isn't on GitHub.")
    return s


def pulls(root: str) -> list[dict]:
    l = json.loads(gh("pr", "list", "--repo", _on_github(root), "--limit", "50", "--json", "number,title,author,headRefName,isDraft,url"))
    return [{"n": p["number"], "title": p["title"], "who": (p.get("author") or {}).get("login", ""), "branch": p["headRefName"], "draft": p["isDraft"], "url": p["url"]} for p in l]


def pull_start(root: str) -> dict:
    """what a new pull request would be: {branch, base, title, bases}"""
    slug, b = _on_github(root), _branch(root)
    base = json.loads(gh("repo", "view", slug, "--json", "defaultBranchRef"))["defaultBranchRef"]["name"]
    if b == base:
        raise Problem(f"You're on {b}. Make a branch for your changes first, commit there, then open a pull request.")
    return {"branch": b, "base": base, "title": git(root, "log", "-1", "--format=%s").strip()}


def pull_make(root: str, title: str, body: str, base: str, draft: bool) -> str:
    slug, b = _on_github(root), _branch(root)
    if not title.strip():
        raise Problem("Give it a title first.")
    push(root)
    out = gh("pr", "create", "--repo", slug, "--head", b, "--base", base, "--title", title.strip(), "--body", body, *(["--draft"] if draft else []), cwd=root)
    m = re.search(r"https://github\.com/\S+/pull/\d+", out)
    return m[0] if m else f"https://{HOST}/{slug}/pulls"


def pull_open(root: str, n: int) -> None:
    """switches to the branch of a pull request"""
    if project.changes(root)["files"]:
        raise Problem("Commit or undo your changes first.")
    gh("pr", "checkout", str(int(n)), "--repo", _on_github(root), cwd=root)
