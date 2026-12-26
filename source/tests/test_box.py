"""The Warp-style tab: one box, blocks and conversation in one scroll."""
import json, os, time
import completion
from conftest import ZSH


def feed(ui): return ui.js("return [...cur.feed.children].filter(c=>c!==cur.live).map(c=>c.className.split(' ')[0])")


def test_commands_become_blocks(ui):
    assert ui.do("echo hello") == ["echo hello", 0, "hello"]
    assert ui.do("(exit 7)")[1:] == [7, ""]
    assert ui.do("printf 'a\\nb'")[2] == "a\nb"
    assert ui.do("echo " + "x" * 300)[2] == "x" * 300                               # wrapped lines are joined again
    assert ui.do("echo one\necho two")[1:] == [0, "one\ntwo"]                       # several lines: one block
    assert ui.do("printf '\\e]133;D;5;k=guess\\a'; echo ok")[1:] == [0, "ok"]        # a fake mark changes nothing
    assert ui.do("echo ${CT_NONCE:-none}${CT_BOX:-none}")[2] == "nonenone"
    out = ui.do("seq 1 60000")[2]; assert out.endswith("59999\n60000") and out.count("\n") > 9000
    assert ui.do("printf '<img src=x onerror=alert(1)>\\e[31mred\\e[0m'")[2] == "<img src=x onerror=alert(1)>red"
    assert ui.js("return [cur.feed.querySelectorAll('img').length, cur.blocks.at(-1).pre.querySelector('span').style.color!=='']") == [0, True]
    code, out = ui.do("echo )")[1:]; assert code != 0 and ("syntax error" in out or "parse error" in out)      # bash refused it: still a block
    ui.do("cd /tmp"); ui.until("cur.place.short==='/tmp' && cur.label.textContent==='tmp'")
    ui.put("clear"); ui.key("Enter"); ui.until("cur.blocks.length===0 && cur.state==='prompt'")


def test_unfinished_command_comes_back(ui):
    ui.put("echo 'open"); ui.key("Enter")
    ui.until("box.value===\"echo 'open\" && cur.state==='prompt' && !cur.sent && !cur.cancelled")
    assert ui.js("return cur.blocks.length") == 0
    assert ui.do("echo fine")[2] == "fine"


def test_programs_get_the_keyboard(ui):
    ui.put("read 'n?name? '; echo hi $n" if ZSH else "read -p 'name? ' n; echo hi $n"); ui.key("Enter")
    ui.until("cur.state==='busy' && read(cur,0,3).includes('name?')")
    assert ui.js("return document.activeElement===cur.term.textarea")
    assert ui.js("return cur.live.clientHeight") < 60                                 # only as tall as its output
    ui.type("bob\r"); ui.until("cur.state==='prompt' && cur.blocks.length===1")
    assert "hi bob" in ui.js("return outputOf(cur,cur.blocks[0])")
    assert ui.js("return document.activeElement.id") == "ask"
    ui.put("less /etc/passwd"); ui.key("Enter"); ui.until("fullScreen(cur) && document.querySelector('footer').hidden")
    ui.until("cur.live.clientHeight > 300"); ui.type("q")
    ui.until("cur.state==='prompt' && !fullScreen(cur) && !document.querySelector('footer').hidden")
    ui.put("sleep 30"); ui.key("Enter"); ui.until("cur.state==='busy'"); time.sleep(.4); ui.type("\x03"); ui.until("cur.state==='prompt'")
    assert ui.js("return [cur.blocks.at(-1).exit, cur.blocks.at(-1).bad]") == [130, False]


def test_background_output_is_not_lost(ui):
    ui.do("(sleep .6; echo late news) &")
    ui.until("[...cur.feed.querySelectorAll('.note')].some(n=>n.textContent.includes('late news'))")
    assert ui.do("echo after")[2].startswith("after")   # bash adds its own "Done" line


def test_mode_and_conversation(ui):
    ui.until("programs.size && cur.names.size")
    for text, mode in (("ls -la", "cmd"), ("how do i unzip this", "chat"), ("!how do i", "cmd"), ("# ls", "chat"), ("/new", "slash"), ("/usr/bin/ls", "cmd"),
                       ("yes", "cmd"), ("git status", "cmd"), ("explain @README.md", "chat"), ("claude", "cmd")):
        ui.put(text); assert ui.js("return modeOf(cur,box.value)") == mode, text
    (ui.home / "notes.txt").write_text("the secret word is plum\nAPI_KEY=zzz999\n")
    ui.do("ls /nope"); ui.put("why did that fail? see @notes.txt")
    assert ui.js("return [...document.querySelectorAll('.chip.send')].map(c=>c.textContent)") == ["sends: ls /nope  ×", "sends: notes.txt"]
    ui.key("Enter"); ui.until("cur.answer && !cur.answer.busy")
    sent = (ui.home / "prompt").read_text()
    assert "No such file" in sent and "plum" in sent and "zzz999" not in sent
    assert feed(ui) == ["block", "turnbox"] and ui.js("return cur.feed.querySelectorAll('img').length") == 0
    ui.put("yes"); assert ui.js("return modeOf(cur,box.value)") == "chat"            # a reply, now that there is a conversation
    ui.put("ls"); assert ui.js("return modeOf(cur,box.value)") == "cmd"
    ui.put(""); ui.key("Enter")                                                       # empty box + Enter: take the suggestion
    assert ui.js("return box.value").startswith("echo one\necho \"two\"") and not list(ui.home.rglob("ran"))
    assert ui.js("return modeOf(cur,box.value)") == "cmd"
    ui.key("Enter"); ui.until("cur.blocks.length===2 && cur.state==='prompt'")
    assert ui.js("return outputOf(cur,cur.blocks[1])").startswith("one\ntwo") and feed(ui) == ["block", "turnbox", "block"]
    ui.put("ok and now"); ui.js("cur.blocks[0].pick(true)"); ui.key("i", ctrlKey=True)
    ui.put("/new"); ui.key("Escape"); ui.key("Enter"); ui.until("cur.history.length===0")


def test_ask_while_running(ui):
    ui.put("sleep 2; echo end"); ui.key("Enter"); ui.until("cur.state==='busy'")
    ui.put("# what is this doing"); ui.key("Enter"); ui.until("cur.answer && !cur.answer.busy")
    ui.until("cur.state==='prompt'"); assert ui.js("return outputOf(cur,cur.blocks[0])") == "end"
    assert ui.do("echo x")[2] == "x" and feed(ui) == ["block", "turnbox", "block"]


def test_keys(ui):
    ui.until("cmds.length===2")
    ui.put(""); ui.key("ArrowUp"); assert ui.js("return box.value") == "ls -la"
    ui.key("ArrowUp"); assert ui.js("return box.value") == "echo old one"
    ui.key("ArrowDown"); ui.key("ArrowDown"); assert ui.js("return box.value") == ""
    ui.put("echo o"); assert ui.js("return cur.hint") == "echo old one"
    ui.key("ArrowRight"); assert ui.js("return box.value") == "echo old one"
    ui.put("old"); ui.key("r", ctrlKey=True); ui.key("Enter"); assert ui.js("return box.value") == "echo old one"
    ui.key("c", ctrlKey=True); assert ui.js("return box.value") == ""
    (ui.home / "my file.txt").write_text(""); (ui.home / "mydir").mkdir()
    ui.put("cat my"); ui.key("Tab"); ui.until("menu"); assert ui.js("return menu.items.map(i=>i.text)") == ["my\\ file.txt", "mydir/"]
    ui.key("Enter"); assert ui.js("return box.value") == "cat my\\ file.txt "
    ui.put("/mo"); assert ui.js("return menu.items[0].text") == "/model"
    ui.key("Enter"); assert ui.js("return box.value") == "/model "
    ui.put("/model opus"); ui.key("Enter"); assert ui.js("return cur.model") == "claude:opus"
    ui.js("$('ask').value='draft'; openTab()"); ui.until("tabs.size===2 && cur.state==='prompt'"); assert ui.js("return box.value") == ""
    ui.js("show([...tabs.values()][0])"); assert ui.js("return box.value") == "draft"
    ui.put(""); ui.key("d", ctrlKey=True); ui.until("tabs.size===1")


def test_completion(tmp_path):
    (tmp_path / "a b").mkdir(); (tmp_path / ".hid").write_text(""); (tmp_path / "ab.txt").write_text("")
    c = lambda s: completion.complete(s, str(tmp_path), ["abc", "ls"])
    assert c("ls a")["items"] == ["a\\ b/", "ab.txt"] and c("cat .h")["items"] == [".hid"]
    assert c("ab") == {"start": 0, "items": ["abc"]} and c("x | ab")["items"] == ["abc"]
    assert c("what is @ab")["items"] == ["@ab.txt"]
    c("ls $(touch pwned)"); c("ls `touch pwned"); assert not (tmp_path / "pwned").exists()


def test_input_moves_down_and_palette(ui):
    ui.js("put('inputAt','flow')")
    top = lambda: ui.js("return Math.round($('line').getBoundingClientRect().top)")
    fits = "Math.round(document.querySelector('footer').getBoundingClientRect().bottom) <= innerHeight + 1"
    a = top(); assert a < 90 and ui.js("return $('hints').classList.contains('show')")        # a new tab: at the top, with hints
    ui.do("echo hi"); time.sleep(.2); b = top(); assert a < b < 250
    ui.do("seq 1 100"); time.sleep(.2); assert top() > 400 and ui.js(f"return {fits} && atEnd(cur)")   # full: stays at the bottom edge
    assert ui.js("return cur.term.rows") > 20
    ui.js("clearFeed(cur)"); time.sleep(.2); assert top() == a
    ui.js("$('ask').dispatchEvent(new KeyboardEvent('keydown',{key:'P',ctrlKey:true,shiftKey:true,bubbles:true,cancelable:true}))")
    ui.js("$('pq').value='opus'; $('pq').oninput(); $('pq').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}))")
    assert ui.js("return [cur.model, $('palette').hidden, document.activeElement.id]") == ["claude:opus", True, "ask"]
