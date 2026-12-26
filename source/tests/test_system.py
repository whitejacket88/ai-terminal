"""What differs between Linux and macOS."""
import json, os, plistlib, subprocess, sys, time
import pytest
import completion, system
from conftest import ZSH

mac = pytest.mark.skipif(not system.MAC, reason="macOS only")


def test_its_own_terminal(tmp_path):
    import pty
    m, s = pty.openpty(); code = "import os,signal; print(os.getsid(0)==os.getpid(), os.tcgetpgrp(0)==os.getpid(), signal.getsignal(signal.SIGPIPE)); open('/dev/tty').close(); print('tty ok', flush=True); import time; time.sleep(3)"
    p = subprocess.Popen(system.on_terminal([sys.executable, "-c", code]), stdin=s, stdout=s, stderr=s, cwd=tmp_path); os.close(s); out = b""; end = time.time() + 10
    while b"tty ok" not in out and time.time() < end: out += os.read(m, 1000)
    assert b"True True" in out and b"tty ok" in out, out
    assert os.path.realpath(system.cwd(p.pid)) == os.path.realpath(tmp_path); p.kill(); p.wait(); os.close(m)
    assert system.cwd(99999999) == ""


def test_history(tmp_path, monkeypatch):
    f = tmp_path / ".zsh_history"; f.write_bytes(b": 1700000000:0;echo one\nplain\n: 1700000001:0;for i in a\\\ndo x\ncaf\xc3\x83\x89\nplain\n"); monkeypatch.setenv("HISTFILE", str(f))
    assert completion.history() == ["echo one", "for i in a\ndo x", "café", "plain"]


@mac
def test_app_bundle(tmp_path, qapp):
    root = system.SHELL_DIR.parent.parent; run = tmp_path / "it's here/run.sh"; run.parent.mkdir(); run.write_text('#!/bin/bash\necho "started $CT_FROM_DOCK"\n'); run.chmod(0o755)
    for _ in range(2): app = system.app_bundle(tmp_path / "Applications", "Claude Terminal", run, root / "app/icon.svg", "1.2.3")
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes()); assert info["CFBundleShortVersionString"] == "1.2.3" and info["CFBundleIconFile"] == "icon" and (app / "Contents/Resources/icon.icns").stat().st_size > 5000
    assert subprocess.run([app / "Contents/MacOS" / info["CFBundleExecutable"]], capture_output=True, text=True).stdout == "started 1\n"


@mac
def test_path_from_the_dock(tmp_path, monkeypatch):
    (tmp_path / ".zprofile").write_text("echo noise; export PATH=/my/tools:$PATH\n"); monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.setenv("SHELL", "/bin/zsh"); monkeypatch.delenv("ZDOTDIR", raising=False)
    monkeypatch.setenv("PATH", "/usr/bin:/bin"); system.login_environment(); assert os.environ["PATH"] == "/usr/bin:/bin"        # only when started from the Dock
    monkeypatch.setenv("CT_FROM_DOCK", "1"); system.login_environment(); assert "/my/tools" in os.environ["PATH"].split(":") and "CT_FROM_DOCK" not in os.environ


@mac
def test_old_bash_is_a_plain_terminal(monkeypatch):
    monkeypatch.setenv("SHELL", "/bin/bash"); monkeypatch.setattr(system, "bash", lambda: "")
    assert system.shell_command("k", True) == (["/bin/bash", "-l", "-i"], {}, False)


@pytest.mark.skipif(not ZSH, reason="zsh only")
def test_zsh_keeps_your_setup(ui):
    (ui.home / "z").mkdir(); (ui.home / ".zshenv").write_text("ZDOTDIR=$HOME/z\n"); (ui.home / "z/.zprofile").write_text("A=profile\n"); (ui.home / "z/.zlogin").write_text("C=login\n"); (ui.home / "z/.zshrc").write_text("B=rc; alias hey='echo hey there'\n")
    ui.js("openTab()"); ui.until("tabs.size===2 && cur.state==='prompt'")
    assert ui.do("echo $A $B $C ${ZDOTDIR:t} ${HISTFILE:t2}")[2] == "profile rc login z z/.zsh_history" and ui.do("hey")[2] == "hey there"; ui.until("cur.names.has('hey')")


@mac
def test_cmd_keys(ui):
    key = lambda k: ui.js(f"document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{{key:{json.dumps(k)},metaKey:true,bubbles:true,cancelable:true}}))")
    key("t"); ui.until("tabs.size===2 && cur.state==='prompt'"); key("w"); ui.until("tabs.size===1 && cur.state==='prompt'")
    ui.do("echo hi"); key("k"); ui.until("cur.blocks.length===0"); ui.js("$('ask').blur()"); ui.win.bridge.copy("pasted"); key("v"); ui.until("box.value==='pasted'")


def test_resizing_keeps_the_focus(ui):
    (ui.home / "a.txt").write_text(""); ui.do("echo hi"); ui.js("toggleLeft('files')"); ui.until("rows().length"); ui.js("window.t0=Date.now()"); ui.until("Date.now()-t0>500")
    ui.js("rows()[0].focus(); cur.term.resize(cur.term.cols-7, cur.term.rows); window.t0=Date.now()"); ui.until("Date.now()-t0>700")      # zsh prints its prompt again
    assert ui.js("return document.activeElement===rows()[0]")


def test_full_window_programs_get_the_whole_window(ui):
    """codex, claude, vim: they ask for the size once, at the start"""
    (ui.home / "full.py").write_text("import os,time\nprint('\\x1b[?1049h', end='', flush=True); time.sleep(1); print('rows', os.get_terminal_size().lines, flush=True); input(); print('\\x1b[?1049l', end='')\n")
    ui.put("/usr/bin/env python3 ~/full.py"); ui.key("Enter"); ui.until("fullScreen(cur) && read(cur,0,1)!==null && cur.term.buffer.active.getLine(0).translateToString(true).startsWith('rows')")
    rows = int(ui.js("return cur.term.buffer.active.getLine(0).translateToString(true).split(' ')[1]")); assert rows > 30 and rows == ui.js("return cur.term.rows")
    ui.type("\r"); ui.until("cur.state==='prompt' && !fullScreen(cur)"); assert ui.do("echo after")[2] == "after"


def test_a_password_goes_to_the_right_pane(ui, monkeypatch):
    told = []; monkeypatch.setattr(system, "notify", lambda *a: told.append(a[1:])); (ui.home / "ask.py").write_text("import getpass,time\ntime.sleep(2.5)\nprint('got', len(getpass.getpass('Password:')))\n")
    ui.put("/usr/bin/env python3 ~/ask.py"); ui.key("Enter"); ui.until("cur.state==='busy'"); ui.js("window.A=cur; splitPane(cur,'row')"); ui.until("tabs.size===2 && cur!==A && cur.state==='prompt'")
    ui.until("!A.still.hidden && /^Running: .*ask.py · \\d+ s$/.test(A.still.textContent)"); assert not ui.js("return !!A.secret")
    ui.until("A.secret && A.still.textContent.startsWith('Waiting for your password')"); assert ui.js("return A.g.head.dataset.dot") == "needs"
    n = ui.js("return cur.feed.children.length"); ui.put("echo hunter22"); ui.key("Enter"); ui.until(f"cur.feed.children.length>{n}")
    assert ui.js("return [cur.blocks.length, box.value, cur.state, cmds.includes('echo hunter22')]") == [0, "echo hunter22", "prompt", False] and "Nothing was sent" in ui.js("return cur.feed.textContent")
    ui.put(""); ui.win.grab().save(os.environ["CT_SHOT"]) if os.environ.get("CT_SHOT") else None
    ui.js("A.still.dispatchEvent(new MouseEvent('mousedown',{bubbles:true}))"); ui.until("cur===A && document.activeElement===A.term.textarea"); ui.type("hunter22\r")
    ui.until("A.state==='prompt' && !A.secret"); assert "got 8" in ui.js("return outputOf(A,A.blocks.at(-1))") and "hunter22" not in ui.js("return document.body.textContent")
    ui.js("show([...tabs.values()][1])"); assert ui.do("echo fine")[2] == "fine"
    ui.put("/usr/bin/env python3 ~/ask.py"); ui.key("Enter"); ui.until("cur.state==='busy'"); ui.js("openTab()"); ui.until("tabs.size===3 && cur.state==='prompt'"); told.clear(); ui.until("[...tabs.values()][1].secret"); ui.js("return 1"); assert told and told[0][0] == "A password is needed"


def test_on_wayland_the_window_goes_through_x(monkeypatch):      # there, the side cart stopped the picture of the whole window
    import main
    monkeypatch.setattr(system, "MAC", False); monkeypatch.setattr(main.sys, "argv", ["main.py"]); monkeypatch.delenv("QT_QPA_PLATFORM", raising=False); monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0"); monkeypatch.setenv("DISPLAY", ":0")
    assert main._platform() == ["-platform", "xcb;wayland"]
    with monkeypatch.context() as m: m.setenv("QT_QPA_PLATFORM", "offscreen"); assert main._platform() == []       # your own choice counts
    with monkeypatch.context() as m: m.delenv("DISPLAY"); assert main._platform() == []
    with monkeypatch.context() as m: m.delenv("WAYLAND_DISPLAY"); assert main._platform() == []
    monkeypatch.setattr(system, "MAC", True); assert main._platform() == [] and not main._x_on_wayland()


def test_dragging_moves_and_resizes_the_window_until_you_let_go(ui, monkeypatch):
    import main
    from PyQt6.QtCore import QPoint, QRect, Qt
    at, held = [QPoint(300, 100)], [Qt.MouseButton.LeftButton]
    monkeypatch.setattr(main, "_x_on_wayland", lambda: True); monkeypatch.setattr(main.QCursor, "pos", lambda: at[0]); monkeypatch.setattr(main.QApplication, "mouseButtons", lambda: held[0])
    w = ui.win; w.setGeometry(100, 80, 900, 600)
    def drag(what, dx, dy):
        w.bridge.windowDo(what); d = w.bridge._drag; at[0] = at[0] + QPoint(dx, dy); d.step(); held[0] = Qt.MouseButton.NoButton; d.step(); assert not d.timer.isActive(); held[0] = Qt.MouseButton.LeftButton; return w.geometry()
    assert drag("move", 40, 25) == QRect(140, 105, 900, 600)
    assert drag("size-se", 30, 20) == QRect(140, 105, 930, 620) and drag("size-nw", 10, 5) == QRect(150, 110, 920, 615)
    g = drag("size-w", 5000, 0); assert g.right() == 1069 and g.width() >= 480                    # it never turns inside out


def test_pressing_the_title_bar_selects_nothing(ui): assert ui.js("const e=new MouseEvent('mousedown',{button:2,bubbles:true,cancelable:true}); $('drag').dispatchEvent(e); return e.defaultPrevented") is (not system.MAC)
