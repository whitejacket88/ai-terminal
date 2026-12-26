"""The side cart: a browser beside the terminal, for web apps that a server on this computer (or elsewhere) runs."""
import http.server, json, socket, threading, time
import pytest
import cart

PAGE = b"<title>My shop</title><h1>Hello</h1><a id=a href='/two'>two</a><a id=b target=_blank href='/two'>new</a><a id=f href='file:///etc/hosts'>file</a><input id=i autofocus>"


@pytest.fixture
def site():
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(PAGE if self.path == "/" else b"<title>Second</title>two")
        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://localhost:{s.server_port}"; s.shutdown(); s.server_close()


@pytest.mark.parametrize("typed,to", [("3000", "http://localhost:3000"), (":3000/a", "http://localhost:3000/a"), ("localhost:5173", "http://localhost:5173"), ("127.0.0.1:80/x?y=1", "http://127.0.0.1:80/x?y=1"), ("http://0.0.0.0:8000/", "http://localhost:8000/"), ("192.168.1.5:3000", "http://192.168.1.5:3000"),
    ("example.com", "https://example.com"), ("https://example.com/a", "https://example.com/a"), ("nas.local", "http://nas.local"),
    ("file:///etc/passwd", ""), ("javascript:alert(1)", ""), ("data:text/html,x", ""), ("chrome://gpu", ""), ("what is this", ""), ("", ""), ("http://", ""), ("99999999", "")])
def test_what_you_type_becomes_an_address(typed, to): assert cart.address(typed) == to


def web(ui, code):
    got = []; ui.win.cart.page.runJavaScript(code, got.append); end = time.time() + 5
    while not got and time.time() < end: ui.js("return 1")
    assert got, "no answer from the website"; return got[0]
def click(ui, i): ui.win.cart.page.runJavaScript(f"document.getElementById('{i}').click()")          # it may leave the page, and then never answers
def visit(ui, url): ui.js("if (right!=='cart') toggleRight('cart')"); ui.js(f"bridge.cartOpen({json.dumps(url)})"); ui.until("cartNow.title==='My shop' && !cartNow.loading")


def test_nothing_is_started_until_you_open_it(ui): assert ui.win.cart is None

def test_it_shows_a_local_web_app_next_to_the_terminal(ui, site):
    ui.js("toggleRight('cart')"); ui.until("$('cartat')"); ui.js(f"$('cartat').value={json.dumps(site[7:])}; $('cartat').onkeydown(new KeyboardEvent('keydown',{{key:'Enter'}}))")
    ui.until("cartNow.title==='My shop' && !cartNow.loading"); v = ui.win.cart.view; assert v.isVisible() and web(ui, "document.querySelector('h1').textContent") == "Hello"
    r = ui.js("const r=$('hole').getBoundingClientRect(); return [r.x,r.y,r.width,r.height].map(Math.round)"); g = v.geometry(); assert all(abs(a - b) <= 1 for a, b in zip(r, (g.x(), g.y(), g.width(), g.height()))) and g.width() > 200
    assert ui.js("return $('cartat').value").rstrip("/") == site and ui.do("echo still here")[2] == "still here"

def test_a_website_cannot_reach_the_terminal(ui, site):
    visit(ui, site); assert web(ui, "[typeof qt, typeof bridge, typeof QWebChannel].join()") == "undefined,undefined,undefined"
    assert ui.win.cart.page.webChannel() is None and ui.win.cart.page.profile() is not ui.win.page.profile() and ui.win.page.url().isLocalFile()

def test_a_website_never_takes_the_keyboard_from_the_terminal(ui, site):
    ui.js("$('ask').focus()"); visit(ui, site); web(ui, "document.getElementById('i').focus()"); assert not ui.win.cart.view.hasFocus() and ui.js("return document.activeElement.id") == "ask"

def test_links_stay_in_the_panel_and_files_are_refused(ui, site):
    visit(ui, site); click(ui, 'f'); [ui.js('return 1') for _ in range(30)]; assert ui.js("return cartNow.url").startswith(site)
    click(ui, 'b'); ui.until("cartNow.title==='Second' && cartNow.back"); ui.js("bridge.cartGo('back')"); ui.until("cartNow.title==='My shop' && cartNow.forward")

def test_a_server_that_is_not_running_says_so(ui):
    with socket.socket() as x: x.bind(("127.0.0.1", 0)); port = x.getsockname()[1]
    ui.js(f"toggleRight('cart'); bridge.cartOpen('localhost:{port}')"); ui.until("cartNow.error && $('cartnews').textContent.includes('running')")

def test_a_wrong_address_is_explained(ui): ui.js("toggleRight('cart'); bridge.cartOpen('file:///etc/passwd')"); ui.until("cartNow.error.includes('address')")

def test_menus_and_settings_are_never_hidden_behind_it(ui, site):
    visit(ui, site); v = ui.win.cart.view; seen = lambda want: [ui.js("return 1") for _ in range(20)] and v.isVisible() == want
    ui.js("openPalette()"); assert seen(False); ui.js("closePalette()"); assert seen(True)
    ui.js("under($('me'), meMenu(), true)"); assert seen(False); ui.js("closePopup()"); assert seen(True)
    ui.js("openSettings()"); assert seen(False); ui.js("closeSettings()"); assert seen(True)
    ui.js("toggleRight('changes')"); assert seen(False); ui.js("toggleRight('cart')"); assert seen(True) and ui.js("return cartNow.title") == "My shop"

def test_an_address_printed_by_a_server_is_offered(ui, site):
    ui.do(f"printf '  Local: http://localhost:\\033[1m{site.rsplit(':', 1)[1]}\\033[22m/\\n  Docs: https://example.com/\\n'"); ui.until("servers.size===1"); assert ui.js("return [...servers]") == [site + "/"]
    assert ui.win.cart is None                                            # only offered
    ui.js("toggleRight('cart')"); ui.until("document.querySelector('#view .server')"); ui.js("document.querySelector('#view .server').click()"); ui.until("cartNow.title==='My shop'")

def test_the_system_draws_it_on_top_of_the_terminal(ui, site):
    """Otherwise the see-through terminal is drawn over it. Only window_check.py can look at the real pixels."""
    from PyQt6.QtCore import Qt
    visit(ui, site); assert ui.win.cart.view.testAttribute(Qt.WidgetAttribute.WA_NativeWindow)

def test_the_whole_divider_can_be_grabbed(ui, site):
    visit(ui, site); x = round(ui.js("return $('viewbar').getBoundingClientRect().x")); from PyQt6.QtCore import QPoint
    for d in (-3, 0, 3): assert ui.js(f"return document.elementFromPoint({x + d},300).id") == "viewbar" and not ui.win.cart.view.geometry().contains(QPoint(x + d, 300)), d

def test_dragging_moves_the_site_and_resizes_it_once_at_the_end(ui, site):
    visit(ui, site); v = ui.win.cart.view; w0 = v.width(); sizes = []; place = ui.win.cart.place
    ui.win.cart.place = lambda *a: (sizes.append(a[2]), place(*a))
    ui.js("const b=$('viewbar'), x=b.getBoundingClientRect().x, go=(t,d,n)=>dispatchEvent(new MouseEvent(t,{clientX:x+d,clientY:300,buttons:n,bubbles:true})); window.go=go; b.dispatchEvent(new MouseEvent('mousedown',{clientX:x,clientY:300,buttons:1,bubbles:true}))")
    for d in range(-10, -101, -10): ui.js(f"go('mousemove',{d},1)")
    left = v.x(); assert set(sizes) == {w0}, sizes
    ui.js("go('mouseup',-100,0)"); [ui.js("return 1") for _ in range(20)]
    r = ui.js("const r=$('hole').getBoundingClientRect(); return [r.x,r.width]"); assert abs(v.x() - r[0]) <= 1 and abs(v.width() - r[1]) <= 1 and v.width() > w0 + 90 and abs(left - v.x()) <= 1

def test_a_pause_in_the_drag_already_shows_the_new_size(ui, site):
    visit(ui, site); v = ui.win.cart.view; w0 = v.width()
    ui.js("const b=$('viewbar'), x=b.getBoundingClientRect().x; b.dispatchEvent(new MouseEvent('mousedown',{clientX:x,clientY:300,buttons:1,bubbles:true})); dispatchEvent(new MouseEvent('mousemove',{clientX:x-80,clientY:300,buttons:1,bubbles:true}))")
    end = time.time() + 1
    while time.time() < end and v.width() < w0 + 70: ui.js("return 1")
    assert v.width() >= w0 + 70; ui.js("dispatchEvent(new MouseEvent('mouseup',{bubbles:true}))")
