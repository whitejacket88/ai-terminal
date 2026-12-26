"""GitHub, with a stand-in for gh and for github.com: nothing here uses the internet or a real account."""
import json, os, subprocess, time
import pytest
import github, project
from test_more import sh, repo

GH = r'''#!/usr/bin/python3
import json, os, subprocess, sys, time
a, d = sys.argv[1:], os.environ["GH_CONFIG_DIR"]; os.makedirs(d, exist_ok=True); on = d + "/on"; print(json.dumps(a), file=open(d + "/log", "a"))
assert sys.stdin.read() == "" and os.environ["GH_PROMPT_DISABLED"]
def bad(s, n=1): print(s, file=sys.stderr); sys.exit(n)
if os.path.exists(d + "/offline") and a[:2] != ["auth", "token"]: bad("error connecting to api.github.com\ncheck your internet connection")
if a[:2] == ["auth", "token"]: print("gho_SECRET") if os.path.exists(on) else bad("no oauth token found")
elif a[:2] == ["auth", "login"]:
    print("\n! One-time code (AB12-CD34) copied to clipboard", file=sys.stderr); print("Open this URL to continue in your web browser: https://github.com/login/device", file=sys.stderr, flush=True)
    while not os.path.exists(d + "/approve"): time.sleep(.03)
    open(on, "w")
elif not os.path.exists(on): bad("To get started with GitHub CLI, please run:  gh auth login", 4)
elif a[:2] == ["auth", "logout"]: os.remove(on)
elif a[:2] == ["api", "user"]: print(json.dumps({"login": "me", "name": "My <b>Name</b>", "avatar_url": "https://avatars.githubusercontent.com/u/1?v=4"}))
elif a[0] == "api": print(json.dumps([{"full_name": "me/tool", "description": "<img src=x onerror=alert(1)>", "private": True, "fork": False, "html_url": "https://github.com/me/tool", "pushed_at": ""}, {"full_name": "org/other", "private": False, "html_url": "https://github.com/org/other"}]))
elif a[:2] == ["repo", "create"]: subprocess.run(["git", "init", "-q", "--bare", "-b", "main", d + "/hub/me/" + a[2] + ".git"], check=True); print("https://github.com/me/" + a[2])
elif a[:2] == ["repo", "view"]: print('{"defaultBranchRef":{"name":"main"}}')
elif a[:2] == ["pr", "list"]: print(json.dumps([{"number": 7, "title": "Fix it", "author": {"login": "you"}, "headRefName": "fix", "isDraft": False, "url": "https://github.com/me/tool/pull/7"}]))
elif a[:2] == ["pr", "create"]: print("https://github.com/me/tool/pull/8")
else: bad("unknown: " + " ".join(a))
'''
PIC = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="


@pytest.fixture
def hub(tmp_path, monkeypatch):
    """github.com is a folder, and gh is the script above"""
    d = tmp_path / "gh"; (d / "hub/me").mkdir(parents=True); (tmp_path / "bin").mkdir(exist_ok=True); g = tmp_path / "bin/gh"; g.write_text(GH); g.chmod(0o755)
    (tmp_path / ".gitconfig").write_text(f'[url "file://{d}/hub/"]\n\tinsteadOf = https://github.com/\n[user]\n\tname = T\n\temail = t@example.com\n[init]\n\tdefaultBranch = main\n')
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.setenv("PATH", f"{tmp_path}/bin:/usr/bin:/bin"); monkeypatch.setenv("GH_CONFIG_DIR", str(d)); monkeypatch.setattr(github, "_picture", lambda url: PIC)
    for k in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "GH_TOKEN", "GITHUB_TOKEN"): monkeypatch.delenv(k, raising=False)
    src = repo(tmp_path / "seed"); sh(tmp_path, "git", "clone", "-q", "--bare", str(src), str(d / "hub/me/tool.git"))
    class Hub:
        dir, home, bare = d, tmp_path, d / "hub/me/tool.git"
        def log(self): return [json.loads(x) for x in (d / "log").read_text().splitlines()]
        def other(self, name, text, branch="main"):              # someone else pushes
            o = tmp_path / f"o{time.time_ns()}"; sh(tmp_path, "git", "clone", "-q", str(self.bare), str(o)); sh(o, "git", "switch", "-q", *([branch] if branch == "main" else ["-c", branch])); (o / name).write_text(text); sh(o, "git", "add", "."); sh(o, "git", "commit", "-qm", "theirs"); sh(o, "git", "push", "-q", "origin", branch)
    return Hub()


def test_account(hub):
    assert github.account() == {"installed": True, "login": ""}
    with pytest.raises(project.Problem, match="signed in"): github.repos()
    r = github.login(); assert r == {"code": "AB12-CD34", "url": "https://github.com/login/device"}; github.login_stop()
    with pytest.raises(project.Problem, match="stopped"): github.login_wait()
    github.login(); (hub.dir / "approve").write_text(""); a = github.login_wait(); assert a["login"] == "me" and a["picture"] == PIC
    f = github._cache(); assert f.stat().st_mode & 0o77 == 0 and "SECRET" not in f.read_text() + json.dumps(a)
    n = len(hub.log()); assert github.account()["login"] == "me" and ["api", "user"] not in hub.log()[n:]                 # once a day
    (hub.dir / "offline").write_text(""); a = github.account(True); assert a["offline"] and a["picture"] == PIC
    with pytest.raises(project.Problem, match="internet"): github.repos()
    (hub.dir / "offline").unlink(); assert github.logout("me")["login"] == "" and not f.exists()
    os.remove(hub.home / "bin/gh"); os.environ["PATH"] = str(hub.home / "bin"); assert github.account() == {"installed": False, "login": ""}


def test_picture_only_from_github(monkeypatch):
    monkeypatch.setattr(github.urllib.request, "urlopen", lambda *a, **k: pytest.fail("asked the internet"))
    for u in ("http://avatars.githubusercontent.com/u/1", "https://evil.example/x", "https://githubusercontent.com.evil.example/x", "file:///etc/passwd", ""): assert github._picture(u) == ""


def test_push_pull_branches(hub):
    (hub.dir / "on").write_text(""); me = hub.home / "mine"; me.mkdir()
    for bad in ("tool", "../x/y", "-x/y", "a/b/c", "me/..", "https://evil.example/a/b", "--upload-pack=x/y"):
        with pytest.raises(project.Problem): github.clone(bad, str(me))
    p = github.clone("https://github.com/me/tool.git", str(me)); assert p == str(me / "tool") and sh(p, "git", "config", "remote.origin.url").strip() == "https://github.com/me/tool.git" and "credential" not in open(p + "/.git/config").read()
    with pytest.raises(project.Problem, match="already"): github.clone("me/tool", str(me))
    tip = lambda b="main": sh(hub.bare, "git", "log", "-1", "--format=%s", b).strip()
    def commit(n, t, m): open(f"{p}/{n}", "w").write(t); sh(p, "git", "add", "."); sh(p, "git", "commit", "-qm", m)
    assert github.where(p)["slug"] == "me/tool" and github.where(p)["upstream"] == "origin/main"; commit("n.txt", "1", "mine"); assert project.changes(p)["ahead"] == 1; github.push(p); assert tip() == "mine"
    hub.other("t.txt", "t"); commit("n.txt", "2", "mine 2")
    with pytest.raises(project.Problem, match="Pull first"): github.push(p)
    assert tip() == "theirs"                                                                                             # never forced
    with pytest.raises(project.Problem, match="DIVERGED"): github.pull(p)
    github.pull(p, True); github.push(p); assert os.path.exists(p + "/t.txt") and tip().startswith("Merge")
    hub.other("a.txt", "one\nTHEIRS\nthree\n"); commit("a.txt", "one\nMINE\nthree\n", "mine 3")
    with pytest.raises(project.Problem, match="same lines"): github.pull(p, True)
    assert [f["path"] for f in project.changes(p)["files"] if f["conflict"]] == ["a.txt"]; sh(p, "git", "merge", "--abort"); assert "MINE" in open(p + "/a.txt").read(); sh(p, "git", "reset", "-q", "--hard", "origin/main")
    hub.other("a.txt", "newer\n"); open(p + "/a.txt", "w").write("not committed")
    with pytest.raises(project.Problem, match="write over"): github.pull(p)
    assert open(p + "/a.txt").read() == "not committed"; sh(p, "git", "restore", "a.txt"); github.pull(p)
    github.switch(p, "new/idea", "new"); assert project.changes(p)["branch"] == "new/idea" and github.where(p)["upstream"] == ""; commit("i.txt", "i", "idea"); github.push(p); assert tip("new/idea") == "idea" and github.where(p)["upstream"] == "origin/new/idea"
    hub.other("z.txt", "z", "far"); github.fetch(p); assert github.where(p)["away"] == ["far"]; github.switch(p, "far", "away"); assert os.path.exists(p + "/z.txt"); github.switch(p, "main", "local")
    for bad in ("", "-f", "a b", "a..b", "@{-1}", "-"):
        for how in ("new", "local", "away"):
            with pytest.raises(project.Problem): github.switch(p, bad, how)
    # pull requests
    with pytest.raises(project.Problem, match="Make a branch"): github.pull_start(p)
    assert github.pulls(p)[0]["n"] == 7; github.switch(p, "new/idea", "local"); assert github.pull_start(p) == {"branch": "new/idea", "base": "main", "title": "idea"}
    commit("i.txt", "ii", "idea 2"); assert github.pull_make(p, " -t $(x) ", "--body", "main", True).endswith("/pull/8") and tip("new/idea") == "idea 2"; l = hub.log()[-1]; assert l[l.index("--title") + 1] == "-t $(x)" and l[l.index("--body") + 1] == "--body" and "--draft" in l


def test_publish(hub):
    (hub.dir / "on").write_text(""); e = hub.home / "e"; e.mkdir(); sh(e, "git", "init", "-q"); (e / ".env").write_text("SECRET")
    with pytest.raises(project.Problem, match="Commit something"): github.publish(str(e), "e", True)
    (e / "a").write_text("a"); sh(e, "git", "add", "a"); sh(e, "git", "commit", "-qm", "one")
    for bad in ("", "a b", "--public", "..", "a/b"):
        if bad != "--public":
            with pytest.raises(project.Problem): github.publish(str(e), bad, True)
    assert github.publish(str(e), "my.thing", True) == "me/my.thing" and [x for x in hub.log() if x[:2] == ["repo", "create"]] == [["repo", "create", "my.thing", "--private"]]
    assert sh(hub.dir / "hub/me/my.thing.git", "git", "ls-tree", "-r", "--name-only", "main").split() == ["a"]            # only what was committed
    with pytest.raises(project.Problem, match="already"): github.publish(str(e), "again", True)
    s = subprocess.run(["git", "remote", "set-url", "origin", "git@github.com:me/my.thing.git"], cwd=e); assert github.where(str(e))["slug"] == "me/my.thing"


@pytest.fixture
def ui_hub(hub, tmp_path): (tmp_path / "bin").rename(tmp_path / "bin0"); return hub


def test_github_in_the_app(ui_hub, ui):
    hub = ui_hub; (ui.home / "bin/gh").write_text(GH); (ui.home / "bin/gh").chmod(0o755); ui.js("loadAccount(true)"); ui.until("gha.installed"); opened = []; ui.js("window.B=t=>[...document.querySelectorAll('#view button')].find(b=>b.textContent.startsWith(t))")
    has = lambda s: ui.until(f"$('view').textContent.includes({json.dumps(s)})"); news = lambda s: ui.until(f"$('gitnews') && $('gitnews').textContent.includes({json.dumps(s)})")
    ui.js("$('me').click()"); assert "Sign in to GitHub" in ui.js("return document.querySelector('.popup').textContent"); ui.js("closePopup()"); assert ui.js("return $('me').textContent.length") == 1
    ui.key("Y", ctrlKey=True, shiftKey=True); has("Sign in to GitHub"); ui.js("B('Sign in').click()"); ui.until("document.querySelector('.ghcode')"); assert ui.js("return document.querySelector('.ghcode').textContent") == "AB12-CD34"
    ui.js("B('Cancel').click()"); has("You sign in on github.com"); ui.js("B('Sign in').click()"); ui.until("document.querySelector('.ghcode')"); (hub.dir / "approve").write_text(""); has("Signed in as me."); has("My <b>Name</b>")
    assert ui.js("const i=$('me').querySelector('img'); return [i.src, $('me').title]") == [PIC, "Menu · @me on GitHub"]; ui.until("$('me').querySelector('img').naturalWidth===1")               # the page may show it
    ui.js("put('ghPicture',false)"); assert ui.js("return $('me').querySelectorAll('img').length") == 0; ui.js("put('ghPicture',true)"); assert ui.js("return $('me').querySelectorAll('img').length") == 1
    ui.until("document.querySelectorAll('.ghname').length===2"); assert ui.js("return [...document.querySelectorAll('.ghname')].map(b=>b.textContent)") == ["tool", "org/other"] and ui.js("return document.querySelectorAll('.gh img[src=x]').length") == 0
    ui.js("$('ghfind').value='else/where'; $('ghfind').oninput()"); assert ui.js("return [...document.querySelectorAll('.ghname')].map(b=>b.textContent)") == ["else/where"]; ui.js("$('ghfind').value='tool'; $('ghfind').oninput(); B('Clone').click()")
    ui.until("tabs.size===2 && cur.state==='prompt' && (cur.place.cwd||'').endsWith('/tool')"); has("Cloned to"); has("#7 Fix it"); assert ui.js("return $('ghdir').value") == ui.js("return short(up(cur.place.cwd))"); assert (ui.home / "tool/a.txt").exists()
    # push from the git panel
    (ui.home / "tool/new.txt").write_text("n"); ui.key("G", ctrlKey=True, shiftKey=True); ui.until("B('Stage all')"); ui.js("B('Stage all').click()"); ui.until("B('Commit 1')"); ui.js("const m=document.querySelector('.cmsg'); m.value='from the app'; m.oninput(); B('Commit 1').click()"); ui.until("B('Push ↑1')")
    hub.other("t.txt", "t"); ui.js("B('Push').click()"); news("Pull first"); ui.js("B('Pull').click()"); news("both have new commits"); ui.js("B('Pull and merge').click()"); news("Merged"); ui.js("B('Push').click()"); news("on GitHub"); assert "from the app" in sh(hub.bare, "git", "log", "--format=%s", "main")
    # a new branch, typed in the panel; a command that ends meanwhile doesn't close the form
    ui.js("B('main').click(); [...document.querySelectorAll('.popup button')].find(b=>b.textContent==='New branch…').click()"); ui.until("$('gname')"); ui.js("$('gname').value='my idea'; $('gname').oninput(); B('Make the branch').click()"); news("can't have that name"); ui.js("$('gname').value='idea'; $('gname').oninput(); B('Make the branch').click()"); news("You’re on idea"); ui.until("cur.place.branch==='idea' && !$('gname')")
    # publishing: private unless you say so
    (ui.home / "fresh").mkdir(); ui.do("cd ~/fresh && git init -q && echo 1 > f && git add f && git commit -qm one"); ui.until("B('Publish to GitHub')"); ui.js("B('Publish to GitHub').click()"); ui.until("$('gname') && $('gname').value==='fresh'"); assert ui.js("return document.querySelector('.ghform select').value") == "private"; ui.js("[...document.querySelectorAll('.ghform button')][0].click()"); news("private"); assert ["repo", "create", "fresh", "--private"] in hub.log()
    assert not any("force" in str(x) for x in hub.log())
    # links only ever go to github.com
    import main; ui.js("window.t0=Date.now()"); real = main.QDesktopServices.openUrl; main.QDesktopServices.openUrl = lambda u: opened.append(u.toString())
    try:
        for u in ("https://github.com/me/tool", "https://github.com.evil.example/", "http://github.com/", "file:///etc/passwd", "https://a@github.com/", "javascript:1"): ui.win.bridge.openUrl(u)
    finally: main.QDesktopServices.openUrl = real
    assert opened == ["https://github.com/me/tool"]
    ui.js("openGithub()"); ui.until("B('Sign out')"); ui.js("B('Sign out').click()"); assert (hub.dir / "on").exists(); ui.js("B('Really sign out').click()"); ui.until("!signedIn()"); assert not (hub.dir / "on").exists() and ui.js("return $('me').querySelectorAll('img').length") == 0
