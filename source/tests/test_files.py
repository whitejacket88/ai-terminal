"""The file manager."""
import json, os, shutil, subprocess, sys
import pytest
import project

GIO = '#!/bin/bash\n[ "$1 $2" = "trash --" ] || exit 9\nshift 2; mkdir -p "$HOME/bin/trashed"; mv -- "$1" "$HOME/bin/trashed/"\n'


def test_backend(tmp_path, monkeypatch):
    a = tmp_path / "a"; a.mkdir(); (a / "x.txt").write_text("x"); (a / "sub").mkdir(); (a / "sub/deep.txt").write_text("d"); os.symlink("/nowhere", a / "dead"); T = lambda *p, to, move=False: project.transfer([str(x) for x in p], str(to), move)
    assert [f["name"] for f in project.files(str(a))] == ["sub", "dead", "x.txt"]
    assert project.make(str(a), " new.txt ", False) == str(a / "new.txt") and project.make(str(a), "d1", True) and (a / "d1").is_dir()
    for bad in ("", " ", ".", "..", "a/b", "../x", "x\0y", "é" * 200, "x.txt"):
        with pytest.raises(project.Problem): project.make(str(a), bad, False)
        if bad != "x.txt":
            with pytest.raises(project.Problem): project.rename(str(a / "x.txt"), bad)
    with pytest.raises(project.Problem): project.rename(str(a / "x.txt"), "new.txt")                    # never over something else
    assert (a / "x.txt").read_text() == "x" and project.rename(str(a / "x.txt"), "y.txt") == str(a / "y.txt")
    # copies get a free name; moves never replace
    assert T(a / "y.txt", to=a)["done"][0][1].endswith("y (copy).txt") and T(a / "y.txt", to=a)["done"][0][1].endswith("y (copy 2).txt")
    (a / "b.tar.gz").write_text("z"); assert T(a / "b.tar.gz", to=a)["done"][0][1].endswith("b (copy).tar.gz")
    (a / "d1/y.txt").write_text("keep me"); r = T(a / "y.txt", to=a / "d1", move=True); assert r["done"] == [] and "already" in r["error"] and (a / "d1/y.txt").read_text() == "keep me" and (a / "y.txt").exists()
    for move in (True, False):
        r = T(a / "sub", to=a / "sub", move=move); assert "inside itself" in r["error"]; r = T(a, to=a / "sub", move=move); assert "inside itself" in r["error"]
    os.symlink(a / "sub", a / "link"); assert "inside itself" in T(a / "sub", to=a / "link")["error"]; r = T(a / "link", a / "dead", a / "sub", to=a / "d1"); assert not r["error"] and (a / "d1/link").is_symlink() and (a / "d1/dead").is_symlink() and (a / "d1/sub/deep.txt").read_text() == "d"
    r = T(a / "y.txt", a / "gone", a / "new.txt", to=a / "sub", move=True); assert len(r["done"]) == 1 and "any more" in r["error"] and (a / "new.txt").exists()      # says how far it got
    os.mkfifo(a / "pipe"); assert "normal file" in T(a / "pipe", to=a / "sub")["error"]
    monkeypatch.setenv("HOME", str(a))
    for p in ("/", str(a), str(a) + "/", str(a / "sub/..")):
        for f in (lambda: project.trash([p]), lambda: project.rename(p, "z")):
            with pytest.raises(project.Problem): f()
    (a / ".git").mkdir(); (a / ".git/deep").write_text(""); (a / ".hid").mkdir(); (a / ".hid/deep2").write_text(""); find = lambda w, h=False: [f["rel"] for f in project.search(str(a), w, h)["files"]]
    assert find("DEEP") == ["sub/deep.txt", "d1/sub/deep.txt"] or find("DEEP") == ["d1/sub/deep.txt", "sub/deep.txt"] or set(find("DEEP")) == {"sub/deep.txt", "d1/sub/deep.txt"}
    assert find("d1 deep") == ["d1/sub/deep.txt"] and ".hid/deep2" in find("deep", True) and not any(x.startswith(".git/") for x in find("deep", True)) and find("zzz") == []


@pytest.mark.skipif(sys.platform == "darwin" or not shutil.which("gio"), reason="no gio")
def test_real_trash_keeps_the_file(monkeypatch):
    import tempfile, pathlib
    with tempfile.TemporaryDirectory(dir=pathlib.Path(__file__).resolve().parent) as d:         # the real program, with a trash of its own on the same disk
        monkeypatch.setenv("XDG_DATA_HOME", d + "/data"); (f := pathlib.Path(d) / "-odd name.txt").write_text("back please"); project.trash([str(f)])
        assert not f.exists() and (pathlib.Path(d) / "data/Trash/files/-odd name.txt").read_text() == "back please"


def test_file_manager(ui):
    (ui.home / "bin/gio").write_text(GIO); (ui.home / "bin/gio").chmod(0o755); d = ui.home / "w"; (d / "src/in").mkdir(parents=True); (d / "docs").mkdir(); (d / "a.txt").write_text("A"); (d / "b.txt").write_text("B"); (d / "src/m.py").write_text("m")
    names = lambda: ui.js("return rows().map(r=>r.querySelector('span').textContent)"); R = lambda n: f"rows().find(r=>r.querySelector('span').textContent==={json.dumps(n)})"
    key = lambda k, **m: ui.js(f"document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{{key:{json.dumps(k)},bubbles:true,cancelable:true,...{json.dumps(m)}}}))")
    menu = lambda n, item: ui.js(f"{R(n)}.dispatchEvent(new MouseEvent('mouseup',{{button:2,bubbles:true}})); [...document.querySelectorAll('.popup button')].find(b=>b.firstChild.textContent==={json.dumps(item)}).click()")
    def name(s): ui.until("$('fname')"); ui.js(f"$('fname').value={json.dumps(s)}"); ui.js("$('fname').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}))")
    ui.do("cd ~/w"); ui.until("cur.place.cwd.endsWith('/w')"); ui.key("F", ctrlKey=True, shiftKey=True); ui.until("rows().length===4"); assert names() == ["docs", "src", "a.txt", "b.txt"]
    # new, with a name that's taken first
    ui.js(f"startNew(filesRoot,false)"); name("a.txt"); ui.until("$('fnews').textContent.includes('already')"); assert ui.js("return document.activeElement.id") == "fname"; ui.js("panelsSoon(); window.t0=Date.now()"); ui.until("Date.now()-t0>400 && $('fname').value==='a.txt'"); name("c.txt"); ui.until("doc && doc.path.endsWith('/c.txt') && doc.area"); assert (d / "c.txt").read_text() == ""
    menu("src", "New folder in here"); name("pkg"); ui.until(f"!naming && {R('pkg')}"); assert (d / "src/pkg").is_dir(); ui.js("startNew(filesRoot,true)"); ui.until("$('fname')"); ui.js("$('fname').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}))"); ui.until("!naming && !$('fname')")
    # rename the open file with unsaved work: it follows, and saving goes to the new name
    ui.js("doc.area.value='typed'; doc.area.oninput()"); ui.js(f"pick(filesRoot+'/c.txt'); {R('c.txt')}.focus()"); key("F2"); ui.until("$('fname')"); assert ui.js("return $('fname').value.slice($('fname').selectionStart,$('fname').selectionEnd)") == "c"; name("d.txt"); ui.until("doc.path.endsWith('/d.txt')")
    assert ui.js("return [document.querySelector('#view .phead b').textContent, dirty()]") == ["d.txt", True]; ui.js(f"trash([filesRoot+'/d.txt'])"); ui.until("$('fnews').textContent.includes('saved')"); assert (d / "d.txt").exists()
    ui.js("doc.area.dispatchEvent(new KeyboardEvent('keydown',{key:'s',ctrlKey:true,bubbles:true,cancelable:true}))"); ui.until("!dirty()"); assert (d / "d.txt").read_text() == "typed" and not (d / "c.txt").exists()
    # several at once: copy, cut and paste, trash
    ui.js(f"pick(filesRoot+'/a.txt'); pick(filesRoot+'/b.txt',{{shiftKey:true}}); {R('b.txt')}.focus()"); assert ui.js("return picked.size") == 2; key("c", ctrlKey=True); ui.js(f"{R('docs')}.focus()"); key("v", ctrlKey=True); ui.until("$('fnews').textContent==='Copied 2 items to docs.'"); assert (d / "docs/a.txt").read_text() == "A" and (d / "a.txt").exists()
    ui.js(f"pick(filesRoot+'/src/m.py'); {R('m.py')}.focus()"); key("x", ctrlKey=True); assert ui.js(f"return {R('m.py')}.classList.contains('cut')"); ui.js(f"{R('docs')}.focus()"); key("v", ctrlKey=True); ui.until("$('fnews').textContent.startsWith('Moved')"); assert (d / "docs/m.py").exists() and not (d / "src/m.py").exists() and ui.js("return clip") is None
    ui.js("pick(filesRoot+'/d.txt')"); ui.js(f"{R('d.txt')}.focus()"); key("Delete"); ui.until("$('fnews').textContent.includes('to the trash') && !doc && !right"); assert (ui.home / "bin/trashed/d.txt").read_text() == "typed"
    # drag and drop: moving onto something with the same name changes nothing
    drag = lambda a, b, ctrl=False: ui.js(f"const D=new DataTransfer(), E=(n,t)=>n.dispatchEvent(new DragEvent(t,{{dataTransfer:D,bubbles:true,cancelable:true,ctrlKey:{json.dumps(ctrl)}}})), a={a}; E(a,'dragstart'); const text=D.getData('text/plain'), b={b}; E(b,'dragover'); E(b,'drop'); E(a,'dragend'); return text")
    assert drag("rowOf(filesRoot+'/a.txt')", R("docs")).endswith("/w/a.txt "); ui.until("$('fnews').className==='err'"); assert (d / "a.txt").exists() and (d / "docs/a.txt").exists()
    drag(R("m.py"), "document.querySelector('#side .tree')"); ui.until("$('fnews').textContent==='Moved m.py to this folder.' && rowOf(filesRoot+'/m.py')"); assert (d / "m.py").exists(); drag(R("m.py"), R("src"), True); ui.until("$('fnews').textContent==='Copied m.py to src.'"); assert (d / "m.py").exists() and (d / "src/m.py").exists()
    # search, and what's found works like any other file
    ui.js("$('fileq').focus(); $('fileq').value='m.py'; $('fileq').oninput()"); ui.until("rows().length===2 && rows()[0].textContent==='m.py'"); assert names() == ["m.py", "src/m.py"] and ui.js("return document.activeElement.id") == "fileq"
    menu("src/m.py", "Rename"); name("n.py"); ui.until(f"!naming && {R('n.py')}"); assert (d / "src/n.py").exists() and ui.js("return $('fileq').value") == ""
    ui.js("pick(rows()[0].dataset.path); rows()[0].focus()"); key("ArrowDown"); assert ui.js("return lastPick===rows()[1].dataset.path && document.activeElement===rows()[1]")
    ui.do("cd docs"); ui.until("filesRoot.endsWith('/docs') && rows().length===2"); assert ui.js("return [picked.size, $('fnews').hidden]") == [0, True]
