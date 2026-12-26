"""The window: a web page (web/) for the terminals, and this bridge to the shell and the AI programs."""
from __future__ import annotations

import base64
import json
import os
import getpass
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import QObject, QPoint, QRect, QSize, Qt, QTimer, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QCursor, QDesktopServices, QFontDatabase, QIcon
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMainWindow, QMessageBox

import agent
import cart
import completion
import drive
import github
import manager
import notes
import photo
import project
import providers
import soul
import store
import system
import updates
from pty_session import PtySession

NAME = "Claude Terminal"
VERSION = updates.VERSION      # from the VERSION file
HERE = Path(__file__).resolve().parent
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "claude-terminal" / "settings.json"


def shell_command(nonce: str, box: bool) -> tuple[list[str], dict, bool]:
    """box: the app's input box takes the place of the shell's own prompt. -> command, environment, does this shell have a box"""
    env = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor", TERM_PROGRAM="claude-terminal")
    argv, more, marks = system.shell_command(nonce, box)
    return argv, {**env, **more}, box and marks


class Bridge(QObject):
    output = pyqtSignal(int, str)
    exited = pyqtSignal(int, int)
    ai = pyqtSignal(int, str, str)
    models = pyqtSignal(str)
    completed = pyqtSignal(int, str, str)
    secret = pyqtSignal(int, bool)
    agentEvent = pyqtSignal(int, str)
    ran = pyqtSignal(int, str)
    photoPicked = pyqtSignal(str)
    folderPicked = pyqtSignal(str)
    cartState = pyqtSignal(str)
    cartWanted = pyqtSignal()

    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.tabs: dict[int, PtySession] = {}
        self.asks: dict[int, providers.Ask] = {}
        self.agents: dict[int, agent.Agent] = {}
        self.cart_who = "you"
        self.closing = False
        self.edited = False
        self.again = False
        self.prefs: dict = {}
        self._load()
        self._next = 0

    def _id(self) -> int:
        self._next += 1
        return self._next

    # settings
    @pyqtSlot(result=str)
    def settings(self) -> str:
        return json.dumps(self.prefs)

    def _load(self) -> None:
        try:
            p = json.loads(CONFIG.read_text())
            self.prefs = p if isinstance(p, dict) else {}
        except FileNotFoundError:
            self.prefs = {}
        except (OSError, ValueError):       # hand-edited and broken: keep it, start with the defaults
            self.prefs = {}
            try:
                CONFIG.replace(CONFIG.with_suffix(".broken"))
            except OSError:
                pass
        self._privacy()

    def _privacy(self) -> None:
        providers.PRIVACY.update(redact=self.prefs.get("redact", True), patterns=self.prefs.get("redactPatterns", []))

    @pyqtSlot(str)
    def saveSettings(self, text: str) -> None:
        self.prefs = json.loads(text)
        self._privacy()
        self._store(CONFIG, self.prefs)

    @staticmethod
    def _store(path: Path, data) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:    # rules and MCP settings can be private
            json.dump(data, f, indent=2)
        tmp.replace(path)

    # what was open: tabs, and the window's size
    def state(self) -> dict:
        try:
            s = json.loads(CONFIG.with_name("state.json").read_text())
            return s if isinstance(s, dict) else {}
        except (OSError, ValueError):
            return {}

    def keep(self, **more) -> None:
        self._store(CONFIG.with_name("state.json"), {**self.state(), **more})

    @pyqtSlot(result=str)
    def savedTabs(self) -> str:
        return json.dumps(self.state().get("tabs", []))

    @pyqtSlot(str)
    def saveTabs(self, text: str) -> None:
        if not self.closing:
            self.keep(tabs=json.loads(text))

    @pyqtSlot(result=str)
    def about(self) -> str:
        return json.dumps({"version": VERSION, "user": getpass.getuser(), "home": str(Path.home()), "host": socket.gethostname().split(".")[0], "config": str(CONFIG), "app": str(HERE.parent), "mac": system.MAC, "photos": bytes(QUrl.fromLocalFile(str(photo.folder())).toEncoded()).decode(),
                           "fonts": [f for f in QFontDatabase.families() if QFontDatabase.isFixedPitch(f)]})

    @pyqtSlot(str)
    def openFile(self, which: str) -> None:
        target = {"settings": CONFIG, "app": HERE.parent}.get(which)
        if target:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    @pyqtSlot(float, float)
    def look(self, opacity: float, zoom: float) -> None:   # opacity is done by the page: its background is see-through
        self.window_.view.setZoomFactor(min(2.0, max(0.5, zoom)))

    @pyqtSlot()
    def pickPhoto(self) -> None:
        def ask():
            d = QFileDialog(self.window_, "Choose a background photo", str(Path.home() / "Pictures") if (Path.home() / "Pictures").is_dir() else str(Path.home()), photo.KINDS)
            d.setFileMode(QFileDialog.FileMode.ExistingFile)
            d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            d.fileSelected.connect(self.photoPicked.emit)
            d.open()                       # the app keeps working meanwhile
        QTimer.singleShot(0, ask)

    @pyqtSlot()
    def pickFolder(self) -> None:
        def ask():
            d = QFileDialog(self.window_, "Choose the folder that holds your projects", self.prefs.get("workspace") or str(Path.home()))
            d.setFileMode(QFileDialog.FileMode.Directory)
            d.setOption(QFileDialog.Option.ShowDirsOnly)
            d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            d.fileSelected.connect(lambda p: self.folderPicked.emit(os.path.realpath(p)))    # a tab's folder never has links in it either
            d.open()
        QTimer.singleShot(0, ask)

    @pyqtSlot()
    def beep(self) -> None:
        QApplication.beep()

    @pyqtSlot(str, str)
    def notify(self, title: str, body: str) -> None:
        system.notify(NAME, title, body[:200])

    # tabs
    @pyqtSlot(str, result=str)
    def openTab(self, text: str) -> str:
        """{cols, rows, from?: tab id, agent?: {provider, model, prompt}} -> {id, nonce} or {error}"""
        o = json.loads(text)
        src = self.tabs.get(o.get("from") or 0)
        cwd = o.get("cwd") or (src.cwd() if src else "")
        cwd = cwd if os.path.isdir(cwd) else str(Path.home())
        nonce = secrets.token_hex(8)
        box = not o.get("agent") and not o.get("classic")
        try:
            if a := o.get("agent"):
                argv = providers.agent_argv(a["provider"], a.get("model", ""), a.get("prompt", ""))
                argv[1:1] = soul.arguments(a["provider"]) + manager.own_tab(a["provider"], self.prefs, os.path.realpath(cwd), str(CONFIG))
                env = dict(providers.clean_env(), TERM="xterm-256color", COLORTERM="truecolor")
            else:
                argv, env, box = shell_command(nonce, box)
            s = PtySession(argv, cwd, env, int(o["cols"]), int(o["rows"]), self)
        except (OSError, providers.AskError) as e:
            return json.dumps({"error": str(e)})
        i = self._id()
        self.tabs[i] = s
        s.output.connect(lambda b, i=i: self.output.emit(i, base64.b64encode(b).decode()))
        s.secret.connect(lambda on, i=i: self.secret.emit(i, on))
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
        if s and (not s.busy() or not self.prefs.get("warnClose", True) or self.window_.ask_close("This tab is still running something. Close it anyway?")):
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

    @pyqtSlot(bool)
    def unsaved(self, on: bool) -> None:
        self.edited = on

    # side panels and saved conversations: answered from a background thread
    @pyqtSlot(int, str, str)
    def call(self, n: int, what: str, text: str) -> None:
        jobs = {"changes": project.changes, "diff": project.diff, "stage": project.stage, "unstage": project.unstage, "discard": project.discard, "commit": project.commit,
                "files": project.files, "make": project.make, "rename": project.rename, "transfer": project.transfer, "trash": project.trash, "search": project.search, "read": project.read, "write": project.write,
                "photoUse": photo.use, "photoDrop": photo.drop, "notes": notes.listing, "noteLoad": notes.load, "noteSave": notes.save, "notePin": notes.pin, "noteTrash": notes.trash,
                "ghAccount": github.account, "ghLogin": github.login, "ghWait": github.login_wait, "ghStop": github.login_stop, "ghLogout": github.logout, "ghRepos": github.repos, "ghClone": github.clone, "ghWhere": github.where,
                "ghPush": github.push, "ghPull": github.pull, "gitFetch": github.fetch, "gitSwitch": github.switch, "ghPublish": github.publish, "ghPulls": github.pulls, "ghPullStart": github.pull_start, "ghPullMake": github.pull_make, "ghPullOpen": github.pull_open,
                "updCheck": updates.check, "updInstall": updates.update, "updBack": updates.back, "updSetup": updates.install,
                "managerLog": manager.log, "managerOverrule": manager.overrule, "soulLoad": soul.load, "soulSave": soul.save, "soulReset": soul.reset,
                "chats": store.listing, "chatSave": store.save, "chatLoad": store.load, "chatDelete": store.delete, "chatClear": store.clear}
        args = json.loads(text)

        def work():
            try:
                out = {"ok": jobs[what](*args)}
            except (project.Problem, OSError, ValueError, KeyError) as e:
                out = {"error": str(e) or type(e).__name__}
            try:
                self.ran.emit(n, json.dumps(out))
            except RuntimeError:
                pass
        threading.Thread(target=work, daemon=what not in ("chatSave", "write", "commit", "transfer", "rename", "trash", "noteSave", "notePin", "noteTrash", "ghPush", "ghPull", "gitSwitch", "ghClone", "ghPublish", "ghPullMake", "ghPullOpen", "updInstall", "updBack", "updSetup")).start()

    @pyqtSlot(str)
    def openPath(self, path: str) -> None:
        if os.path.exists(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    @pyqtSlot(str)
    def openUrl(self, url: str) -> None:           # in your own browser, and only GitHub
        u = QUrl(url)
        if u.scheme() == "https" and u.host() == "github.com" and not u.userInfo():
            QDesktopServices.openUrl(u)

    # the side cart: a website in a view of its own, which has no bridge
    def _cart(self) -> cart.Cart:
        """The one that the panel shows: yours, or the agents'."""
        w = self.window_
        if self.cart_who == "agent":
            return self.agent_cart()
        if not w.cart:
            w.cart = cart.Cart(w.view, lambda s: self.cartState.emit(json.dumps({**s, "who": "you"})))
        return w.cart

    def agent_cart(self) -> drive.AgentCart:
        w = self.window_
        if not w.agent_cart:
            w.agent_cart = drive.AgentCart(w.view, lambda s: self.cartState.emit(json.dumps({**s, "who": "agent"})))
        return w.agent_cart

    def _shown(self) -> cart.Cart | None:
        return self.window_.agent_cart if self.cart_who == "agent" else self.window_.cart

    @pyqtSlot(str)
    def cartShow(self, who: str) -> None:
        if c := self._shown():
            c.place(0, 0, 0, 0)
        self.cart_who = who

    @pyqtSlot(bool)
    def cartAnswer(self, yes: bool) -> None:       # you clicked: may this site be opened?
        if c := self.window_.agent_cart:
            c.answer(yes)

    @pyqtSlot(bool)
    def cartStop(self, on: bool) -> None:
        self.window_.drive.stop(on)

    @pyqtSlot(str)
    def cartOpen(self, text: str) -> None:
        self._cart().open(text)

    @pyqtSlot(str)
    def cartGo(self, what: str) -> None:
        if c := self._shown():
            c.go(what)

    @pyqtSlot(int, int, int, int)
    def cartPlace(self, x: int, y: int, w: int, h: int) -> None:
        if c := self._shown():
            z = self.window_.view.zoomFactor()
            c.place(*(round(v * z) for v in (x, y, w, h)))

    @pyqtSlot()
    def cartOut(self) -> None:                     # you clicked "Open in my own browser"
        if (c := self._shown()) and c.page.url().scheme() in ("http", "https"):
            QDesktopServices.openUrl(c.page.url())

    @pyqtSlot()
    def cartForget(self) -> None:
        self._cart().forget()

    # the agent in the conversation
    @pyqtSlot(str, result=str)
    def agentStart(self, text: str) -> str:
        o = json.loads(text)
        i = self._id()
        try:
            servers, mcp = self.prefs.get("mcp") or {}, None
            if servers and o["provider"] == "claude":
                mcp = CONFIG.with_name("mcp.json")
                self._store(mcp, {"mcpServers": servers})
            self.agents[i] = agent.start(o["provider"], o["model"], o["cwd"], lambda: self.prefs, lambda ev, i=i: self._agent(i, ev), plan=bool(o.get("plan")), mcp=mcp, resume=str(o.get("resume") or ""))
        except (OSError, providers.AskError) as e:
            return json.dumps({"error": str(e)})
        return json.dumps({"id": i})

    def _agent(self, i: int, ev: dict) -> None:       # called from the agent's thread
        if ev["t"] == "gone":
            self.agents.pop(i, None)
        try:
            self.agentEvent.emit(i, json.dumps(ev))
        except RuntimeError:
            pass

    @pyqtSlot(int, str, result=str)
    def agentSay(self, i: int, text: str) -> str:
        a, o = self.agents.get(i), json.loads(text)
        if not a:
            return "The agent has ended. Ask again to start a new one."
        ctx = o.get("context", {})
        try:
            prompt = o["question"] if o.get("bare") else providers.build_prompt([] if o.get("resume") else o.get("history", []), o["question"], ctx)
            fresh = providers.build_prompt(o.get("history", []), o["question"], ctx) if o.get("resume") else ""
        except providers.AskError as e:
            return str(e)
        a.cwd = ctx.get("root") or ctx.get("cwd") or a.cwd
        a.question = o["question"]
        a.say(prompt, fresh)
        return ""

    @pyqtSlot(int, str, str)
    def agentAnswer(self, i: int, req: str, text: str) -> None:
        if a := self.agents.get(i):
            a.answer(req, json.loads(text))

    @pyqtSlot(int, str, str)
    def agentSet(self, i: int, what: str, value: str) -> None:
        if a := self.agents.get(i):
            a.set_model(value) if what == "model" else a.set_plan(value == "on")

    @pyqtSlot(int)
    def agentStop(self, i: int) -> None:
        if a := self.agents.get(i):
            a.stop()

    @pyqtSlot(int)
    def agentClose(self, i: int) -> None:
        if a := self.agents.pop(i, None):
            a.close()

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
        if (what == "move" or what.startswith("size-") and not w.isMaximized()) and _x_on_wayland():
            self._drag = Drag(w, what[5:])
        elif what == "move" and h:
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

    @pyqtSlot()
    def restart(self) -> None:             # asks the usual questions first; if you cancel, nothing happens
        def go():
            self.again = True
            if not self.window_.close():
                self.again = False
        QTimer.singleShot(0, go)

    # clipboard
    @pyqtSlot(str)
    def copy(self, text: str) -> None:
        QApplication.clipboard().setText(text)

    @pyqtSlot(result=str)
    def paste(self) -> str:
        return QApplication.clipboard().text()


def _platform() -> list[str]:
    """On Wayland the window goes through X: there, opening the side cart stops the picture of the whole window (its view is a window
    of its own, and Qt waits for a frame that never comes). Without X, Qt takes Wayland after all."""
    on = not system.MAC and os.environ.get("WAYLAND_DISPLAY") and os.environ.get("DISPLAY") and not os.environ.get("QT_QPA_PLATFORM") and "-platform" not in sys.argv
    return ["-platform", "xcb;wayland"] if on else []


def _x_on_wayland() -> bool:
    return not system.MAC and QApplication.platformName() == "xcb" and bool(os.environ.get("WAYLAND_DISPLAY"))


class Drag(QObject):
    """Moves the window with the mouse, or its edges (n, se...), until you let go. GNOME ignores Qt's own way for an X window on Wayland."""
    def __init__(self, w, edges: str = ""):
        super().__init__(w)
        self.w, self.edges, self.at, self.was = w, edges, QCursor.pos(), w.geometry()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.timer.start(10)

    def step(self) -> None:
        if not QApplication.mouseButtons() & Qt.MouseButton.LeftButton:
            self.timer.stop()
            return self.deleteLater()
        w, r, now = self.w, self.was, QCursor.pos()
        d = now - self.at
        if self.edges:
            r, low = QRect(r), w.minimumSizeHint().expandedTo(w.minimumSize()).expandedTo(QSize(480, 320))
            if "e" in self.edges:
                r.setRight(max(r.right() + d.x(), r.left() + low.width() - 1))
            if "s" in self.edges:
                r.setBottom(max(r.bottom() + d.y(), r.top() + low.height() - 1))
            if "w" in self.edges:
                r.setLeft(min(r.left() + d.x(), r.right() - low.width() + 1))
            if "n" in self.edges:
                r.setTop(min(r.top() + d.y(), r.bottom() - low.height() + 1))
            return w.setGeometry(r) if r != w.geometry() else None
        if w.isMaximized():
            if d.manhattanLength() < 12:
                return
            part = (self.at.x() - r.x()) / max(1, r.width())        # it gets its own size back, still under the mouse
            size = w.normalGeometry().size()
            w.showNormal()
            self.was = QRect(QPoint(round(self.at.x() - size.width() * part), r.y()), size)
            return
        if (to := r.topLeft() + d) != w.pos():
            w.move(to)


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
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)      # the page paints the background, as see-through as you set it
        self.setWindowTitle(NAME)
        self.resize(1100, 720)
        self.cart: cart.Cart | None = None
        self.agent_cart: drive.AgentCart | None = None
        self.view = QWebEngineView(self)
        self.page = Page(self.view)
        self.view.setPage(self.page)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        s = self.page.settings()
        s.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        soul.setup(CONFIG.parent)
        self.bridge = Bridge(self)
        self.drive = drive.Drive(self.bridge.agent_cart, lambda: self.bridge.prefs, self.bridge.cartWanted.emit, self)
        self.page.setBackgroundColor(QColor(0, 0, 0, 0))
        try:
            w, h, big = self.bridge.state().get("window") or (1100, 720, False)
            self.resize(max(480, int(w)), max(320, int(h)))
            if big:
                self.setWindowState(Qt.WindowState.WindowMaximized)
        except (TypeError, ValueError):
            pass
        if not self.bridge.prefs.get("frame"):
            self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.channel = QWebChannel(self.page)
        self.channel.registerObject("bridge", self.bridge)
        self.page.setWebChannel(self.channel)
        self.setCentralWidget(self.view)
        self.view.load(QUrl.fromLocalFile(str(HERE / "web" / "index.html")))
        self.view.setFocus()

    def dispose(self) -> None:
        self.drive.close()
        carts, self.cart, self.agent_cart = (self.cart, self.agent_cart), None, None      # first: while they go, the page can still ask for them
        for c in carts:
            if c:
                c.dispose()
        soul.close()
        sip.delete(self.page)    # the page has to go before Qt's browser profile, or quitting crashes

    def ask_close(self, text: str) -> bool:
        b = QMessageBox.StandardButton
        return QMessageBox.question(self, NAME, text, b.Close | b.Cancel, b.Cancel) == b.Close

    def closeEvent(self, e):
        n = sum(s.busy() for s in self.bridge.tabs.values())
        if n and self.bridge.prefs.get("warnClose", True) and not self.ask_close(f"{n} tab{'s are' if n > 1 else ' is'} still running something. Close anyway?"):
            return e.ignore()
        if self.bridge.edited and not self.ask_close("Something you typed in a file or note isn't saved yet. Close anyway?"):
            return e.ignore()
        self.bridge.keep(window=[self.width(), self.height(), self.isMaximized()])
        self.bridge.closing = True
        github.login_stop()
        for a in list(self.bridge.asks.values()):
            a.stop()
        for a in list(self.bridge.agents.values()):
            a.close()
        for t in list(self.bridge.tabs.values()):
            t.close()
        e.accept()


class Trial:
    """--check: does this version start? An update has to pass this before it is used. The words "started fine" are what the older version looks for."""
    def __init__(self, w, app):
        self.w, self.app, self.end = w, app, time.monotonic() + 60
        self.bad = []
        Page.javaScriptConsoleMessage = lambda page, level, message, line, source: self.bad.append(f"{message} ({os.path.basename(source)}:{line})")
        self.timer = QTimer()
        self.timer.timeout.connect(self.look)
        self.timer.start(150)

    def look(self):
        if self.bad or time.monotonic() > self.end:
            print("\n".join(self.bad) or "The window never became ready.", file=sys.stderr)
            self.app.exit(1)
        else:
            self.w.page.runJavaScript("typeof cur !== 'undefined' && !!cur && cur.state === 'prompt'", self.ready)

    def ready(self, yes):
        if yes and not self.bad:
            print("started fine", flush=True)
            self.timer.stop()
            for t in list(self.w.bridge.tabs.values()):
                t.close()
            self.app.exit(0)


def main() -> int:
    if os.geteuid() == 0:
        print("Don't run this with sudo: start it as yourself.")
        return 1
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    system.login_environment()
    if "--check" in sys.argv:
        system.no_dock_icon()
    app = QApplication(sys.argv + _platform())
    app.setApplicationName(NAME)
    app.setDesktopFileName("claude-terminal")     # Wayland finds the icon through the apps menu entry (run.sh --add-to-menu)
    app.setWindowIcon(QIcon(str(HERE / "icon.svg")))
    updates.running()
    w = Window()
    w.show()
    trial = Trial(w, app) if "--check" in sys.argv else None
    code = app.exec()
    w.dispose()
    if w.bridge.again and not trial:
        subprocess.Popen(updates.restart_command(), stdin=subprocess.DEVNULL, cwd=Path.home(), start_new_session=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
