"""Notes."""
import json, os, time
import pytest
import notes
from test_files import GIO


def test_backend(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path)); f = notes.folder(); assert notes.listing() == []
    a = notes.save("", "# Café plan / ../x\nbuy milk\n", "", "/p"); assert a["id"] == "cafe-plan-x.md" and (f / a["id"]).stat().st_mode & 0o77 == 0 and f.stat().st_mode & 0o77 == 0
    assert notes.save("", "café plan x", "")["id"] == "cafe-plan-x-2.md" and notes.save("", "日本", "")["id"] == "note.md" and notes.save("", "../../etc/passwd", "")["id"] == "etc-passwd.md"
    b = notes.save(a["id"], "new", a["stamp"]); assert b["id"] == a["id"] and not b["apart"] and notes.load(a["id"])["folder"] == "/p"
    (f / a["id"]).write_text("changed by another program"); os.utime(f / a["id"], ns=(1, 1)); c = notes.save(a["id"], "mine", b["stamp"]); assert c["apart"] and c["id"] == "mine.md" and (f / a["id"]).read_text() == "changed by another program" and notes.load("mine.md")["folder"] == "/p"
    (f / "mine.md").unlink(); d = notes.save("mine.md", "still here", c["stamp"]); assert d["apart"] and notes.load(d["id"])["text"] == "still here"
    x = notes.save("", "a\r\nb\u2028c", ""); assert notes.load(x["id"])["text"].count("b\u2028c") == 1
    notes.pin("note.md", "/q"); assert next(n for n in notes.listing() if n["id"] == "note.md")["folder"] == "/q"; notes.pin("note.md", ""); assert notes.load("note.md")["folder"] == ""
    for bad in ("../x.md", "/etc/passwd", ".hidden.md", "index.json", "a/b.md"):
        for g in (notes.load, notes.trash, lambda i: notes.save(i, "x", ""), lambda i: notes.pin(i, "/")):
            with pytest.raises(ValueError): g(bad)
    (f / "bin.md").write_bytes(b"\xff\xfe"); assert any(n["id"] == "bin.md" for n in notes.listing())
    with pytest.raises(ValueError): notes.load("bin.md")
    (f / "index.json").write_text("{broken"); assert notes.listing()


def test_notes(ui):
    (ui.home / "bin/gio").write_text(GIO); (ui.home / "bin/gio").chmod(0o755); (ui.home / "p/sub").mkdir(parents=True); f = ui.home / ".local/share/claude-terminal/notes"
    typed = lambda s: ui.js(f"nt.area.value={json.dumps(s)}; nt.area.oninput()"); titles = lambda: ui.js("return [...document.querySelectorAll('#side h4, #side .chat span')].map(x=>x.textContent)")
    ui.do("cd ~/p"); ui.until("cur.place.cwd.endsWith('/p')"); ui.key("N", ctrlKey=True, shiftKey=True); ui.until("document.querySelector('#side .tree .dim')"); assert ui.js("return $('h-notes').classList.contains('on')")
    ui.js("openNote('')"); ui.until("nt && right==='note' && document.activeElement===nt.area"); typed("Deploy\n$ echo <img src=x onerror=alert(1)>\nlast"); assert ui.js("return noteDirty()"); ui.js("return 1"); assert ui.win.bridge.edited
    typed("Deploy\n$ echo <img src=x onerror=alert(1)>\nlast line"); ui.until("!noteDirty() && nt.id==='deploy.md'"); assert not ui.win.bridge.edited and (f / "deploy.md").read_text().endswith("last line") and len(list(f.glob("*.md"))) == 1
    ui.until("document.querySelector('#side .chat')"); assert titles() == ["For this folder", "Deploy"] and ui.js("return document.querySelectorAll('#side img').length") == 0
    ui.js("nt.area.setSelectionRange(10,10); [...document.querySelectorAll('#view .phead button')].find(b=>b.textContent==='To input').click()"); assert ui.js("return [box.value, cur.lock]") == ["echo <img src=x onerror=alert(1)>", "cmd"]
    ui.js("nt.area.setSelectionRange(0,6); [...document.querySelectorAll('#view .phead button')].find(b=>b.textContent==='Ask').click()"); assert ui.js("return [box.value, cur.lock, box.selectionStart]") == ["\nAbout this note:\nDeploy", "chat", 0]
    # closing or opening something else right after typing keeps it
    typed("Deploy\nfast"); ui.js("right=''; drawRight()"); ui.until("!noteDirty()"); assert (f / "deploy.md").read_text() == "Deploy\nfast"
    ui.js("fill('')"); ui.put("/note call the bank"); ui.key("Escape"); ui.key("Enter"); ui.until("document.querySelectorAll('#side .chat').length===2"); assert (f / "call-the-bank.md").read_text() == "call the bank"
    ui.js("openNote('')"); ui.until("nt.id===''"); typed("x"); typed(""); ui.js("window.t0=Date.now()"); ui.until("Date.now()-t0>700"); assert len(list(f.glob("*.md"))) == 2                 # an empty new note leaves nothing behind
    # changed outside the app: nobody's text is lost
    ui.js("openNote('deploy.md')"); ui.until("nt.id==='deploy.md'"); (f / "deploy.md").write_text("theirs"); typed("ours"); ui.until("nt.id==='ours.md'"); assert (f / "deploy.md").read_text() == "theirs" and ui.js("return document.querySelector('#view .err').textContent.includes('of its own')")
    ui.js("$('noteq').value='bank'; $('noteq').oninput()"); assert titles()[1:] == ["call the bank"]; ui.js("$('noteq').value=''; $('noteq').oninput()")
    ui.js("pinNote(nt,'')"); ui.until("[...document.querySelectorAll('#side h4')].some(h=>h.textContent==='Other notes')"); ui.do("cd /tmp"); ui.until("[...document.querySelectorAll('#side h4')].map(h=>h.textContent).join()==='Notes'"); ui.do("cd ~/p/sub"); ui.until("document.querySelector('#side h4').textContent==='For this folder'")
    ui.js("trashNote(nt)"); ui.until("!nt && !right && document.querySelectorAll('#side .chat').length===2"); assert (ui.home / "bin/trashed/ours.md").read_text() == "ours"
    # can't be saved: says so, keeps the text, warns before closing the window
    ui.js("openNote('deploy.md')"); ui.until("nt"); f.chmod(0o500); typed("not lost"); ui.until("document.querySelector('#view .err') && nt.bad"); assert ui.win.bridge.edited; f.chmod(0o700); ui.js("saveNote()"); ui.until("!noteDirty()"); assert (f / "deploy.md").read_text() == "not lost" and not ui.win.bridge.edited
