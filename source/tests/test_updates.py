"""Installing, updating and going back, with a stand-in for GitHub. Nothing here uses the internet."""
import fcntl, json, os, shutil, subprocess, sys, tarfile, time
from pathlib import Path
import pytest
import github, project, updates

ROOT = Path(__file__).resolve().parent.parent
GH = r'''#!/usr/bin/python3
import json, os, shutil, sys
a, d = sys.argv[1:], os.environ["REL"]; print(json.dumps(a), file=open(d + "/log", "a")); v = open(d + "/latest").read() if os.path.exists(d + "/latest") else ""
if os.path.exists(d + "/offline"): sys.exit("error connecting to api.github.com")
if a[0] == "api": print(json.dumps({"tag_name": v, "html_url": "https://github.com/whitejacket88/ai-terminal/releases/tag/" + v})) if v else sys.exit("gh: Not Found (HTTP 404)")
elif a[:2] == ["release", "download"]: o = a[a.index("--dir") + 1]; os.makedirs(o); shutil.copy(d + "/" + a[2] + ".tar.gz", o)
elif a[:2] == ["release", "view"]: sys.exit(0 if a[2] == v else 1)
elif a[:2] == ["release", "create"]: pass
else: sys.exit("unknown")
'''


@pytest.fixture
def rel(tmp_path, monkeypatch):
    d = tmp_path / "rel"; d.mkdir(); (tmp_path / "gb").mkdir(); g = tmp_path / "gb/gh"; g.write_text(GH); g.chmod(0o755)
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.setenv("REL", str(d)); monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data")); monkeypatch.setenv("PATH", f"{tmp_path}/gb:" + os.environ["PATH"])
    def python(folder): p = updates.base() / "python/one"; (p / "bin").mkdir(parents=True, exist_ok=True); return p             # no 700 MB download in a test
    monkeypatch.setattr(updates, "_python", python)
    class Rel:
        dir, starts = d, []
        def make(self, v, inside=None, leave=(), extra=None):
            s = tmp_path / f"ai-{v}-{time.time_ns()}/source"; (s / "app").mkdir(parents=True)
            for f, t in {"app/main.py": f"# {v}", "run.sh": "#!/bin/sh\n", "requirements-lock.txt": "x==1\n", "VERSION": (inside or v) + "\n"}.items():
                if f not in leave: (s / f).write_text(t)
            return s
        def publish(self, v, tag=None, **k):
            s = self.make(v, **k); tag = tag or "v" + v
            with tarfile.open(d / f"{tag}.tar.gz", "w:gz") as t: t.add(s.parent, arcname="ai-terminal-" + v)
            (d / "latest").write_text(tag)
        def install(self, v): updates._place(self.make(v), v)
        def log(self): return [json.loads(x) for x in (d / "log").read_text().splitlines()] if (d / "log").exists() else []
    r = Rel(); monkeypatch.setattr(updates, "_starts", lambda f: r.starts.append(f.name)); return r


def test_versions():
    assert updates.parts("v0.10.0") > updates.parts("0.9.12") and updates.parts("1.0") == updates.parts("1.0.0-rc1") == updates.parts("") == updates.parts("../1.2.3") == () and updates.parts(updates.VERSION) and updates.VERSION == (ROOT / "VERSION").read_text().strip()


def test_update_and_back(rel):
    s = updates.check(); assert not s["current"] and not s["new"] and rel.log() == []                                       # not installed: doesn't ask GitHub
    with pytest.raises(project.Problem, match="Install"): updates.update()
    rel.install("0.9.0"); b = updates.base(); assert os.readlink(b / "current") == "versions/0.9.0" and updates.status()["previous"] == ""
    assert updates.check(True)["latest"] == ""; rel.publish("0.10.0"); n = len(rel.log()); assert not updates.check()["new"] and len(rel.log()) == n and updates.check(True)["new"]           # once a day, unless you ask
    s = updates.update(); assert s["current"] == "0.10.0" and s["previous"] == "0.9.0" and not s["new"] and rel.starts == ["0.9.0", "0.10.0"] and (b / "current/app/main.py").read_text() == "# 0.10.0"
    n = len(rel.log()); updates.update(); assert not any(x[:2] == ["release", "download"] for x in rel.log()[n:])
    s = updates.back(); assert s["current"] == "0.9.0" and s["previous"] == "0.10.0" and not s["new"]                         # the one you left isn't pushed on you
    rel.publish("0.10.1"); assert updates.check(True)["new"]; s = updates.update(); assert [s["current"], s["previous"]] == ["0.10.1", "0.9.0"] and sorted(p.name for p in (b / "versions").iterdir()) == ["0.10.1", "0.9.0"]     # older ones are cleaned up
    assert not [p.name for p in b.iterdir() if p.name.startswith(".new")]
    f = open(b / "versions/0.9.0/.in-use", "a"); fcntl.flock(f, fcntl.LOCK_SH); rel.publish("0.11.0"); updates.update(); rel.publish("0.12.0"); updates.update(); assert (b / "versions/0.9.0").exists()      # a window still runs it
    f.close(); rel.publish("0.13.0"); updates.update(); assert sorted(p.name for p in (b / "versions").iterdir()) == ["0.12.0", "0.13.0"]
    (rel.dir / "offline").write_text("")
    with pytest.raises(project.Problem, match="internet"): updates.update()


def test_a_bad_release_changes_nothing(rel, monkeypatch):
    rel.install("0.9.0"); b = updates.base(); same = lambda: os.readlink(b / "current") == "versions/0.9.0" and [p.name for p in (b / "versions").iterdir()] == ["0.9.0"] and not [p for p in b.iterdir() if p.name.startswith(".new")]
    def fails(why):
        with pytest.raises(project.Problem, match=why): updates.update()
        assert same(), why
    rel.publish("0.10.0", inside="0.9.9"); fails("VERSION file"); rel.publish("0.10.0", leave=("run.sh",)); fails("not complete"); rel.publish("0.10.0", tag="newest"); fails("v1.2.3")
    rel.publish("0.10.0"); (rel.dir / "v0.10.0.tar.gz").write_bytes(b"\x1f\x8bnope"); fails("damaged")
    s = rel.make("0.10.0")
    with tarfile.open(rel.dir / "v0.10.0.tar.gz", "w:gz") as t: t.add(s.parent, arcname="a"); i = tarfile.TarInfo("../../evil"); t.addfile(i)
    fails("damaged"); assert not list(b.parent.rglob("evil"))
    rel.publish("0.10.0")
    def broken(f): raise project.Problem("doesn't start")
    monkeypatch.setattr(updates, "_starts", broken); fails("doesn't start")
    with updates._Only():
        with pytest.raises(project.Problem, match="already updating"): updates.update()
    rel.publish("0.8.0"); assert not updates.check(True)["new"] and updates.update()["current"] == "0.9.0" and same()          # never to an older one


def test_does_it_start(tmp_path):
    """the real check, on this very version and on a broken one"""
    for name, spoil in (("good", None), ("js", ("app/web/app.js", "\nthrow new Error('broken page');\n")), ("py", ("app/main.py", "\nraise SystemExit('broken program')\n"))):
        f = tmp_path / name; shutil.copytree(ROOT, f, ignore=shutil.ignore_patterns(".venv", "__pycache__", ".git", "tests")); (f / ".venv").symlink_to(ROOT / ".venv")
        if spoil: p = f / spoil[0]; p.write_text(p.read_text().replace('if __name__ == "__main__":', spoil[1] + 'if __name__ == "__main__":') if name == "py" else p.read_text() + spoil[1])
        if not spoil: updates._starts(f)
        else:
            with pytest.raises(project.Problem, match="broken p"): updates._starts(f)


def test_menu_entry(rel, monkeypatch):
    rel.install("0.9.0"); monkeypatch.setattr(updates, "HERE", (updates.base() / "current").resolve()); updates.install()
    if sys.platform == "darwin":
        start = (rel.dir.parent / "Applications/Claude Terminal.app/Contents/MacOS/start").read_text(); assert f"{updates.base()}/current/run.sh" in start; return
    e = (updates.base().parent.parent / "applications/claude-terminal.desktop").read_text()
    assert f'Exec="{updates.base()}/current/run.sh"' in e and f"Icon={updates.base()}/current/app/icon.svg" in e


def test_about_page(ui, monkeypatch):
    S = dict(version="0.10.0", installed=True, current="0.10.0", previous="0.9.0", latest="0.11.0", url="https://github.com/whitejacket88/ai-terminal/releases/tag/v0.11.0", new=True, checked=1); calls = []
    def job(name, **more):
        def f(*a): calls.append(name); S.update(more); return dict(S)
        return f
    monkeypatch.setattr(updates, "check", job("check")); monkeypatch.setattr(updates, "update", job("update", current="0.11.0", previous="0.10.0", new=False)); has = lambda t: ui.until(f"$('setrows').textContent.includes({json.dumps(t)})")
    B = lambda t: f"[...document.querySelectorAll('#setrows button')].find(b=>b.textContent==={json.dumps(t)})"
    ui.js("openSettings('about')"); has("Install this version"); has("never updates itself")                                 # this test runs from a project folder
    ui.js("updCheck(true)"); ui.until(B("Update to 0.11.0")); assert ui.js("return $('me').classList.contains('news')"); ui.js("$('me').click()"); assert ui.js("return document.querySelector('.popup button').textContent") == "Update to 0.11.0"; ui.js("closePopup()"); assert "update" not in calls         # only on a click
    ui.js(B("Update to 0.11.0") + ".click()"); has("Restart to use it"); ui.until(B("Restart now")); assert calls.count("update") == 1; b = ui.win.bridge; asked = []
    b.edited = True; monkeypatch.setattr(ui.win, "ask_close", lambda t: asked.append(t)); ui.js(B("Restart now") + ".click()"); ui.js("window.t0=Date.now()"); ui.until("Date.now()-t0>200"); assert asked and not b.again and ui.win.isVisible(); b.edited = False       # unsaved work: you can still say no


def test_release_script(rel, tmp_path):
    hub = tmp_path / "hub.git"; r = tmp_path / "clone"; run = lambda *a, cwd=r: subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout
    env = {**os.environ, "HOME": str(tmp_path)}; (tmp_path / ".gitconfig").write_text(f'[url "file://{hub}"]\n\tinsteadOf = https://github.com/whitejacket88/ai-terminal.git\n[user]\n\tname=T\n\temail=t@example.com\n')
    os.environ["HOME"], home = str(tmp_path), os.environ["HOME"]
    try:
        run("git", "init", "-q", "--bare", "-b", "main", str(hub), cwd=tmp_path); run("git", "init", "-q", "-b", "main", str(r), cwd=tmp_path); s = r / "source"; (s / "app").mkdir(parents=True); (s / "tests").mkdir()
        shutil.copy(ROOT / "release.sh", s); (s / "release.sh").chmod(0o755); shutil.copy(ROOT / "app/updates.py", s / "app"); (s / "VERSION").write_text("0.10.0\n"); (s / "tests/all.sh").write_text("#!/bin/sh\nexit $(cat /dev/null; [ -e \"$REL/red\" ] && echo 1 || echo 0)\n"); (s / "tests/all.sh").chmod(0o755)
        run("git", "remote", "add", "origin", "https://github.com/whitejacket88/ai-terminal.git"); run("git", "add", "."); run("git", "commit", "-qm", "a"); run("git", "push", "-qu", "origin", "main")
        go = lambda a="y\n": subprocess.run([str(s / "release.sh")], input=a, env=env, capture_output=True, text=True); made = lambda: [x for x in rel.log() if x[:2] == ["release", "create"]]
        assert "said no" in go("n\n").stderr and not made(); (rel.dir / "red").write_text(""); assert "tests" in go().stderr; (rel.dir / "red").unlink()
        (s / "new").write_text(""); assert "commit" in go().stderr; run("git", "add", "."); run("git", "commit", "-qm", "b"); assert "Push or pull" in go().stderr; run("git", "push", "-q")
        (rel.dir / "latest").write_text("v0.10.0"); assert "already released" in go().stderr; (rel.dir / "latest").unlink(); run("git", "switch", "-qc", "x"); assert "not on main" in go().stderr; run("git", "switch", "-q", "main"); assert not made()
        p = go(); assert p.returncode == 0, p.stderr; c = made(); assert len(c) == 1 and c[0][2] == "v0.10.0" and c[0][c[0].index("--target") + 1] == run("git", "rev-parse", "HEAD").strip()
        run("git", "remote", "set-url", "origin", "https://github.com/someone/else.git"); assert "belong" in go().stderr
    finally: os.environ["HOME"] = home
