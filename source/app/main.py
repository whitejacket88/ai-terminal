"""The window: a web page (web/) for the terminals, and this bridge to the shell and the AI programs."""
from __future__ import annotations

import base64
import json
import os
import getpass
import secrets
import signal
import socket
import sys
import threading
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import QObject, Qt, QTimer, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication, QInputDialog, QMainWindow, QMessageBox

import completion
import providers
from pty_session import PtySession

NAME = "Claude Terminal"
HERE = Path(__file__).resolve().parent
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "claude-terminal" / "settings.json"


def shell_command(nonce: str, box: bool) -> tuple[list[str], dict]:
    """box: the app's input box takes the place of the shell's own prompt"""
    env = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor", TERM_PROGRAM="claude-terminal")
    shell = os.environ.get("SHELL") or "/bin/bash"
    if os.path.basename(shell) == "bash":
        env["CT_NONCE"] = nonce
        if box:
            env["CT_BOX"] = "1"
        return [shell, "--rcfile", str(HERE / "shell" / "integration.bash"), "-i"], env
    return [shell, "-i"], env    # other shells work, without blocks


class Bridge(QObject):
    output = pyqtSignal(int, str)
    exited = pyqtSignal(int, int)
    ai = pyqtSignal(int, str, str)
    models = pyqtSignal(str)
    completed = pyqtSignal(int, str, str)

    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.tabs: dict[int, PtySession] = {}
        self.asks: dict[int, providers.Ask] = {}
        self._next = 0

    def _id(self) -> int:
        self._next += 1
        return self._next

    # settings
    @pyqtSlot(result=str)
    def settings(self) -> str:
        try:
            return json.dumps(json.loads(CONFIG.read_text()))
        except (OSError, ValueError):
            return "{}"

    @pyqtSlot(str)
    def saveSettings(self, text: str) -> None:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG.with_suffix(".tmp")
        tmp.write_text(json.dumps(json.loads(text), indent=2))
        tmp.replace(CONFIG)

    # tabs
    @pyqtSlot(str, result=str)
    def openTab(self, text: str) -> str:
        """{cols, rows, from?: tab id, agent?: {provider, model, prompt}} -> {id, nonce} or {error}"""
        o = json.loads(text)
        src = self.tabs.get(o.get("from") or 0)
        cwd = src.cwd() if src else str(Path.home())
        nonce = secrets.token_hex(8)
        box = not o.get("agent") and not o.get("classic") and os.path.basename(os.environ.get("SHELL") or "bash") == "bash"
        try:
            if a := o.get("agent"):
                argv = providers.agent_argv(a["provider"], a.get("model", ""), a.get("prompt", ""))
                env = dict(providers.clean_env(), TERM="xterm-256color", COLORTERM="truecolor")
            else:
                argv, env = shell_command(nonce, box)
            s = PtySession(argv, cwd, env, int(o["cols"]), int(o["rows"]), self)
        except (OSError, providers.AskError) as e:
            return json.dumps({"error": str(e)})
        i = self._id()
        self.tabs[i] = s
        s.output.connect(lambda b, i=i: self.output.emit(i, base64.b64encode(b).decode()))
        s.exited.connect(lambda code, i=i: self._ended(i, code))
        return json.dumps({"id": i, "nonce": nonce, "box": box})

    def _ended(self, i: int, code: int) -> None:
        if s := self.tabs.pop(i, None):
            s.deleteLater()
        self.exited.emit(i, code)

    @pyqtSlot(int, str)
    def write(self, i: int, text: str) -> None:
        if s := self.tabs.get(i):
            s.write(text.encode("utf-8", "surrogatepass"))

    @pyqtSlot(int, str)
    def writeBinary(self, i: int, text: str) -> None:
        if s := self.tabs.get(i):
            s.write(text.encode("latin-1", "ignore"))

    @pyqtSlot(int, int)
    def ack(self, i: int, n: int) -> None:
        if s := self.tabs.get(i):
            s.ack(n)

    @pyqtSlot(int, int, int)
    def resize(self, i: int, cols: int, rows: int) -> None:
        if s := self.tabs.get(i):
            s.resize(cols, rows)

    @pyqtSlot(int, result=str)
    def cwd(self, i: int) -> str:
        s = self.tabs.get(i)
        return s.cwd() if s else ""

    @pyqtSlot(result=str)
    def commands(self) -> str:
        return json.dumps(completion.programs())

    @pyqtSlot(result=str)
    def history(self) -> str:
        return json.dumps(completion.history())

    @pyqtSlot(int, result=str)
    def place(self, i: int) -> str:
        """Where the tab is: {cwd, short, branch}"""
        cwd = self.cwd(i)
        home = str(Path.home())
        short = "~" + cwd[len(home):] if cwd == home or cwd.startswith(home + "/") else cwd
        return json.dumps({"cwd": cwd, "short": short, "branch": completion.branch(cwd), "who": f"{getpass.getuser()}@{socket.gethostname().split('.')[0]}"})

    @pyqtSlot(int, str, str)
    def complete(self, i: int, line: str, names: str) -> None:
        cwd = self.cwd(i)

        def look():
            found = json.dumps(completion.complete(line, cwd, json.loads(names)))
            try:
                self.completed.emit(i, line, found)
            except RuntimeError:
                pass
        threading.Thread(target=look, daemon=True).start()

    @pyqtSlot(int)
    def closeTab(self, i: int) -> None:
        QTimer.singleShot(0, lambda: self._close(i))   # not inside the page's call: the question would freeze it

    def _close(self, i: int) -> None:
        s = self.tabs.get(i)
        if s and (not s.busy() or self.window_.ask_close("This tab is still running something. Close it anyway?")):
            s.close()

    # AI
    @pyqtSlot(str, result=int)
    def ask(self, text: str) -> int:
        o = json.loads(text)
        i = self._id()
        try:
            prompt = providers.build_prompt(o.get("history", []), o["question"], o.get("context", {}))
        except providers.AskError as e:
            QTimer.singleShot(0, lambda e=str(e): (self.ai.emit(i, "error", e), self.ai.emit(i, "done", "")))
            return i
        self.asks[i] = providers.Ask(o["provider"], o["model"], prompt, lambda kind, t, i=i: self._ai(i, kind, t))
        return i

    def _ai(self, i: int, kind: str, text: str) -> None:   # called from the question's thread
        if kind == "done":
            self.asks.pop(i, None)
        try:
            self.ai.emit(i, kind, text)
        except RuntimeError:
            pass    # the window has been closed

    @pyqtSlot(int)
    def stopAsk(self, i: int) -> None:
        if a := self.asks.get(i):
            a.stop()

    @pyqtSlot()
    def findModels(self) -> None:
        def look():
            found = json.dumps(providers.available())
            try:
                self.models.emit(found)
            except RuntimeError:
                pass
        threading.Thread(target=look, daemon=True).start()

    @pyqtSlot(str, result=str)
    def askModelName(self, provider: str) -> str:
        name, ok = QInputDialog.getText(self.window_, NAME, f"Model name for {provider}:")
        return name.strip() if ok else ""

    # the window: its title bar is part of the page
    @pyqtSlot(str)
    def windowDo(self, what: str) -> None:
        w = self.window_
        h = w.windowHandle()
        if what == "move" and h:
            h.startSystemMove()
        elif what == "min":
            w.showMinimized()
        elif what == "max":
            w.showNormal() if w.isMaximized() else w.showMaximized()
        elif what == "close":
            QTimer.singleShot(0, w.close)
        elif what.startswith("size-") and h and not w.isMaximized():
            sides = {"n": Qt.Edge.TopEdge, "s": Qt.Edge.BottomEdge, "e": Qt.Edge.RightEdge, "w": Qt.Edge.LeftEdge}
            edges = Qt.Edge(0)
            for c in what[5:]:
                edges |= sides[c]
            h.startSystemResize(edges)

    # clipboard
    @pyqtSlot(str)
    def copy(self, text: str) -> None:
        QApplication.clipboard().setText(text)

    @pyqtSlot(result=str)
    def paste(self) -> str:
        return QApplication.clipboard().text()


class Page(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, main):   # this page can type into your shell: it never goes anywhere else
        return url.isLocalFile() and Path(url.toLocalFile()) == HERE / "web" / "index.html"

    def createWindow(self, kind):
        return None

    def javaScriptConsoleMessage(self, level, message, line, source):
        print(f"page: {message} ({os.path.basename(source)}:{line})", file=sys.stderr)


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(NAME)
        self.resize(1100, 720)
        self.view = QWebEngineView(self)
        self.page = Page(self.view)
        self.view.setPage(self.page)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        s = self.page.settings()
        s.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        self.bridge = Bridge(self)
        self.page.setBackgroundColor(QColor("#000000"))
        if not json.loads(self.bridge.settings()).get("frame"):
            self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.channel = QWebChannel(self.page)
        self.channel.registerObject("bridge", self.bridge)
        self.page.setWebChannel(self.channel)
        self.setCentralWidget(self.view)
        self.view.load(QUrl.fromLocalFile(str(HERE / "web" / "index.html")))
        self.view.setFocus()

    def dispose(self) -> None:
        sip.delete(self.page)    # the page has to go before Qt's browser profile, or quitting crashes

    def ask_close(self, text: str) -> bool:
        b = QMessageBox.StandardButton
        return QMessageBox.question(self, NAME, text, b.Close | b.Cancel, b.Cancel) == b.Close

    def closeEvent(self, e):
        n = sum(s.busy() for s in self.bridge.tabs.values())
        if n and not self.ask_close(f"{n} tab{'s are' if n > 1 else ' is'} still running something. Close anyway?"):
            return e.ignore()
        for a in list(self.bridge.asks.values()):
            a.stop()
        for t in list(self.bridge.tabs.values()):
            t.close()
        e.accept()


def main() -> int:
    if os.geteuid() == 0:
        print("Don't run this with sudo: start it as yourself.")
        return 1
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = QApplication(sys.argv)
    app.setApplicationName(NAME)
    w = Window()
    w.show()
    code = app.exec()
    w.dispose()
    return code


if __name__ == "__main__":
    sys.exit(main())
