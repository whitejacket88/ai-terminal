"""The signed Mac app: what stays in it (mac/), and that updates and new modules never have to touch it. Building a real one: tests/mac_check.py."""
import json, os, plistlib, shutil, subprocess, sys
from pathlib import Path
import pytest
import github, project, system, updates
from test_updates import rel  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
V = f"python{sys.version_info[0]}.{sys.version_info[1]}"


@pytest.fixture
def mac(tmp_path, monkeypatch):
    """an app with a stand-in for its Python, and a data folder"""
    app = tmp_path / "Claude Terminal.app"; r = app / "Contents/Resources"; (r / "python/bin").mkdir(parents=True); (r / "first/app").mkdir(parents=True); shutil.copy(ROOT / "mac/boot.py", r)
    (r / "python/bin/python3").symlink_to(sys.executable); (r / "first/VERSION").write_text("0.5.0\n"); (app / "Contents/Info.plist").write_bytes(plistlib.dumps({"CTStarter": 1})); monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    class M:
        path, base = app, tmp_path / "data/claude-terminal/app"
        def version(self, v, link=None, env="one", main=True):
            d = self.base / "versions" / v; (d / "app").mkdir(parents=True); (d / "VERSION").write_text(v); e = self.base / "python" / env
            if main: (d / "app/main.py").write_text("")
            if not e.exists(): (e / "bin").mkdir(parents=True); (e / "lib" / V / "site-packages").mkdir(parents=True); (e / "pyvenv.cfg").write_text("home = x\n"); (e / "bin/python").symlink_to(r / "python/bin/python3"); (e / ".done").write_text("")
            (d / ".venv").symlink_to(e)
            if link: (self.base / link).unlink(missing_ok=True); (self.base / link).symlink_to(Path("versions") / v)
            return d
        def find(self): p = subprocess.run([sys.executable, "-I", r / "boot.py", "find"], capture_output=True, text=True, env={**os.environ, "CT_APP": str(app)}); assert p.returncode in (0, 3), p.stderr; return p.stdout.split("\n")[:2] if p.returncode == 0 else None
    return M()


def test_it_starts_the_current_version_with_its_own_modules(mac): d = mac.version("0.9.0", "current"); assert mac.find() == [str(mac.base / "python/one"), str(d / "app/main.py")]
def test_it_goes_to_the_version_before_when_the_current_one_is_damaged(mac): mac.version("0.9.0", "current", main=False); d = mac.version("0.8.0", "previous"); assert mac.find()[1] == str(d / "app/main.py")
def test_a_new_mac_has_to_be_set_up(mac): assert mac.find() is None
def test_missing_modules_are_set_up_again(mac): mac.version("0.9.0", "current"); shutil.rmtree(mac.base / "python/one"); assert mac.find() is None

def test_a_newer_app_brings_its_own_version_unless_you_went_back_from_it(mac):
    mac.version("0.4.0", "current"); assert mac.find() is None; (mac.base / "updates.json").write_text(json.dumps({"skip": "0.5.0"})); assert mac.find()

def test_the_app_can_be_moved(mac):
    mac.version("0.9.0", "current"); p = mac.base / "python/one/bin/python"; p.unlink(); p.symlink_to("/gone/Claude Terminal.app/python3"); assert mac.find() and p.resolve() == Path(sys.executable).resolve()

def test_each_version_brings_its_own_modules(tmp_path, monkeypatch, mac):
    ran = []; monkeypatch.setattr(updates, "APP", mac.path)
    def run(cmd, **k): ran.append([str(c) for c in cmd]); [Path(c).mkdir(parents=True) for c in cmd[-1:] if "venv" in cmd]; return subprocess.CompletedProcess(cmd, 0, "", "")
    monkeypatch.setattr(updates.subprocess, "run", run); a, b, c = (tmp_path / x for x in "abc")
    for d, t in ((a, "x==1\n"), (b, "x==1\n"), (c, "x==1\nnew-module==2\n")): d.mkdir(); (d / "requirements-lock.txt").write_text(t)
    one = updates._python(a); assert ran[0][0] == str(mac.path / "Contents/Resources/python/bin/python3") and len(ran) == 2; assert updates._python(b) == one and len(ran) == 2 and updates._python(c) != one and len(ran) == 4

def test_a_version_that_needs_a_newer_app_changes_nothing(rel, mac, monkeypatch):
    rel.install("0.9.0"); monkeypatch.setattr(updates, "APP", mac.path); s = rel.make("0.9.1"); (s / "mac").mkdir(); (s / "mac/NEEDS").write_text("2\n")
    with pytest.raises(project.Problem, match="newer Claude Terminal app"): updates._place(s, "0.9.1")
    assert updates.status()["current"] == "0.9.0"; (s / "mac/NEEDS").write_text("1\n"); updates._place(s, "0.9.1"); assert updates.status()["current"] == "0.9.1"

@pytest.mark.skipif(not system.MAC, reason="macOS only")
def test_installing_never_writes_into_a_signed_app(rel, mac, monkeypatch):
    rel.install("0.9.0"); to = Path.home() / "Applications/Claude Terminal.app"; shutil.copytree(mac.path, to, symlinks=True); before = sorted(str(p) for p in to.rglob("*")); updates._menu_entry(); assert sorted(str(p) for p in to.rglob("*")) == before

def test_restarting_opens_the_app_again(mac, monkeypatch): monkeypatch.setattr(updates, "APP", mac.path); assert updates.restart_command() == ["/usr/bin/open", "-n", str(mac.path)]; monkeypatch.setattr(updates, "APP", None); assert updates.restart_command()[0].endswith("current/run.sh")
def test_this_version_runs_with_the_app_it_builds(): assert int((ROOT / "mac/NEEDS").read_text()) <= int((ROOT / "mac/STARTER").read_text())
def test_the_code_in_the_app_only_needs_its_python(): assert subprocess.run([sys.executable, "-I", "-S", "-B", "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'app')!r}); import updates"], capture_output=True).returncode == 0
