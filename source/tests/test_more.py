"""Split panes, colored input, Vim keys, files, git changes, saved conversations, Codex."""
import json, os, subprocess, sys, time
import pytest
import agent, project, store

use_agent = pytest.mark.agent
def sh(cwd, *a): return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout
def repo(d):
    d.mkdir(exist_ok=True); sh(d, "git", "init", "-q", "-b", "main"); sh(d, "git", "config", "user.email", "t@example.com"); sh(d, "git", "config", "user.name", "T")
    (d / "a.txt").write_text("one\ntwo\nthree\n"); (d / "old name.txt").write_text("x\n" * 9); sh(d, "git", "add", "."); sh(d, "git", "commit", "-qm", "first"); return d


def test_harmless(tmp_path):
    (tmp_path / "out").symlink_to("/etc"); ok = lambda c: agent.harmless(c, str(tmp_path))
    for c in ("ls", "ls -la", "cat a.py", "head -n 5 sub/x", "grep -nF hi -- a.py", "wc -l a", "pwd"): assert ok(c), c
    for c in ("cat /etc/passwd", "cat ../x", "cat .env", "cat ~/.ssh/id", "cat out/passwd", "ls; rm x", "cat a > b", "cat $(x)", "grep -r x", "grep -f/etc/x a", "tail -f a", "rg --pre x", "touch a", "cat 'a", "", "ls\nrm x"): assert not ok(c), c
    assert agent.decide("Bash", {"command": "cat a"}, {"alwaysAsk": ["cat"]}, str(tmp_path), {"commands": set(), "tools": set(), "edits": False}) == "ask"


def test_git_backend(tmp_path):
    d = repo(tmp_path / "r"); (d / "a.txt").write_text("one\n2\nthree\n"); (d / "new -x.txt").write_text("n\n"); sh(d, "git", "mv", "old name.txt", "new name.txt")
    c = project.changes(str(d)); by = {f["path"]: f for f in c["files"]}
    assert c["branch"] == "main" and by["a.txt"]["y"] == "M" and by["a.txt"]["work"] == [1, 1] and by["new -x.txt"]["y"] == "?" and by["new name.txt"]["old"] == "old name.txt"
    assert "+2" in project.diff(str(d), "a.txt", False, False) and "+n" in project.diff(str(d), "new -x.txt", False, True)
    project.stage(str(d), ["a.txt", "new -x.txt"]); project.unstage(str(d), ["new -x.txt"], False); assert "-two" in project.diff(str(d), "a.txt", True, False)
    project.commit(str(d), "it's \"done\" $(touch x)"); assert sh(d, "git", "log", "-1", "--format=%s").strip() == "it's \"done\" $(touch x)" and not (d / "x").exists()
    (d / "a.txt").write_text("zzz"); project.discard(str(d), "a.txt", False); assert (d / "a.txt").read_text() == "one\n2\nthree\n"
    assert project.changes(str(tmp_path))["root"] == ""
    e = tmp_path / "e"; e.mkdir(); sh(e, "git", "init", "-q"); (e / "f").write_text("1"); project.stage(str(e), ["f"]); c = project.changes(str(e)); assert c["first"] and c["files"][0]["x"] == "A"; project.unstage(str(e), ["f"], True); assert (e / "f").exists()
    with pytest.raises(project.Problem): project.commit(str(d), "  ")
    f = tmp_path / "w.txt"; f.write_bytes(b"a\r\nb\r\n"); r = project.read(str(f)); assert r["text"] == "a\nb\n"
    project.write(str(f), "a\nc\n", r["stamp"], r["crlf"], False); assert f.read_bytes() == b"a\r\nc\r\n"; assert project.write(str(f), "x", r["stamp"], False, False) == {"changed": True}
    (tmp_path / "bin").write_bytes(b"\0\1");
    with pytest.raises(project.Problem): project.read(str(tmp_path / "bin"))
    with pytest.raises(ValueError): store.load("../../etc/passwd")


def test_split_panes(ui):
    ui.do("cd /tmp"); ui.until("cur.place.cwd==='/tmp'"); ui.put("half typed"); ui.key("D", ctrlKey=True, shiftKey=True)
    ui.until("tabs.size===2 && cur.state==='prompt' && cur.place.cwd==='/tmp'"); assert ui.js("return [heads().length, box.value, panesOf(cur.g).length]") == [1, "", 2]
    assert ui.do("echo right")[2] == "right"; ui.until("[...tabs.values()][0].still.textContent.includes('half typed')")
    w = ui.js("return [...tabs.values()].map(t=>[t.pane.offsetWidth, t.term.cols])"); assert abs(w[0][0] - w[1][0]) < 3 and w[0][0] < 560 and w[0][1] < 70
    ui.js("splitPane(cur,'col')"); ui.until("tabs.size===3 && cur.state==='prompt' && cur.place.cwd"); r = ui.js("return [...tabs.values()].map(t=>{const r=t.pane.getBoundingClientRect(); return [r.left>400, r.top>300]})"); assert r == [[False, False], [True, False], [True, True]]
    ui.key("ArrowUp", altKey=True); assert ui.js("return cur===[...tabs.values()][1]"); ui.key("ArrowLeft", altKey=True); assert ui.js("return [cur===[...tabs.values()][0], box.value, document.activeElement.id]") == [True, "half typed", "ask"]
    ui.key("Enter", ctrlKey=True, shiftKey=True); assert ui.js("return cur.pane.offsetWidth") > 900; ui.key("Enter", ctrlKey=True, shiftKey=True); assert ui.js("return cur.pane.offsetWidth") < 560
    ui.put("sleep 1; echo slow"); ui.key("Enter"); ui.until("cur.state==='busy'"); ui.js("show([...tabs.values()][2])"); assert ui.do("echo other")[2] == "other"     # both keep working
    ui.until("[...tabs.values()][0].blocks.length===2"); assert ui.js("return outputOf(cur,[...tabs.values()][0].blocks[1])") == "slow"
    ui.js("window.t0=Date.now(); saveTabs()"); ui.until("Date.now()-t0>600"); s = json.loads((ui.home / "cfg/state.json").read_text())["tabs"]
    assert len(s) == 1 and s[0]["layout"]["dir"] == "row" and [k.get("dir") for k in s[0]["layout"]["kids"]] == [None, "col"]
    ui.js(f"openTab(null, {json.dumps(s[0])})"); ui.until("heads().length===2 && tabs.size===6 && cur.state==='prompt'"); assert ui.js("return cur.g.root.querySelectorAll('.split').length") == 2
    ui.js("closeGroup(cur.g)"); ui.until("tabs.size===3 && heads().length===1 && cur")
    for n in (2, 1): ui.js("closeTab(cur)"); ui.until(f"tabs.size==={n} && cur"); assert ui.js("return !!$('ask') && cur.pane.contains($('ask'))")
    assert ui.js("return [cur.g.root.querySelectorAll('.split,.divider').length, cur.pane.offsetWidth > 900]") == [0, True]; assert ui.do("echo still")[2] == "still"


def test_colors(ui):
    ui.until("programs.size && cur.names.size"); f = lambda s: [tuple(x) for x in ui.js(f"return colored(cur,{json.dumps(s)}).map(x=>typeof x==='string'?['',x]:[x.className,x.textContent])")]
    for s in ("ls -la | nope 'a b' \"$x\" $HOME # hi", "a\\ b 'open", "x=1 for i in a; do echo $i; done", "ls 2>&1 >f", "\"", "\\", "a#b", "$(ls) `x`", "é ü\n\tx"): assert "".join(x[1] for x in f(s)) == s, s
    got = f("sudo ls -la | nopeprog 'a b' $HOME # hi"); assert ("k-cmd", "sudo") in got and ("k-cmd", "ls") in got and ("k-flag", "-la") in got and ("k-bad", "nopeprog") in got and ("k-str", "'a b'") in got and ("k-var", "$HOME") in got and got[-1] == ("k-com", "# hi")
    ui.put("ls <img src=x>"); assert ui.js("return [$('ghost').querySelector('.typed').textContent, $('ghost').querySelectorAll('img').length]") == ["ls <img src=x>", 0]


def test_vim(ui):
    ui.js("put('vim',true)")
    def go(text, keys, pos=None):
        ui.js("vim.mode='insert'; vim.before=undefined"); ui.put(text); ui.key("Escape")
        if pos is not None: ui.js(f"box.setSelectionRange({pos},{pos})")
        for k in keys.split(" "):
            for c in ([k[1:-1]] if k[0] == "<" and len(k) > 1 else k.replace("_", " ")):
                if ui.js("return vim.mode") == "insert" and len(c) == 1: ui.js(f"box.setRangeText({json.dumps(c)},box.selectionStart,box.selectionEnd,'end'); box.dispatchEvent(new Event('input'))")
                else: ui.key(c)
        return ui.js("return box.value")
    T = "echo one two three"
    for keys, want in (("dw", "one two three"), ("wdw", "echo two three"), ("w2dw", "echo three"), ("wcwXX <Escape>", "echo XX two three"), ("$x", "echo one two thre"), ("wD", "echo "), ("wdiw", "echo  two three"), ("wdaw", "echo two three"), ("fodt_", "ech one two three"), ("dd", ""),
                       ("wywP", "echo one one two three"), ("A! <Escape>", T + "!"), ("Isudo_ <Escape>", "sudo " + T), ("x.", "ho one two three"), ("xu", T), ("wrX", "echo Xne two three"), ("wved", "echo  two three"), ("~", "Echo one two three"), ("wcwA <Escape> w.", "echo A A three"), ("3x", "o one two three"), ("$bd0", "three")):
        assert go(T, keys, 0) == want, keys
    assert go('echo "a b" c', 'ci" <x> <Escape>', 7) == 'echo "x" c' and go("f(a, b)", "di(", 3) == "f()" and go("a\nb\nc", "jdd", 0) == "a\nc" and go("a\nb", "ddp", 0) == "b\na"
    assert ui.js("return [$('vim').textContent, !!$('ghost').querySelector('.vcur')]") == ["NORMAL", True]
    ui.js("vim.mode='insert'"); ui.put("echo vim ok"); ui.key("Escape"); n = ui.js("return cur.blocks.length"); ui.key("Enter"); ui.until(f"cur.blocks.length==={n + 1}"); assert ui.js("return vim.mode") == "insert"


def test_files_and_changes(ui):
    d = repo(ui.home / "proj"); (d / "sub").mkdir(); (d / "sub/x.py").write_text("print(1)\n"); (d / "a.txt").write_text("one\nTWO\nthree\n")
    ui.do("cd ~/proj"); ui.until("cur.place.cwd.endsWith('/proj')"); ui.key("F", ctrlKey=True, shiftKey=True); ui.until("document.querySelectorAll('#side .file').length===3")
    assert ui.js("return [...document.querySelectorAll('#side .file span')].map(x=>[x.textContent,x.className])") == [["sub", "g-mod"], ["a.txt", "g-mod"], ["old name.txt", ""]]
    ui.js("document.querySelector('#side .file').click()"); ui.until("document.querySelectorAll('#side .file').length===4"); ui.js("[...document.querySelectorAll('#side .file')][1].click()"); ui.until("doc && doc.area")
    ui.js("doc.area.value+='print(2)\\n'; doc.area.oninput()"); ui.until("true"); assert ui.win.bridge.edited; assert ui.js("toggleRight('changes'); return right") == "file"         # unsaved: stays open
    ui.js("doc.area.dispatchEvent(new KeyboardEvent('keydown',{key:'s',ctrlKey:true,bubbles:true,cancelable:true}))"); ui.until("!dirty()"); assert (d / "sub/x.py").read_text() == "print(1)\nprint(2)\n" and not ui.win.bridge.edited
    ui.key("G", ctrlKey=True, shiftKey=True); ui.until("document.querySelectorAll('#view .change').length===2"); ui.js("[...document.querySelectorAll('.cname')].find(b=>b.textContent==='a.txt').click()"); ui.until("document.querySelector('.cdiff .add')")
    assert ui.js("return document.querySelector('.cdiff .add').textContent") == "+TWO\n"; ui.js("[...document.querySelectorAll('.chead button')].find(b=>b.textContent==='Stage all').click()"); ui.until("document.querySelector('.chead').textContent.startsWith('Ready to commit · 2')")
    ui.js("const m=document.querySelector('.cmsg'); m.value='second'; m.oninput(); document.querySelector('.cfoot .main').click()"); ui.until("document.querySelector('.changes').textContent.includes('No changes')"); assert sh(d, "git", "log", "-1", "--format=%s").strip() == "second"
    (d / "a.txt").write_text("gone"); ui.do("true"); ui.until("document.querySelectorAll('#view .change').length===1"); u = "[...document.querySelectorAll('.change button')].find(b=>/ndo/.test(b.textContent))"
    ui.js(u + ".click()"); assert (d / "a.txt").read_text() == "gone"; ui.js(u + ".click()"); ui.until("document.querySelector('.changes').textContent.includes('No changes')"); assert (d / "a.txt").read_text() == "one\nTWO\nthree\n"
    assert ui.js("return [document.querySelector('footer').getBoundingClientRect().right <= $('view').getBoundingClientRect().left + 1, document.body.scrollWidth <= innerWidth]") == [True, True]


@use_agent
def test_conversations_are_kept(ui):
    ui.put("# say hello"); ui.key("Enter"); ui.until("cur.pending"); ui.key("Enter", ctrlKey=True); ui.until("!cur.ask"); ui.until("true"); f = lambda: list(store.folder().glob("*.json"))
    end = time.time() + 5
    while not f() and time.time() < end: ui.js("return 1"); time.sleep(.02)
    assert len(f()) == 1 and f()[0].stat().st_mode & 0o77 == 0 and str(f()[0]).startswith(str(ui.home)); c = json.loads(f()[0].read_text()); assert c["session"]["id"] == "sess-1" and [s.get("name") for s in c["turns"][0]["steps"]] == [None, "Bash", None]
    ui.put("/new"); ui.key("Escape"); ui.key("Enter"); ui.js("clearFeed(cur); toggleLeft('agents')"); ui.until("document.querySelector('#side .chat')"); ui.js("document.querySelector('#side .chat').click()"); ui.until("cur.log.length===1")
    assert ui.js("return [cur.feed.querySelector('.turnbox .tcode').textContent, cur.feed.querySelector('.tool').className, cur.feed.querySelector('.tout pre').textContent.trim(), cur.feed.querySelectorAll('img').length]") == ["echo from-agent", "tool ok", "from-agent", 0]
    ui.put("# go on"); ui.key("Enter"); ui.until("cur.pending"); assert "--resume sess-1" in (ui.home / "args").read_text(); said = (ui.home / "bin/fake_agent.said").read_text(); assert "Earlier question" not in said
    ui.key("Escape"); ui.until("!cur.ask"); end = time.time() + 5
    while len(json.loads(f()[0].read_text())["turns"]) < 2 and time.time() < end: ui.js("return 1"); time.sleep(.02)
    assert len(f()) == 1 and len(json.loads(f()[0].read_text())["turns"]) == 2
    ui.js("put('keepChats',false); slash(cur,'new','')"); ui.put("# private"); ui.key("Enter"); ui.until("cur.pending"); assert "--no-session-persistence" in (ui.home / "args").read_text(); ui.key("Escape"); ui.until("!cur.ask"); ui.js("return 1"); time.sleep(.2); assert len(f()) == 1


CODEX = r'''#!/usr/bin/python3
import json, sys, time
def out(o): print(json.dumps(o), flush=True)
log = open(__file__ + ".log", "a")
def item(k, i): out({"method": "item/" + k, "params": {"item": i}})
def ask(n, m, i):
    out({"id": n, "method": m, "params": {"itemId": i, "threadId": "th", "turnId": "tu"}})
    for l in sys.stdin:
        o = json.loads(l); log.write(l); log.flush()
        if o.get("id") == n and "result" in o: return o["result"]["decision"]
if sys.argv[1:] == ["login", "status"]: sys.exit(0)
for l in sys.stdin:
    o = json.loads(l); log.write(l); log.flush(); m = o.get("method")
    if m == "thread/resume": out({"id": o["id"], "error": {"code": 1, "message": "no such thread"}})
    elif m == "thread/start": out({"id": o["id"], "result": {"thread": {"id": "th"}}})
    elif m == "turn/start":
        out({"id": o["id"], "result": {"turn": {"id": "tu"}}}); out({"method": "turn/started", "params": {"turn": {"id": "tu"}}})
        c = {"type": "commandExecution", "id": "c1", "command": "/bin/bash -lc 'make it'", "status": "inProgress"}; item("started", c); d = ask(0, "item/commandExecution/requestApproval", "c1"); item("completed", {**c, "status": "completed" if d == "accept" else "declined", "aggregatedOutput": "made", "exitCode": 0})
        f = {"type": "fileChange", "id": "f1", "status": "inProgress", "changes": [{"path": o["params"]["cwd"] + "/a.txt", "kind": {"type": "update", "move_path": None}, "diff": "@@ -1 +1 @@\n-one\n+two\n"}]}; item("started", f); d2 = ask(1, "item/fileChange/requestApproval", "f1"); item("completed", {**f, "status": "completed" if d2 == "accept" else "declined"})
        item("started", {"type": "agentMessage", "id": "m"}); out({"method": "item/agentMessage/delta", "params": {"delta": f"{d} {d2}"}}); out({"method": "turn/completed", "params": {"turn": {"id": "tu", "status": "completed"}}})
'''


@use_agent
def test_codex_in_the_conversation(ui):
    p = ui.home / "bin/codex"; p.write_text(CODEX); p.chmod(0o755); ui.js("cur.model='codex:default'; cur.session={provider:'codex',id:'gone'}; cur.history=[{role:'user',text:'before'}]; bridge.findModels()"); ui.until("found.some(f=>f.provider==='codex' && !f.note)"); ui.js("cur.model='codex:default'; pickModel(cur.model)")
    ui.put("# do it"); ui.key("Enter"); ui.until("cur.pending"); assert ui.js("return [cur.pending.code.textContent, [...cur.pending.ask.querySelectorAll('button')].map(b=>b.textContent)]") == ["make it", ["Run", "Skip", "Always run this one"]]
    ui.key("Enter", ctrlKey=True); ui.until("cur.pending && cur.pending.name==='Patch'"); assert ui.js("return [...cur.pending.el.querySelectorAll('.diff .add,.diff .del')].map(x=>x.textContent)") == ["-one\n", "+two\n"]
    ui.key("Escape"); ui.until("!cur.ask"); assert ui.js("return cur.answer.text") == "accept decline"
    log = [json.loads(x) for x in (ui.home / "bin/codex.log").read_text().splitlines()]; t = [x["params"] for x in log if x.get("method") == "turn/start"][0]; s = [x["params"] for x in log if x.get("method") == "thread/start"][0]
    assert t["approvalPolicy"] == s["approvalPolicy"] == "untrusted" and s["sandbox"] == "read-only" and "before" in t["input"][0]["text"]      # the old one was gone: its text goes along


def test_background_is_see_through(ui):
    from PyQt6.QtCore import Qt
    ui.js("put('opacity',50)"); assert ui.js("return getComputedStyle(document.body,'::before').backgroundColor") .startswith("rgba(0, 0, 0, 0."); assert ui.win.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground) and ui.win.page.backgroundColor().alpha() == 0
    def alpha():
        i = ui.win.grab().toImage(); return [i.pixelColor(i.width() // 2, y).alpha() for y in (20, i.height() - 30)]
    def becomes(ok):
        end = time.time() + 5
        while not all(map(ok, alpha())) and time.time() < end: ui.js("return 1"); time.sleep(.03)
        assert all(map(ok, alpha())), alpha()
    becomes(lambda a: 110 < a < 145); ui.js("put('opacity',100)"); becomes(lambda a: a == 255); ui.js("put('opacity',30)"); becomes(lambda a: a < 90)      # live, both ways


def test_input_stays_at_the_top(ui):
    top = lambda s="document.querySelector('footer')": ui.js(f"return Math.round({s}.getBoundingClientRect().top - cur.pane.getBoundingClientRect().top)")
    B = "cur.blocks.at(%d).el"
    assert top() == 0; ui.do("echo first"); ui.do("echo second"); assert top() == 0 and top() < top(B % -1) < top(B % 0)
    ui.do("seq 1 300"); assert top() == 0; ui.until("atEnd(cur) && $('jump').hidden")                                   # a long one: its last line is in view, with the older ones right below
    r = ui.js("const b=cur.blocks.at(-1).el.getBoundingClientRect(), p=cur.pane.getBoundingClientRect(); return [b.bottom<=p.bottom+1, b.bottom>p.bottom-80, b.top<p.top]"); assert r == [True, True, True]
    ui.js("cur.scroll.scrollTop=cur.scroll.scrollHeight"); ui.until("!$('jump').hidden && $('jump').textContent[0]==='↑'"); ui.js("$('jump').click()"); ui.until("$('jump').hidden")
    ui.put("echo go; sleep .8; echo stop"); ui.key("Enter"); ui.until("cur.state==='busy' && cur.live.offsetHeight>0")
    assert top() < top(B.replace("blocks.at(%d)", "run")) < top("cur.live") < top("cur.blocks.at(-1).el")     # command, its output, then older ones
    ui.until("cur.state==='prompt'"); ui.until("cur.scroll.scrollTop===0"); assert top() < top(B % -1) < top(B % -2)
    ui.put("ec"); ui.key("Tab"); ui.until("!$('menu').hidden"); assert ui.js("const m=$('menu').getBoundingClientRect(), p=cur.pane.getBoundingClientRect(); return m.top>=document.querySelector('#line').getBoundingClientRect().bottom && m.bottom<=p.bottom")
    ui.key("Escape"); ui.js("put('inputAt','flow')"); ui.until("atEnd(cur)"); assert top(B % -1) > top(B % -2) and top() > 100
    ui.js("put('inputAt','bottom')"); assert ui.js("return cur.pane.getBoundingClientRect().bottom-document.querySelector('footer').getBoundingClientRect().bottom") < 2

def test_settings_sit_in_the_middle_of_a_wide_window(ui):
    ui.js("openSettings('look')"); at = "const n=document.querySelector('#settings nav').getBoundingClientRect(), r=[...$('setrows').children].map(e=>e.getBoundingClientRect()); return [n.left, innerWidth-Math.max(...r.map(x=>x.right)), innerWidth, $('setrows').getBoundingClientRect().right]"
    ui.win.resize(1900, 900); ui.until("innerWidth>1800"); left, right, w, edge = ui.js(at); assert left > 300 and abs(left - right) < 40 and abs(edge - w) < 2      # the scrollbar stays at the window's edge
    ui.js("document.body.classList.add('vertical')"); left, right, *_ = ui.js(at); assert abs(left - 190 - right) < 40; ui.js("document.body.classList.remove('vertical')")
    ui.win.resize(900, 700); ui.until("innerWidth<1000"); assert ui.js(at)[0] < 2
