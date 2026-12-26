"""Builds the real signed Mac app and tries it, without windows: first start, an update that brings a new module, going back, moving the app.
After every step the seal has to be whole. Needs the internet. .venv/bin/python tests/mac_check.py"""
import json, os, shutil, subprocess, sys, tarfile, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT / "mac"), str(ROOT / "app"), str(ROOT / "tests")]
import build
from test_updates import GH

d = Path(os.path.realpath(tempfile.mkdtemp(prefix="ct mac "))); t0 = time.time()
env = {k: v for k, v in os.environ.items() if not k.startswith(("CT_", "PYTHON", "XDG_", "ZDOTDIR"))}; env.update(HOME=str(d), XDG_DATA_HOME=str(d / "data"), XDG_CONFIG_HOME=str(d / "cfg"), SHELL="/bin/zsh", REL=str(d / "rel"), PIP_CACHE_DIR=str(Path.home() / "Library/Caches/pip"),
    QT_QPA_PLATFORM="offscreen", QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu", PATH=f"{d}/gb:/usr/bin:/bin"); base = d / "data/claude-terminal/app"
bad = 0
def say(ok, what, more=""):
    global bad; bad += not ok; print("ok " if ok else "NOT", f"{time.time()-t0:5.0f}s", what, "" if ok else str(more)[-900:], flush=True)
def sealed(when): r = subprocess.run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", app], capture_output=True, text=True); say(r.returncode == 0, "seal whole after " + when, r.stderr)
def start(): return subprocess.run([app / "Contents/MacOS/Claude Terminal", "--check"], env=env, capture_output=True, text=True, timeout=170, stdin=subprocess.DEVNULL, cwd=d)
def ask(code): return subprocess.run([base / "current/.venv/bin/python", "-c", "import json, updates; r = " + code + "; print(json.dumps(r))"], env={**env, "CT_APP": str(app)}, cwd=base / "current/app", capture_output=True, text=True, timeout=170)
try:
    app = build.build(d / "Apps"); sealed("building"); r = start(); say(r.returncode == 0 and "started fine" in r.stdout, "first start on a new Mac", r.stdout + r.stderr); sealed("the first start")
    v = (ROOT / "VERSION").read_text().strip(); say((base / "current/VERSION").read_text().strip() == v, "its own version is in place"); t1 = time.time(); r = start(); say(r.returncode == 0, f"starts again ({time.time()-t1:.1f}s)", r.stderr)
    s = d / "rel/ai/source"; shutil.copytree(ROOT, s, ignore=shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache")); (s / "VERSION").write_text("99.0.0\n")
    with open(s / "requirements-lock.txt", "a") as f: f.write("PyYAML\n")            # a module with compiled parts that no version had
    m = s / "app/main.py"; text = m.read_text(); at = "if __name__ == \"__main__\":\n"; assert text.count(at) == 1
    m.write_text(text.replace(at, at + "    import yaml; from ctypes import util  # noqa\n    from PyQt6.QtCore import QCoreApplication\n    print('PROBE', yaml.__with_libyaml__, sys.executable, sys.prefix, sep='|')\n"))
    with tarfile.open(d / "rel/v99.0.0.tar.gz", "w:gz") as tar: tar.add(s.parent, arcname="ai-terminal-99.0.0")
    (d / "rel/latest").write_text("v99.0.0"); (d / "gb").mkdir(); (d / "gb/gh").write_text(GH.replace("/usr/bin/python3", sys.executable)); (d / "gb/gh").chmod(0o755)
    r = ask("updates.update()"); say(r.returncode == 0 and json.loads(r.stdout or "{}").get("current") == "99.0.0", "an update brings a new module", r.stderr); sealed("the update")
    r = start(); p = next((x for x in r.stdout.splitlines() if x.startswith("PROBE")), ""); say(r.returncode == 0 and p.startswith("PROBE|True|" + str(base / "python")), "the signed app runs it with that module", r.stdout + r.stderr)
    r = ask("updates.back()"); say(r.returncode == 0 and (base / "current/VERSION").read_text().strip() == v, "going back", r.stderr); r = start(); say(r.returncode == 0 and "PROBE" not in r.stdout, "the version before starts", r.stdout + r.stderr); sealed("going back")
    (d / "Other place").mkdir(); app = app.rename(d / "Other place" / app.name); r = start(); say(r.returncode == 0, "starts after the app was moved", r.stdout + r.stderr); sealed("moving")
finally: shutil.rmtree(d, ignore_errors=True)
print("all fine" if not bad else f"{bad} not fine"); sys.exit(bad > 0)
