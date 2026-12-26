"""macOS, by hand: opens a real window for a few seconds and looks at its pixels, because the other tests can't see what is drawn over what.
Captures only its own window. .venv/bin/python tests/window_check.py [address]"""
import ctypes, http.server, os, pathlib, subprocess, sys, tempfile, threading, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "app"))
d = tempfile.TemporaryDirectory(); os.environ["XDG_CONFIG_HOME"] = os.environ["XDG_DATA_HOME"] = d.name
import system; system.no_dock_icon()
import main
from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(b"plain" if self.path == "/plain" else b"<body style='background:#00ff00' onclick=\"document.body.style.background='#0000ff'\">")
    def log_message(self, *a): pass

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
app = QApplication(["x"]); w = main.Window(); w.resize(1000, 620); w.show()
def wait(s):
    end = time.time() + s
    while time.time() < end: app.processEvents(); time.sleep(.005)
def js(code): w.page.runJavaScript(code); wait(.6)
objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib"); objc.sel_registerName.restype = ctypes.c_void_p; objc.sel_registerName.argtypes = [ctypes.c_char_p]
def send(o, name, kind=ctypes.c_void_p): return ctypes.CFUNCTYPE(kind, ctypes.c_void_p, ctypes.c_void_p)(("objc_msgSend", objc))(o, objc.sel_registerName(name))
def color(name):
    f = f"{d.name}/{name}.png"; n = send(send(int(w.winId()), b"window"), b"windowNumber", ctypes.c_long); subprocess.run(["screencapture", "-x", "-o", "-l", str(n), f], check=True)
    i = QImage(f); k = i.width() / w.width(); return i.pixelColor(int(850 * k), int(400 * k)).name()
bad = []
def expect(what, got, ok):
    print("ok  " if ok else "BAD ", what, got); ok or bad.append(what)
green = lambda c: c[3:5] > "e0" and c[1:3] < "80" and c[5:] < "80"; blue = lambda c: c[5:] > "e0" and c[1:3] < "80"
wait(2.5); js(f"toggleRight('cart'); cartGo('{srv.server_port}')"); wait(1); c = color("site"); expect("the website is visible", c, green(c))
js("openPalette()"); c = color("palette"); expect("the palette covers it", c, not green(c)); js("closePalette()"); c = color("back"); expect("and it comes back", c, green(c))
q = w.cart.view.focusProxy() or w.cart.view; QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=QPoint(100, 100)); wait(.6); c = color("click"); expect("a click reaches it", c, blue(c))
js(f"cartGo('{srv.server_port}/plain')"); wait(1); c = color("plain"); expect("a page without a color is white", c, c == "#ffffff")
if len(sys.argv) > 1: js(f"cartGo('{sys.argv[1]}')"); wait(4); c = color("asked"); expect("another website replaces it: " + w.cart.page.title(), c, c not in ("#ffffff", "#000000")); subprocess.run(["cp", f"{d.name}/asked.png", os.environ.get("OUT", d.name)])
w.bridge.prefs["warnClose"] = False
for t in list(w.bridge.tabs.values()): t.close()
w.close(); w.dispose(); srv.shutdown(); sys.exit(bool(bad))
