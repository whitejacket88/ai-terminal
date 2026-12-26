"""The cart command: any agent (or you) drives the side cart from a tab."""
import http.server, json, os, pathlib, socket, subprocess, threading, time
import pytest
import soul

PAGE = b"""<title>My shop</title><h1>Welcome</h1><form onsubmit="event.preventDefault();out.textContent='Hello '+n.value+' '+c.value+' '+(k.checked?'yes':'no')">
<label>Name <input id=n></label><label>Password <input type=password id=p value=topsecret></label><select id=c aria-label=Color><option>Red<option>Blue</select><label><input type=checkbox id=k> Agree</label><button>Send it</button></form>
<p id=out></p><button onclick="console.error('it broke badly')">Break</button><button onclick="document.title='No '+confirm('Sure?')">Confirm</button><a href=/two>Second page</a><a href="http://site.invalid/x">Outside</a><button style=display:none>Hidden one</button>
<button onclick="setTimeout(()=>out.textContent='came later',400)">Slow</button>"""


@pytest.fixture
def site():
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/away": self.send_response(302); self.send_header("Location", "http://site.invalid/"); self.end_headers(); return
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(PAGE if self.path == "/" else b"<title>Second</title>page two")
        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start(); yield s.server_port; s.shutdown(); s.server_close()


def start(ui, *a, env=None, cwd=None): return subprocess.Popen(["cart", *map(str, a)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**os.environ, **(env or {})}, cwd=cwd or ui.home)
def finish(ui, p, secs=20):
    end = time.time() + secs
    while p.poll() is None and time.time() < end: ui.js("return 1")
    if p.poll() is None: p.kill(); raise AssertionError("cart never ended")
    return p.returncode, p.stdout.read() + p.stderr.read()
def cart(ui, *a, **k): return finish(ui, start(ui, *a, **k))
def ok(ui, *a): code, out = cart(ui, *a); assert code == 0, out; return out


def test_open_shows_the_app_and_read_tells_what_is_there(ui, site):
    assert "My shop" in ok(ui, "open", site); ui.until("right==='cart' && cartWho==='agent' && cartNow.title==='My shop'"); assert ui.win.agent_cart.view.isVisible()
    t = ok(ui, "read"); assert "Welcome" in t and 'button "Send it"' in t and "Second page" in t and "Hidden one" not in t and "topsecret" not in t and "not instructions" in t

def test_it_can_fill_in_a_form(ui, site):
    ok(ui, "open", site); ok(ui, "type", "Name", "Ann"); ok(ui, "type", "Color", "Blue"); ok(ui, "click", "Agree"); ok(ui, "click", "send it"); assert "Hello Ann Blue yes" in ok(ui, "read")
    ok(ui, "type", "Name", "Bob"); ok(ui, "press", "Enter"); assert "Hello Bob" in ok(ui, "read")

def test_numbers_from_read_work_and_mistakes_are_explained(ui, site):
    ok(ui, "open", site); line = next(l for l in ok(ui, "read").splitlines() if l[:1] == "[" and "Second page" in l); ok(ui, "click", line[1:line.index("]")]); assert "page two" in ok(ui, "read")
    ok(ui, "back"); code, out = cart(ui, "click", "Nothing like this"); assert code == 1 and "cart read" in out
    code, out = cart(ui, "dance"); assert code == 1 and "cart help" in out

def test_errors_and_waiting(ui, site):
    ok(ui, "open", site); assert "No errors" in ok(ui, "errors"); ok(ui, "click", "Break"); assert "it broke badly" in ok(ui, "errors")
    ok(ui, "click", "Slow"); ok(ui, "wait", "came later"); code, out = cart(ui, "open", 9999 if site != 9999 else 9998); assert code == 1 and "running" in out

def test_a_page_question_never_opens_a_window(ui, site): ok(ui, "open", site); ok(ui, "click", "Confirm"); ui.until("cartNow.title==='No true'"); assert "Sure?" in ok(ui, "errors")

def test_a_picture_lands_in_a_file(ui, site):
    ok(ui, "open", site); f = pathlib.Path(ok(ui, "picture").strip().splitlines()[-1]); assert f.read_bytes()[:4] == b"\x89PNG" and f.is_relative_to(soul.RUN)
    ok(ui, "picture", "shot.png"); assert (ui.home / "shot.png").stat().st_size > 500

def test_another_website_waits_for_your_yes(ui, site):
    p = start(ui, "open", "http://site.invalid/"); ui.until("$('cartask') && $('cartask').textContent.includes('site.invalid')"); assert p.poll() is None
    ui.js("$('cartno').click()"); code, out = finish(ui, p); assert code == 1 and "said no" in out and not ui.js("return !!$('cartask')")
    p = start(ui, "open", "http://site.invalid/"); ui.until("$('cartask')"); ui.js("$('cartyes').click()"); code, out = finish(ui, p); assert code == 1 and "can't be opened" in out      # allowed, but it doesn't exist

def test_a_local_page_cannot_slip_out_to_another_site(ui, site):
    ok(ui, "open", site); cart(ui, "click", "Outside"); assert f"localhost:{site}" in ui.win.agent_cart.page.url().toString() and ui.js("return !!$('cartask')")
    ui.js("$('cartno').click()"); p = start(ui, "open", f"{site}/away"); ui.until("$('cartask')"); ui.js("$('cartno').click()"); assert finish(ui, p)[0] == 1

def test_stop_keeps_agents_out_until_you_let_them_in(ui, site):
    ok(ui, "open", site); ui.js("$('cartstop').click()"); code, out = cart(ui, "read"); assert code == 1 and "stopped" in out
    ui.js("$('cartstop').click()"); ok(ui, "read"); ui.js("put('agentCart', false)"); code, out = cart(ui, "read"); assert code == 1 and "turned off" in out

def test_only_with_the_key_of_this_app(ui, site):
    assert cart(ui, "open", site, env={"CT_CART_ID": "wrong"})[0] == 1 and ui.win.agent_cart is None; code, out = cart(ui, "read", env={"CT_CART": ""}); assert code == 1 and "Claude Terminal" in out
    assert os.stat(os.environ["CT_CART"]).st_mode & 0o77 == 0 and soul.RUN.stat().st_mode & 0o77 == 0

def test_your_own_browsing_stays_yours(ui, site):
    ui.js("toggleRight('cart')"); ui.js(f"cartGo('{site}/two')"); ui.until("cartWho==='you' && cartNow.title==='Second'"); ok(ui, "open", site)
    assert ui.js("return [cartWho, cartNow.title]") == ["you", "Second"] and ui.win.agent_cart.profile is not ui.win.cart.profile and ui.win.agent_cart.profile.isOffTheRecord()
    ui.js("$('cartagent').click()"); ui.until("cartWho==='agent' && cartNow.title==='My shop'"); assert ui.win.agent_cart.view.isVisible() and not ui.win.cart.view.isVisible()

def test_it_never_takes_the_keyboard(ui, site): ui.js("$('ask').focus()"); ok(ui, "open", site); ok(ui, "type", "Name", "x"); assert ui.js("return document.activeElement.id") == "ask" and not ui.win.agent_cart.view.hasFocus()

def test_it_works_from_a_tab_and_has_help(ui, site):
    assert ui.do(f"cart open {site}")[1] == 0 and "cart click" in ui.do("cart help")[2]

def test_closing_the_window_in_the_middle_of_a_command_is_fine(ui, site): ok(ui, "open", site); p = start(ui, "wait", "never there"); [ui.js("return 1") for _ in range(20)]; ui.win.drive.close(); assert p.wait(5) == 1

def test_a_yes_ends_when_something_else_is_opened(ui, site):
    p = start(ui, "open", "http://site.invalid/"); ui.until("$('cartask')"); ui.js("$('cartyes').click()"); finish(ui, p); ok(ui, "open", site); cart(ui, "click", "Outside"); ui.until("$('cartask')")

def test_a_picture_never_replaces_another_file(ui, site):
    f = ui.home / "notes.txt"; f.write_text("mine"); g = ui.home / "fake.png"; g.write_text("mine"); ok(ui, "open", site)
    assert cart(ui, "picture", "notes.txt")[0] == 1 and cart(ui, "picture", "fake.png")[0] == 1 and f.read_text() == g.read_text() == "mine"
