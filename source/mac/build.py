"""Makes Claude Terminal.app and signs it with your certificate.   .venv/bin/python mac/build.py [folder]

You only need this once. It is needed again when mac/starter.m, mac/boot.py, the Python below, the icon or the permissions change:
then raise mac/STARTER, and mac/NEEDS too if a version can't run with an older app. New code and new modules come with updates.
"""
import hashlib
import platform
import plistlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import system  # noqa: E402

NAME, ID = "Claude Terminal", "com.whitejacket88.claude-terminal"
FROM = "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.15.3%2B20261215-{}-apple-darwin-install_only_stripped.tar.gz"
SUMS = {"arm64": ("aarch64", "84b278fa787bc1df60ca98b94e717170ac663718e63e0babaa5777d152578646"), "x86_64": ("x86_64", "db6b7cd50c3ef04829f2d188d1ca78c4c3a5779f3dc9818229d83d08686ad198")}
# What programs in the terminal can ask macOS for. Without its line here macOS refuses, and a line can't be added without signing again: so all of them.
ASKS = {"Microphone": "the microphone", "Camera": "the camera", "AppleEvents": "other apps", "SpeechRecognition": "speech recognition", "Contacts": "your contacts", "Calendars": "your calendars", "CalendarsFullAccess": "your calendars",
        "Reminders": "your reminders", "RemindersFullAccess": "your reminders", "PhotoLibrary": "your photos", "LocationWhenInUse": "your location", "Location": "your location", "BluetoothAlways": "Bluetooth", "LocalNetwork": "devices on your network",
        "DesktopFolder": "files on your desktop", "DocumentsFolder": "files in Documents", "DownloadsFolder": "files in Downloads", "NetworkVolumes": "files on a server", "RemovableVolumes": "files on a removable disk", "SystemAdministration": "settings of this Mac", "AudioCapture": "the sound of other apps", "MotionUsage": "motion data"}


def run(*cmd, **k) -> str:
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **k)
    if r.returncode:
        sys.exit(f"Not built: {Path(str(cmd[0])).name} says: {(r.stderr or r.stdout).strip()[-800:]}")
    return r.stdout


def python(to: Path) -> None:
    arch, want = SUMS[platform.machine()]
    keep = Path.home() / "Library/Caches/claude-terminal-build" / f"{want[:16]}.tar.gz"
    if not keep.exists():
        print("Getting Python...", flush=True)
        keep.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(FROM.format(arch), timeout=60) as r:
            keep.with_suffix(".part").write_bytes(r.read())
        keep.with_suffix(".part").replace(keep)
    if hashlib.sha256(keep.read_bytes()).hexdigest() != want:
        keep.unlink()
        sys.exit("Not built: the Python download isn't what it should be. Try again.")
    with tarfile.open(keep) as t:
        t.extractall(to, filter="data")         # makes the folder "python"


def binaries(app: Path) -> list[Path]:
    kinds = (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe")
    return [f for f in app.rglob("*") if f.is_file() and not f.is_symlink() and f.open("rb").read(4) in kinds]


def certificate() -> str:
    have = run("/usr/bin/security", "find-identity", "-v", "-p", "codesigning")
    for kind in ("Developer ID Application", "Apple Development"):
        for line in have.splitlines():
            if f'"{kind}:' in line:
                return line.split()[1]
    print("No certificate found: signed for this Mac only. macOS will ask for permissions again after each build.")
    return "-"


def build(folder: Path) -> Path:
    app = folder / f"{NAME}.app"
    if app.exists() and not (app / "Contents/Resources/boot.py").exists():
        sys.exit(f"Not built: there is another app at {app}.")
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder, prefix=".build-") as d:
        new = Path(d) / app.name
        res, exe = new / "Contents/Resources", new / "Contents/MacOS" / NAME
        res.mkdir(parents=True)
        exe.parent.mkdir()
        python(res)
        shutil.copy(ROOT / "mac/boot.py", res)
        shutil.copytree(ROOT, res / "first", ignore=shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache", ".git", ".DS_Store", "tests", ".in-use"))
        icons = Path(d) / "x.iconset"
        icons.mkdir()
        if not system._pictures(ROOT / "app/icon.svg", icons):
            sys.exit("Not built: the icon can't be drawn.")
        run("/usr/bin/iconutil", "-c", "icns", "-o", res / "icon.icns", icons)
        lib = res / "python/lib"
        run("/usr/bin/clang", "-fobjc-arc", "-O2", "-Wall", "-mmacosx-version-min=13.0", "-I", next((res / "python/include").glob("python3.*")), ROOT / "mac/starter.m", "-framework", "Cocoa",
            next(lib.glob("libpython3.*.dylib")), "-Wl,-rpath,@executable_path/../Resources/python/lib", "-o", exe)
        v = (ROOT / "VERSION").read_text().strip()
        info = {"CFBundleName": NAME, "CFBundleDisplayName": NAME, "CFBundleIdentifier": ID, "CFBundleExecutable": NAME, "CFBundlePackageType": "APPL", "CFBundleIconFile": "icon", "CFBundleShortVersionString": v, "CFBundleVersion": v,
                "CTStarter": int((ROOT / "mac/STARTER").read_text()), "NSHighResolutionCapable": True, "LSMinimumSystemVersion": "13.0", "LSApplicationCategoryType": "public.app-category.developer-tools", "NSSupportsAutomaticGraphicsSwitching": True,
                **{f"NS{k}UsageDescription".replace("UsageUsage", "Usage"): f"A program in Claude Terminal wants to use {t}." for k, t in ASKS.items()}}
        (new / "Contents/Info.plist").write_bytes(plistlib.dumps(info))
        # Python writes compiled copies next to its files, which would break the seal: they are all made now, and never looked at again.
        run(res / "python/bin/python3", "-I", "-m", "compileall", "-q", "-j", "0", "--invalidation-mode", "unchecked-hash", "-x", "bad_coding|badsyntax|lib2to3", lib)
        who = certificate()
        run("/usr/bin/xattr", "-cr", new)
        inside = [f for f in binaries(new) if f != exe]
        run("/usr/bin/codesign", "--force", "--timestamp=none", "--sign", who, *inside, timeout=100)
        run("/usr/bin/codesign", "--force", "--timestamp=none", "--sign", who, new, timeout=100)
        run("/usr/bin/codesign", "--verify", "--deep", "--strict", new)
        if app.exists():
            app.rename(Path(d) / "old.app")
        new.rename(app)
    return app


if __name__ == "__main__":
    if not system.MAC:
        sys.exit("This makes the Mac app. On Linux, use ./run.sh --install.")
    print(build(Path(sys.argv[1] if sys.argv[1:] else ROOT.parent / "builds").resolve()))
