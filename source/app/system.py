"""What differs between Linux and macOS, in one place."""
from __future__ import annotations

import ctypes
import os
import re
import shutil
import signal
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

MAC = sys.platform == "darwin"
SHELL_DIR = Path(__file__).resolve().parent / "shell"
BREW = ("/opt/homebrew", "/usr/local", "/opt/local")

# Does what Linux's "setsid -c" does. Python ignores two signals, and the program would inherit that.
_SETSID = ("import fcntl, os, signal, sys, termios\n"
           "os.setsid(); fcntl.ioctl(0, termios.TIOCSCTTY, 0)\n"
           "for s in (signal.SIGPIPE, signal.SIGXFSZ): signal.signal(s, signal.SIG_DFL)\n"
           "try: os.execvp(sys.argv[1], sys.argv[1:])\n"
           "except OSError as e: sys.exit(f'{sys.argv[1]}: {e.strerror}')\n")


def on_terminal(argv: list[str]) -> list[str]:
    """argv, started in its own session with its standard input as the terminal. It keeps the process id."""
    return [sys.executable, "-I", "-S", "-c", _SETSID, *argv] if MAC else ["setsid", "-c", *argv]


def cwd(pid: int) -> str:
    """The folder a program is in, or "" if that can't be told."""
    if not MAC:
        try:
            return os.readlink(f"/proc/{pid}/cwd")
        except OSError:
            return ""
    buf = ctypes.create_string_buffer(2352)               # struct proc_vnodepathinfo: the folder's path is at 152
    try:
        n = ctypes.CDLL("/usr/lib/libproc.dylib").proc_pidinfo(pid, 9, ctypes.c_uint64(0), buf, len(buf))
    except OSError:
        return ""
    return _usual(os.fsdecode(buf.raw[152:152 + 1024].split(b"\0", 1)[0])) if n == len(buf) else ""


def _usual(path: str) -> str:
    """macOS answers with links followed (/private/tmp): back to the name people use"""
    home = str(Path.home())
    real = os.path.realpath(home)
    if path == real or path.startswith(real + "/"):
        return home + path[len(real):]
    return path[8:] if re.match(r"/private/(tmp|var|etc)(/|$)", path) else path


# shells
@lru_cache
def _modern(bash: str) -> bool:
    """The marks need bash 5.1. The one that comes with macOS is 3.2."""
    try:
        v = subprocess.run([bash, "--norc", "-c", 'echo "${BASH_VERSINFO[0]} ${BASH_VERSINFO[1]}"'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5).stdout.split()
        return (int(v[0]), int(v[1])) >= (5, 1)
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return False


def bash() -> str:
    """a bash that is new enough, or "" """
    if not MAC:
        return "bash"
    return next((b for b in (shutil.which("bash"), *(d + "/bin/bash" for d in BREW)) if b and os.path.exists(b) and _modern(b)), "")


def shell() -> str:
    return os.environ.get("SHELL") or ("/bin/zsh" if MAC else "/bin/bash")


def shell_command(nonce: str, box: bool) -> tuple[list[str], dict, bool]:
    """-> what to start, its extra environment, and whether it makes the marks that blocks and the input box need"""
    sh, marks = shell(), {"CT_NONCE": nonce, **({"CT_BOX": "1"} if box else {})}
    name = os.path.basename(sh)
    if name == "bash":
        if MAC and not _modern(sh):
            sh = bash() or sh
        if not MAC or _modern(sh):
            return [sh, "--rcfile", str(SHELL_DIR / "integration.bash"), "-i"], marks, True
    if MAC and name == "zsh":           # zsh looks for its start files in ZDOTDIR: ours load yours first
        return [sh, "-l", "-i"], {**marks, "CT_ZDOTDIR": os.environ.get("ZDOTDIR", ""), "ZDOTDIR": str(SHELL_DIR / "zsh")}, True
    return [sh, *(["-l"] if MAC else []), "-i"], {}, False    # other shells work, without blocks


def history_file() -> Path:
    if f := os.environ.get("HISTFILE"):
        return Path(f)
    if MAC and os.path.basename(shell()) == "zsh":
        return Path(os.environ.get("ZDOTDIR") or Path.home()) / ".zsh_history"
    return Path.home() / ".bash_history"


def login_environment() -> None:
    """An app started from the Dock doesn't get the PATH from your shell's start files, and wouldn't find claude, codex or gh."""
    if not MAC or not os.environ.pop("CT_FROM_DOCK", None):
        return
    os.environ.setdefault("LANG", "en_US.UTF-8")
    path = ""
    try:
        p = subprocess.Popen([shell(), "-l", "-i", "-c", "printf '\\n<ct>%s<ct>\\n' \"$(/usr/bin/printenv PATH)\""], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace", start_new_session=True)
        try:
            m = re.search(r"<ct>(.+?)<ct>", p.communicate(timeout=8)[0])
            path = m.group(1) if m else ""
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
    except OSError:
        pass
    have = (path or os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")).split(":")
    more = [str(Path.home() / ".local/bin"), *(d + "/bin" for d in BREW)]
    os.environ["PATH"] = ":".join(dict.fromkeys(have + [d for d in more if os.path.isdir(d)]))


# the desktop
TRASH = ["gio", "trash", "--"]
if MAC:
    TRASH = ["/usr/bin/trash"] if os.path.exists("/usr/bin/trash") else ["/usr/bin/osascript", "-e", "on run argv", "-e", 'tell application "Finder" to delete (POSIX file (item 1 of argv) as alias)', "-e", "end run", "--"]


def notify(app: str, title: str, body: str) -> None:
    if MAC:
        argv = ["/usr/bin/osascript", "-e", "on run argv", "-e", "display notification (item 2 of argv) with title (item 1 of argv)", "-e", "end run", "--", title, body]
    elif shutil.which("notify-send"):
        argv = ["notify-send", "-a", app, "--", title, body]
    else:
        return
    subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def no_dock_icon() -> None:
    """for windows nobody should see: tests, and trying out an update"""
    if not MAC:
        return
    objc = ctypes.CDLL("/usr/lib/libobjc.dylib")
    ctypes.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit")
    objc.objc_getClass.restype = objc.sel_registerName.restype = ctypes.c_void_p
    objc.objc_getClass.argtypes = objc.sel_registerName.argtypes = [ctypes.c_char_p]
    send = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(("objc_msgSend", objc))
    sel, cls = objc.sel_registerName, objc.objc_getClass
    text = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p)(("objc_msgSend", objc))
    put = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(("objc_msgSend", objc))
    policy = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long)(("objc_msgSend", objc))
    string = lambda t: text(cls(b"NSString"), sel(b"stringWithUTF8String:"), t)
    # first say so in the program's own description: otherwise the icon is there for a moment and the Dock jumps
    info = send(send(cls(b"NSBundle"), sel(b"mainBundle")), sel(b"infoDictionary"))
    if info:
        put(info, sel(b"setObject:forKey:"), string(b"1"), string(b"LSBackgroundOnly"))
    policy(send(cls(b"NSApplication"), sel(b"sharedApplication")), sel(b"setActivationPolicy:"), 2)


def app_bundle(folder: Path, name: str, run: Path, icon: Path, version: str) -> Path:
    """A small app that starts run.sh, for the Applications folder and the Dock."""
    import plistlib
    import shlex
    import tempfile
    app = folder / f"{name}.app"
    for d in ("MacOS", "Resources"):
        (app / "Contents" / d).mkdir(parents=True, exist_ok=True)
    start = app / "Contents/MacOS/start"
    start.write_text(f"#!/bin/bash\nexport CT_FROM_DOCK=1\nexec {shlex.quote(str(run))}\n")
    start.chmod(0o755)
    info = {"CFBundleName": name, "CFBundleDisplayName": name, "CFBundleIdentifier": "local.claude-terminal", "CFBundleExecutable": "start", "CFBundlePackageType": "APPL",
            "CFBundleShortVersionString": version, "CFBundleVersion": version, "NSHighResolutionCapable": True}
    with tempfile.TemporaryDirectory(suffix=".iconset") as d:
        if _pictures(icon, Path(d)) and subprocess.run(["/usr/bin/iconutil", "-c", "icns", "-o", str(app / "Contents/Resources/icon.icns"), d], capture_output=True).returncode == 0:
            info["CFBundleIconFile"] = "icon"
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps(info))
    os.utime(app)                          # Finder looks at the icon again
    return app


def _pictures(icon: Path, to: Path) -> bool:
    from PyQt6.QtCore import QSize
    from PyQt6.QtGui import QImageReader
    for size in (16, 32, 128, 256, 512):
        for times in (1, 2):
            r = QImageReader(str(icon))
            r.setScaledSize(QSize(size * times, size * times))
            if not r.read().save(str(to / f"icon_{size}x{size}{'@2x' if times == 2 else ''}.png")):
                return False
    return True
