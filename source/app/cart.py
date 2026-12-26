"""The side cart: a browser beside the terminal, for web apps that run on a server.

It is a view of its own with its own cookies. It has no connection to the bridge, so a website can never reach the shell,
and it only opens http and https. Nothing of it exists until you open it.
"""
from __future__ import annotations

import ipaddress
import os
import re
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

from PyQt6 import sip
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtWebEngineCore import QWebEngineLoadingInfo, QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView

import system


def _near(host: str) -> bool:
    """On this computer or in your own network: usually without https."""
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return host == "localhost" or host.endswith((".localhost", ".local"))


def local(host: str) -> bool:
    """An app on this computer."""
    return host in ("localhost", "127.0.0.1", "::1") or host.endswith(".localhost")


def address(text: str) -> str:
    """What you typed as a full address, or '' if it isn't one."""
    text = text.strip()
    if m := re.fullmatch(r":?(\d{1,5})(/\S*)?", text):
        text = f"http://localhost:{m[1]}{m[2] or ''}"
    if not text or re.search(r"\s", text):
        return ""
    if not re.match(r"[a-z][a-z0-9+.-]*://", text, re.I):
        if re.match(r"(?!localhost:)[a-z][a-z0-9+-]*:(?!\d)", text, re.I):       # javascript:, data:, mailto:
            return ""
        text = "//" + text
    try:
        u = urlsplit(text)
        host, port = u.hostname or "", u.port
    except ValueError:
        return ""
    if not host or u.scheme not in ("", "http", "https") or port == 0 or not ("." in host or ":" in host or host == "localhost" or u.scheme):
        return ""
    if not u.scheme:
        text = ("http:" if _near(host) else "https:") + text
    return re.sub(r"^(https?://)0\.0\.0\.0(?=[:/]|$)", r"\1localhost", text)


class Page(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, main):
        return url.scheme() in ("http", "https") or url.toString() == "about:blank" or not main and url.scheme() in ("about", "blob", "data")

    def javaScriptConsoleMessage(self, level, message, line, source):
        pass


class Cart:
    PAGE = Page

    def __init__(self, parent, on_state: Callable[[dict], None], name: str | None = "side-cart"):
        """name: where its cookies are kept. None: nowhere, they are forgotten when the app closes."""
        self.say, self.error, self.loading = on_state, "", False
        self.profile = QWebEngineProfile(name, parent) if name else QWebEngineProfile(parent)
        if name:
            self.profile.setPersistentStoragePath(str(Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "claude-terminal" / "browser"))
        self.view = QWebEngineView(parent)
        # The terminal is see-through, and Qt draws see-through pages above all others, this one too. As a window of the system's own
        # inside ours, the system puts it on top. (Qt's flag for that layer is lost at every page load.)
        self.view.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors)
        self.view.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.view.hide()
        p = self.page = self.PAGE(self.profile, self.view)
        s, a = p.settings(), QWebEngineSettings.WebAttribute
        s.setAttribute(a.FocusOnNavigationEnabled, False)       # what you type in the terminal never lands in a website
        s.setAttribute(a.ErrorPageEnabled, False)
        s.setAttribute(a.LocalContentCanAccessFileUrls, False)
        self.view.setPage(p)
        p.newWindowRequested.connect(lambda r: self.view.load(r.requestedUrl()) if r.requestedUrl().scheme() in ("http", "https") else None)    # a link that wants a new window opens here
        p.loadingChanged.connect(self._loading)
        p.titleChanged.connect(lambda _: self.tell())
        p.urlChanged.connect(lambda _: self.tell())
        p.certificateError.connect(self._certificate)
        p.permissionRequested.connect(lambda r: r.deny())       # camera, microphone, place, notifications
        p.renderProcessTerminated.connect(lambda *_: self.tell("This page crashed. Load it again."))

    def _certificate(self, e) -> None:      # a test server on this computer often signs its own
        e.acceptCertificate() if local(e.url().host()) else e.rejectCertificate()

    def _loading(self, info) -> None:
        S = QWebEngineLoadingInfo.LoadStatus
        self.loading = info.status() == S.LoadStartedStatus
        error = ""
        if info.status() == S.LoadFailedStatus and info.errorDomain() != QWebEngineLoadingInfo.ErrorDomain.HttpStatusCodeDomain and info.errorCode() != -3:      # -3: stopped, or refused by us
            u = info.url()
            at = u.host() + (f":{u.port()}" if u.port() > 0 else "")
            error = f"Nothing is running at {at}. Start the server, then load again." if info.errorCode() == -102 else f"{at} can't be opened ({info.errorString() or info.errorCode()})."
        self.tell(error)

    def tell(self, error: str = "") -> None:
        h, u = self.page.history(), self.page.url().toString()
        self.say({"url": "" if u == "about:blank" else u, "title": self.page.title(), "loading": self.loading, "back": h.canGoBack(), "forward": h.canGoForward(), "error": error, **self.more()})

    def more(self) -> dict:
        return {}

    def open(self, text: str) -> None:
        url = address(text)
        if not url:
            return self.tell("That isn't a web address. Try localhost:3000 or example.com.")
        self.view.load(QUrl(url))

    def go(self, what: str) -> None:
        {"back": self.view.back, "forward": self.view.forward, "reload": self.view.reload, "stop": self.view.stop}.get(what, lambda: None)()

    def place(self, x: int, y: int, w: int, h: int) -> None:
        """Where the page has left room for it. No room: hidden, but it keeps running."""
        if w < 1 or h < 1:
            return self.view.hide()
        self.view.setGeometry(x, y, w, h)
        self.view.show()
        self.view.raise_()

    def forget(self) -> None:
        self.profile.cookieStore().deleteAllCookies()
        self.profile.clearHttpCache()
        self.page.runJavaScript("try { localStorage.clear(); sessionStorage.clear(); } catch {}")
        self.page.history().clear()
        self.tell()

    def dispose(self) -> None:
        self.page.blockSignals(True)
        if system.MAC:
            sip.delete(self.page)           # before its profile
        sip.delete(self.view)               # on Linux it takes its page along: a view that lost its page first crashes there
        sip.delete(self.profile)
