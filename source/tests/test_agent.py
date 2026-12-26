"""The agent in the conversation, its permission rules, the settings page and the header menus."""
import json, time
import pytest
import agent

use_agent = pytest.mark.agent
S = lambda: {"commands": set(), "tools": set(), "edits": False}


def test_permission_rules(tmp_path):
    (tmp_path / "out").symlink_to("/etc")
    d = lambda name, given, prefs=None, s=None: agent.decide(name, given, prefs or {}, str(tmp_path), s or S())
    sh = lambda c, **p: d("Bash", {"command": c}, p)
    assert sh("make") == "ask" and sh("make", agentCommands="allow") == "allow"
    for c in ("rm -rf x", "sudo ls", "cd a && rm x", "/bin/rm x", "git  push origin", "a; sudo b", "xargs rm", "$(rm x)"): assert sh(c, agentCommands="allow") == "ask", c
    for c in ("npm test", "cat form.txt", "echo farm"): assert sh(c, agentCommands="allow") == "allow", c
    ok = {"allowCommands": ["git status", "npm test*"]}
    assert sh("git status", **ok) == "allow" and sh("npm test -- a", **ok) == "allow"
    for c in ("git status --x", "npm test; ls", "npm test && ls", "npm test > /etc/x", "npm test $(ls)", "npm test\nls", "npm test `ls`", "npm test | sh"): assert sh(c, **ok) == "ask", c
    e = lambda p, **k: d("Edit", {"file_path": p}, {"agentEdits": "allow", **k})
    assert e("a.txt") == "allow" and e("sub/b.txt") == "allow" and e(str(tmp_path / "c")) == "allow"
    for p in ("../x", "/etc/passwd", ".bashrc", "sub/.git/config", "out/passwd", "~/.ssh/config", ""): assert e(p) == "ask", p
    assert d("Edit", {"file_path": "a.txt"}) == "ask" and d("WebFetch", {}) == "ask" and d("mcp__x__y", {}) == "ask"
    s = S(); s["tools"].add("ExitPlanMode"); assert d("ExitPlanMode", {}, None, s) == "ask"


@use_agent
def test_agent_asks_runs_and_remembers(ui):
    ui.put("how do i say hello here"); assert ui.js("return $('mode').textContent") == "Agent"
    ui.key("Enter"); ui.until("cur.pending")
    assert ui.js("return [cur.pending.code.textContent, cur.head.dataset.dot, cur.feed.querySelectorAll('img').length, !!cur.feed.querySelector('.say strong')]") == ["echo from-agent", "needs", 0, True]
    ui.put(""); ui.key("Enter"); assert ui.js("return !!cur.pending")                     # plain Enter is never a yes
    assert ui.do("echo mine")[2] == "mine" and ui.js("return !!cur.pending")              # the terminal still works meanwhile
    ui.js("[...cur.pending.el.querySelectorAll('button')].find(b=>b.textContent==='Edit').click(); cur.pending.edit.value='echo changed'")
    ui.js("[...cur.pending.el.querySelectorAll('button')].find(b=>b.textContent==='Always run this one').click()")
    ui.until("!cur.ask"); assert "Result: changed" in ui.js("return cur.answer.text")
    assert ui.js("return cur.answer.el.querySelector('[data-insert]') && cur.answer.el.querySelector('.tool').className") == "tool ok"
    a = (ui.home / "args").read_text(); assert "--permission-mode manual" in a and "--permission-prompt-tool stdio" in a and "--strict-mcp-config" in a and "dangerously" not in a
    ui.put("# again"); ui.key("Enter"); ui.until("cur.pending"); ui.key("Enter", ctrlKey=True); ui.until("!cur.ask"); assert "from-agent" in ui.js("return cur.answer.text")
    said = (ui.home / "bin/fake_agent.said").read_text(); assert said.count("Folder:") == 2 and "Earlier question" not in said   # one program, it remembers by itself
    ui.put("# third"); ui.key("Enter"); ui.until("cur.pending"); ui.put("just tell me about it"); ui.key("Enter"); ui.until("!cur.ask")
    assert "just tell me about it" in ui.js("return cur.answer.text") and ui.js("return [...cur.answer.tools.values()][0].state") == "no"


@use_agent
def test_agent_edits_stop_plan_and_new(ui):
    ui.put("# edit it"); ui.key("Enter"); ui.until("cur.pending")
    assert ui.js("return [...cur.pending.el.querySelectorAll('.diff span')].map(s=>s.textContent.trim())") == ["one", "- two", "+ 2"]
    ui.key("Escape"); ui.until("!cur.ask"); assert "said no" in ui.js("return cur.answer.text")
    ui.put("# wait"); ui.key("Enter"); ui.until("cur.pending"); ui.key("c", ctrlKey=True); ui.until("!cur.ask"); assert "Stopped" in ui.js("return cur.answer.el.textContent")
    ui.put("/plan"); ui.key("Escape"); ui.key("Enter"); assert ui.js("return $('agent').textContent") == "Plan only"
    time.sleep(.2); assert '"mode": "plan"' in (ui.home / "bin/fake_agent.ctl").read_text()
    p = ui.win.bridge.agents[ui.js("return cur.ag.id")].proc
    ui.put("/new"); ui.key("Escape"); ui.key("Enter"); ui.until("!cur.ag && !cur.plan"); p.wait(5)
    ui.put("# more"); ui.key("Enter"); ui.until("cur.pending"); p = ui.win.bridge.agents[ui.js("return cur.ag.id")].proc
    ui.js("openTab()"); ui.until("tabs.size===2 && cur.state==='prompt'")
    assert ui.js("return heads()[0].dataset.dot") == "needs"; ui.js("closeTab([...tabs.values()][0])"); ui.until("tabs.size===1"); p.wait(5)   # nothing left running


def test_settings_page(ui):
    ui.key(",", ctrlKey=True); assert ui.js("return [setOpen, getComputedStyle($('settings')).display, heads().length]") == [True, "flex", 2]
    for page in ui.js("return PAGES.map(p=>p[0])"):
        ui.js(f"openSettings('{page}')"); assert ui.js("return $('setrows').querySelectorAll('.row').length") > 0, page
    ui.js("openSettings('look'); document.querySelectorAll('.themes button')[6].click()")
    assert ui.js("return [prefs.theme, getComputedStyle(document.body,'::before').backgroundColor, cur.term.options.theme.background]") == ["paper", "rgb(251, 250, 246)", "#fbfaf600"]
    ui.js("$('setq').value='bell'; $('setq').oninput(); document.querySelector('#setrows .switch').click()")
    saved = json.loads((ui.home / "cfg/settings.json").read_text()); assert saved["theme"] == "paper" and saved["bell"] is True
    assert (ui.home / "cfg/settings.json").stat().st_mode & 0o77 == 0
    ui.js("$('setq').value=''; put('fontSize',18); put('vertical',true); put('inputAt','bottom'); put('font','DejaVu Sans Mono'); put('cursor','bar'); put('promptWho',false)")
    ui.js("closeSettings()"); assert ui.js("return [setOpen, heads().length, cur.term.options.fontSize, cur.term.options.cursorStyle]") == [False, 1, 18, "bar"]
    assert ui.do("echo ok")[2] == "ok"; time.sleep(.2)
    assert ui.js("return innerHeight - document.querySelector('footer').getBoundingClientRect().bottom") < 2
    assert ui.js("return [$('tabs').getBoundingClientRect().height > 300, $('prompt').textContent.includes('@')]") == [True, False]


def test_shortcuts_can_be_changed(ui):
    press = lambda k, **m: ui.js(f"(document.querySelector('.rec')||$('ask')).dispatchEvent(new KeyboardEvent('keydown',{{key:{json.dumps(k)},bubbles:true,cancelable:true,...{json.dumps(m)}}}))")
    ui.js("openSettings('keys'); document.querySelector('.key').click()"); press("x"); assert ui.js("return keyOf('newTab')") == "Ctrl+Shift+T"
    press("p", ctrlKey=True, shiftKey=True); assert ui.js("return [keyOf('newTab'), keyOf('palette')]") == ["Ctrl+Shift+P", ""]
    ui.js("closeSettings()"); ui.key("P", ctrlKey=True, shiftKey=True); ui.until("tabs.size===2")


def test_menus_tabs_and_saved_commands(ui):
    ui.do("cd /tmp"); ui.until("cur.place.cwd==='/tmp'")
    ui.js("$('me').click()"); assert "Settings" in ui.js("return document.querySelector('.popup').textContent"); ui.js("closePopup()")
    assert ui.js("return [...document.querySelectorAll('header button')].filter(b=>b.title==='Settings').length") == 0      # only in the menu
    ui.js("$('more').click(); [...document.querySelectorAll('.popup button')][0].click()"); ui.until("tabs.size===2 && cur.place.cwd==='/tmp'")
    ui.js("cur.name='build'; title(cur, cur.auto); cur.color='2'; tint(cur); saveTabs(); window.t0=Date.now()"); ui.until("Date.now()-t0>600")
    tabs = json.loads((ui.home / "cfg/state.json").read_text())["tabs"]; assert tabs == [{"cwd": "/tmp", "name": "", "color": ""}, {"cwd": "/tmp", "name": "build", "color": "2"}]
    ui.js("closeTab(cur)"); ui.until("tabs.size===1"); ui.js("reopen()"); ui.until("tabs.size===2 && cur.place.cwd==='/tmp'"); assert ui.js("return cur.label.textContent") == "build"
    ui.js("put('saved',[{name:'greet',command:'echo {{who}} hi'}]); useSaved(opt('saved')[0])")
    assert ui.js("return [box.value, box.value.slice(box.selectionStart, box.selectionEnd)]") == ["echo {{who}} hi", "{{who}}"]
    ui.js("for (const k of Object.keys(HEAD)) put('head',{...opt('head'),[k]:'off'})"); assert ui.js("return $('hr').children.length + $('hl').children.length") == 0
    assert ui.js("return !!$('me').offsetWidth")


def test_restore_tabs(qapp, tmp_path, monkeypatch):
    import main
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.setenv("GH_CONFIG_DIR", str(tmp_path / "gh")); monkeypatch.delenv("XDG_DATA_HOME", raising=False); said = []; monkeypatch.setattr(main.Page, "javaScriptConsoleMessage", lambda self, level, m, line, src: said.append(f"{m} ({src}:{line})"))
    monkeypatch.setattr(main, "CONFIG", tmp_path / "settings.json"); (tmp_path / "settings.json").write_text("{broken")
    (tmp_path / "state.json").write_text(json.dumps({"tabs": [{"cwd": "/usr", "name": "one", "color": "1"}, {"cwd": "/gone", "name": "", "color": ""}], "window": [900, 600, False]}))
    w = main.Window(); w.show(); got = []; end = time.time() + 12
    while time.time() < end and got[-1:] != ['["one","/usr",2,"prompt"]']:
        w.page.runJavaScript("(()=>{try{return typeof cur==='undefined'||!cur?'':JSON.stringify([heads()[0].tab.label.textContent, heads()[0].tab.place.cwd, tabs.size, cur.state])}catch(e){return String(e)}})()", got.append); qapp.processEvents(); time.sleep(.03)
    last = got[-1:]          # closing answers what was still being asked with None
    size, broken = w.width(), (tmp_path / "settings.broken").exists(); w.bridge.closing = True
    for t in list(w.bridge.tabs.values()): t.close()
    w.close(); w.dispose()
    assert last == ['["one","/usr",2,"prompt"]'] and size == 900 and broken, (got[-2:], said, size, broken)


def test_size_slider(ui):
    ui.js("openSettings('look')")
    width = lambda: ui.js("return innerWidth"); before = width()
    assert ui.js("return document.querySelector('#setrows .rtext span').textContent") == "Text and icon size"
    ui.js("const i=document.querySelector('#setrows input[type=range]'); i.value=150; i.onchange()")
    ui.until(f"Math.abs(innerWidth - {before}/1.5) < 3"); assert ui.win.view.zoomFactor() == 1.5      # fewer, bigger pixels: text and icons alike
    ui.js("closeSettings()"); assert ui.do("echo big")[2] == "big"
    assert ui.js("return [document.querySelector('footer').getBoundingClientRect().bottom <= innerHeight + 1, document.body.scrollWidth <= innerWidth]") == [True, True]
    ui.js("put('zoom',100)"); ui.until(f"innerWidth === {before}")
