"""The whole app, offscreen, with a throwaway home and a fake claude."""
import json, os, time
import pytest
from PyQt6.QtWidgets import QApplication
import main, providers

FAKE = r'''#!/bin/bash
[ "$1" = auth ] && exit 0
[ "$1" = -p ] || { echo "AGENT $*"; sleep 1; exit 3; }
cat > "$HOME/prompt"
printf '%s\n' '{"type":"stream_event","event":{"delta":{"type":"text_delta","text":"Lists them. <img src=x onerror=alert(1)>\n```sh\necho one\necho \"two\"; touch ran\u001b[201~\n```\n"}}}'
'''


@pytest.fixture(scope="module")
def qapp(): yield QApplication.instance() or QApplication(["claude-terminal"])


@pytest.fixture
def ui(qapp, tmp_path, monkeypatch):
    (tmp_path / "bin").mkdir(); f = tmp_path / "bin/claude"; f.write_text(FAKE); f.chmod(0o755)
    # the two Kali habits that break simple shell integrations
    (tmp_path / ".bashrc").write_text("PS1='\\n$ '\nPROMPT_COMMAND='PROMPT_COMMAND=echo'\n")
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.setenv("SHELL", "/bin/bash")
    monkeypatch.setenv("PATH", f"{tmp_path}/bin:/usr/bin:/bin")
    monkeypatch.setattr(main, "CONFIG", tmp_path / "cfg/settings.json")
    monkeypatch.setattr(providers, "OLLAMA", "http://127.0.0.1:9")
    w = main.Window(); w.show()

    class UI:
        win, home = w, tmp_path
        def js(self, code):
            got = []; w.page.runJavaScript(f"JSON.stringify((()=>{{{code}}})())", got.append)
            end = time.time() + 10
            while not got and time.time() < end: qapp.processEvents(); time.sleep(.005)
            assert got, "no answer from the page"
            return json.loads(got[0]) if got[0] else None
        def until(self, code, secs=15):
            end = time.time() + secs
            while time.time() < end:
                if v := self.js(f"return typeof cur !== 'undefined' && !!({code})"): return v
                time.sleep(.03)
            raise AssertionError(f"never true: {code}\n" + str(self.js("return cur && [cur.state, cur.typed, cur.blocks.length, read(cur,0,40)]")))
        def type(self, s): self.js(f"cur.term.input({json.dumps(s)}, true)")
        def run(self, s):
            self.until("cur && cur.state==='prompt'"); n = self.js("return cur.blocks.length")
            self.type(s + "\r"); self.until(f"cur.blocks.length==={n + 1}")
            return self.js("const b=cur.blocks.at(-1); return [b.command,b.exit,outputOf(cur,b)]")
    u = UI(); u.until("cur && cur.state==='prompt' && found.length")
    yield u
    for t in list(w.bridge.tabs.values()): t.close()
    w.close(); w.dispose()
    for _ in range(20): qapp.processEvents(); time.sleep(.01)


def test_blocks(ui):
    assert ui.run("echo hello") == ["echo hello", 0, "hello"]
    assert ui.run("(exit 7)")[1] == 7
    assert ui.run("printf 'a\\nb'") == ["printf 'a\\nb'", 0, "a\nb"]
    long = "echo " + "x" * 300
    assert ui.run(long) == [long, 0, "x" * 300]
    assert ui.run("printf '\\e]133;D;5;k=guess\\a'; echo ok")[1:] == [0, "ok"]       # a fake mark changes nothing
    assert ui.run("echo ${CT_NONCE:-none}")[2] == "none"
    out = ui.run("seq 1 200000")[2]
    assert out.endswith("199999\n200000")
    assert ui.run("cd /tmp")[1] == 0
    ui.until("cur.label.textContent==='tmp'")


def test_ask_and_insert(ui):
    assert ui.run("ls /nope; API_TOKEN=abc123 false")[1] != 0
    ui.until("[...document.querySelectorAll('.acts.bad button')].some(b=>b.textContent==='Fix')")
    ui.js("[...document.querySelectorAll('.acts.bad button')].find(b=>b.textContent==='Fix').click()")
    ui.until("cur.answer && !cur.answer.busy")
    prompt = (ui.home / "prompt").read_text()
    assert "No such file" in prompt and "abc123" not in prompt
    assert ui.js("return document.querySelectorAll('#text img').length") == 0          # an answer is only ever text
    n = ui.js("return cur.blocks.length")
    ui.js("document.querySelector('[data-insert]').click()"); time.sleep(.7)
    assert ui.js("return cur.state") == "prompt" and ui.js("return cur.blocks.length") == n
    assert not list(ui.home.rglob("ran"))                                               # inserted, not run
    ui.type("\r"); ui.until(f"cur.blocks.length==={n + 1}")
    assert ui.js("return outputOf(cur,cur.blocks.at(-1))").startswith("one\ntwo")


def test_hash_key(ui):
    ui.js("cur.term.textarea.dispatchEvent(new KeyboardEvent('keydown',{key:'#',bubbles:true,cancelable:true}))")
    assert ui.js("return document.activeElement.id") == "ask"


def test_tabs_agent_and_close(ui):
    ui.run("cd /usr/share"); ui.js("openTab()")
    ui.until("tabs.size===2 && cur.state==='prompt'")
    assert ui.run("pwd")[2] == "/usr/share"
    ui.js("$('ask').value='do it'; $('agent').click()")
    ui.until("tabs.size===3 && cur.dead")                                                # a failed agent stays readable
    assert "AGENT do it" in ui.js("return read(cur,0,20)")
    ui.js("closeTab(cur)"); ui.until("tabs.size===2")
    ui.js("closeTab(cur)"); ui.until("tabs.size===1 && cur")
    ui.type("exit\r")
    ui.until("tabs.size===1 && cur && cur.state==='prompt' && !cur.blocks.length")       # last tab: a new one opens


def test_fullscreen_program_and_page_lock(ui):
    ui.type("less /etc/passwd\r"); ui.until("cur.term.buffer.active.type==='alternate'")
    assert ui.win.bridge.tabs[ui.js("return cur.id")].busy()
    ui.type("q"); ui.until("cur.state==='prompt' && cur.term.buffer.active.type==='normal'")
    ui.js("location.href='file:///etc/passwd'"); time.sleep(.3)
    assert ui.js("return typeof bridge.write") == "function"


def test_sentence_or_command(ui):
    ui.until("programs.size && cur.names.size")
    chat = ["how do i unzip this ", "whats using my disk space ", "find all the files over ", "make me a script ", "please list big files "]
    shell = ["ls ", "git commit the thing for me ", "echo this is a test of it ", "find . -name x ", "gti status now ", "cp the file /tmp ", "sudo apt install ", "docker compose up ", "make all install ", "for i in a b ", "cat my notes "]
    ui.js("programs=new Set([...programs,'docker','make','find','cp','cat'])")
    for s in chat: assert ui.js(f"return isSentence(cur,{json.dumps(s)},false)"), s
    for s in shell: assert not ui.js(f"return isSentence(cur,{json.dumps(s)},false)"), s
    assert ui.js("return [isSentence(cur,'hello',true), isSentence(cur,'gti status',true)]") == [True, False]


def test_sentence_moves_down_and_back(ui):
    n = ui.js("return cur.blocks.length")
    for ch in "why is my ": ui.type(ch)
    assert ui.js("return [document.activeElement.id, $('ask').value]") == ["ask", "why is my "]
    key = "$('ask').dispatchEvent(new KeyboardEvent('keydown',{key:'%s',bubbles:true,cancelable:true}))"
    ui.js(key % "Escape"); time.sleep(.5)                                                # Esc: back at the prompt, not run
    ui.until("read(cur, cur.input.mark.line, cur.input.mark.line+1, cur.input.x)==='why is my'")
    ui.type(" x"); assert ui.js("return $('ask').value") == ""                           # and it isn't taken away again
    ui.type("\x03"); ui.until("cur.state==='prompt' && !cur.typed")
    for ch in "why is my laptop slow?\r": 
        if ui.js("return document.activeElement.id") == "ask": break
        ui.type(ch)
    ui.js("$('ask').value='why is my laptop slow?'"); ui.js(key % "Enter")
    ui.until("cur.turns.length===1 && !cur.answer.busy")
    ui.js("$('ask').value='and now?'"); ui.js(key % "Enter")
    ui.until("cur.turns.length===2 && !cur.answer.busy")
    assert "Earlier question: why is my laptop slow?" in (ui.home / "prompt").read_text()
    assert ui.js("return [document.querySelectorAll('.turn').length, cur.blocks.length]")[0] == 2
    assert not list(ui.home.rglob("ran"))
