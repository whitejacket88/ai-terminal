"""The workspace: its projects in the file panel, and agents that start inside a project."""
import json, os, pathlib
import pytest
import main, providers

use_agent = pytest.mark.agent
LABEL = "return cur.label.textContent"


@pytest.fixture
def ws(ui):
    """A workspace with two projects, and a fake program for each AI that says where it was started."""
    d = pathlib.Path(os.path.realpath(ui.home)) / "Projects"
    for p in ("alpha/src", "beta", ".hidden"): (d / p).mkdir(parents=True)
    (d / "loose.txt").write_text("x")
    for n in ("codex", "grok"):
        f = ui.home / "bin" / n; f.write_text(f'#!/bin/bash\n[ "$1" = login ] && exit 0\necho "{n} $*"; pwd > "$HOME/started-{n}"; sleep 30\n'); f.chmod(0o755)
    ui.js("bridge.findModels()"); ui.until("found.some(p=>p.provider==='grok' && !p.note) && found.some(p=>p.provider==='codex' && !p.note)")
    ui.js(f"put('workspace', {json.dumps(str(d))})")
    return d


def go(ui, path): ui.do(f"cd '{path}'"); ui.until(f"cur.place.cwd==={json.dumps(str(path))}")
def launch(ui, name): ui.js(f"newMenu().find(i=>i && i.text && i.text.startsWith({json.dumps(name)})).run()")
def pick(ui, text): ui.until("pal"); ui.js(f"$('pq').value={json.dumps(text)}; $('pq').oninput(); $('pq').onkeydown(new KeyboardEvent('keydown',{{key:'Enter'}}))")
def started(ui, n):
    f = ui.home / f"started-{n}"; ui.until("cur.agent"); 
    for _ in range(100):
        if f.exists() and f.read_text(): return f.read_text().strip()
        ui.js("return 1"); import time; time.sleep(.03)
    return "never started"


def test_choosing_a_workspace_lists_its_projects(ui, ws):
    ui.js("put('workspace', '')"); ui.js("toggleLeft('files')"); ui.until("$('wsbar')")
    assert "Choose" in ui.js("return $('wsbar').textContent")
    ui.win.bridge.folderPicked.emit(str(ws)); ui.until("document.querySelectorAll('#side .project').length===2")
    assert ui.js("return [...document.querySelectorAll('#side .project')].map(b=>b.dataset.path)") == [str(ws / "alpha"), str(ws / "beta")]
    assert json.loads((ui.home / "cfg/settings.json").read_text())["workspace"] == str(ws)


def test_clicking_a_project_opens_it_in_this_tab(ui, ws):
    ui.js("toggleLeft('files')"); ui.until("$('wsbar')"); ui.js("$('wsbar').querySelector('button').click()")
    ui.until("document.querySelector('#side .project')"); ui.js("document.querySelector('#side .project').click()")
    ui.until(f"cur.place.cwd==={json.dumps(str(ws / 'alpha'))} && document.querySelector('#side .tree .file')?.dataset.path==={json.dumps(str(ws / 'alpha/src'))}")      # the old folder's files can still show for a moment


def test_new_project_makes_a_folder_and_opens_it(ui, ws):
    ui.js("toggleLeft('files'); showProjects()"); ui.until("$('newproject')"); ui.js("$('newproject').click()"); pick(ui, "gamma")
    ui.until(f"cur.place.cwd==={json.dumps(str(ws / 'gamma'))}"); assert (ws / "gamma").is_dir()


@pytest.mark.parametrize("name,program", [("Claude", "claude"), ("Codex", "codex"), ("Grok", "grok")])
def test_every_program_can_be_launched_from_the_menu(ui, ws, name, program):
    assert ui.js(f"const i=newMenu().find(i=>i && i.text && i.text.startsWith('{name}')); return !!i && !i.off")


def test_in_a_project_an_agent_starts_in_its_main_folder(ui, ws):
    go(ui, ws / "alpha/src"); launch(ui, "Codex")
    assert started(ui, "codex") == str(ws / "alpha") and "alpha" in ui.js(LABEL) and not ui.js("return !!pal")


def test_outside_a_project_it_asks_and_can_use_an_existing_one(ui, ws):
    launch(ui, "Grok"); ui.until("pal")
    assert ui.js("return tabs.size") == 1 and ui.js("return pal.now.map(x=>x.text)") == ["alpha", "beta"]
    pick(ui, "beta"); assert started(ui, "grok") == str(ws / "beta")


def test_outside_a_project_a_new_name_makes_one(ui, ws):
    launch(ui, "Grok"); pick(ui, "delta"); assert started(ui, "grok") == str(ws / "delta")


def test_leaving_the_question_launches_nothing(ui, ws):
    launch(ui, "Grok"); ui.until("pal"); ui.js("$('pq').onkeydown(new KeyboardEvent('keydown',{key:'Escape'}))")
    assert ui.js("return [tabs.size, !!pal]") == [1, False] and not (ui.home / "started-grok").exists()


def test_a_bad_project_name_is_refused(ui, ws):
    launch(ui, "Grok"); pick(ui, "../out"); ui.js("return 1")
    ui.until("cur && document.body.textContent.includes('can’t be used') || document.body.textContent.includes(\"can't be used\")")
    assert ui.js("return tabs.size") == 1 and not (ws.parent / "out").exists()


def test_without_a_workspace_an_agent_starts_where_you_are(ui, ws):
    ui.js("put('workspace', '')"); go(ui, ws / "alpha/src"); launch(ui, "Codex"); assert started(ui, "codex") == str(ws / "alpha/src")


@use_agent
def test_the_agent_in_the_conversation_asks_for_a_project_too(ui, ws):
    ui.put("# say hi"); ui.key("Enter"); ui.until("pal"); assert ui.js("return !!cur.ask") is False
    pick(ui, "beta"); ui.until("cur.pending")
    a = next(iter(ui.win.bridge.agents.values())); assert a.cwd == str(ws / "beta")
    assert "beta" in ui.js("return cur.answer.el.querySelector('.who').textContent")
    ui.js("decide(cur, true)"); ui.until(f"!cur.ask && cur.place.cwd==={json.dumps(str(ws / 'beta'))}")      # the terminal went along


@use_agent
def test_leaving_the_question_gives_the_text_back(ui, ws):
    ui.put("# say hi"); ui.key("Enter"); ui.until("pal"); ui.js("closePalette()"); assert ui.js("return [box.value, !!cur.ask]") == ["# say hi", False]


@use_agent
def test_the_conversation_works_in_the_projects_main_folder(ui, ws):
    go(ui, ws / "alpha/src"); ui.put("# say hi"); ui.key("Enter"); ui.until("cur.pending")
    a = next(iter(ui.win.bridge.agents.values())); assert a.cwd == str(ws / "alpha")
    said = (ui.home / "bin/fake_agent.said").read_text(); assert f"Folder: {ws / 'alpha/src'}" in said and f"Project folder: {ws / 'alpha'}" in said


@use_agent
def test_going_to_another_project_starts_a_new_agent_there(ui, ws):
    go(ui, ws / "alpha"); ui.put("# say hi"); ui.key("Enter"); ui.until("cur.pending"); ui.js("decide(cur, true)"); ui.until("!cur.ask")
    go(ui, ws / "beta"); ui.put("# say hi"); ui.key("Enter"); ui.until("cur.pending")
    assert [a.cwd for a in ui.win.bridge.agents.values()] == [str(ws / "beta")]


def test_paths_are_short_in_your_own_home(ui): assert ui.js("return home()") == str(pathlib.Path.home())


def test_the_ai_is_told_the_right_system(monkeypatch):
    monkeypatch.setattr(providers.system, "MAC", True); assert "macOS" in providers.build_prompt([], "x", {}) and "Linux" not in providers.build_prompt([], "x", {})
    monkeypatch.setattr(providers.system, "MAC", False); assert "Linux" in providers.build_prompt([], "x", {})


def test_new_project_never_opens_one_with_a_similar_name(ui, ws):
    ui.js("toggleLeft('files'); showProjects()"); ui.until("$('newproject')"); ui.js("$('newproject').click()"); pick(ui, "alp")
    ui.until(f"cur.place.cwd==={json.dumps(str(ws / 'alp'))}"); assert (ws / "alp").is_dir()


def rows(ui): return ui.js("return [...document.querySelectorAll('#side .tree .file')].map(r=>r.dataset.path)")

def test_files_shows_the_folder_of_a_tab_that_runs_an_agent(ui, ws):     # it stayed on whatever was there, such as your notes
    go(ui, ws / "alpha"); launch(ui, "Codex"); assert started(ui, "codex") == str(ws / "alpha")
    ui.js("toggleLeft('notes')"); ui.until("$('noteq')"); ui.js("$('h-files').click()")
    ui.until(f"!$('noteq') && document.querySelector('#side .tree .file')?.dataset.path==={json.dumps(str(ws / 'alpha/src'))}")


def test_files_shows_what_an_agent_makes_by_itself(ui, ws):              # nobody ran a command here
    go(ui, ws / "alpha"); launch(ui, "Codex"); started(ui, "codex"); ui.js("toggleLeft('files')"); ui.until("document.querySelector('#side .tree .file')")
    (ws / "alpha/server.js").write_text("x"); ui.until("[...document.querySelectorAll('#side .file')].some(r=>r.dataset.path.endsWith('/alpha/server.js'))")
    ui.js(f"openRow({json.dumps(str(ws / 'alpha/src'))}, true)"); ui.until("openDirs.size===1"); (ws / "alpha/src/in.txt").write_text("x"); ui.until("[...document.querySelectorAll('#side .file')].some(r=>r.dataset.path.endsWith('/src/in.txt'))")
    ui.js("showProjects()"); ui.until("$('newproject')"); (ws / "omega").mkdir(); ui.until("[...document.querySelectorAll('#side .project')].some(r=>r.dataset.path.endsWith('/omega'))")


def test_files_leaves_you_alone_when_nothing_changed(ui, ws):            # no redraw under your mouse, and never while you type a name
    go(ui, ws / "alpha"); ui.js("toggleLeft('files')"); ui.until("document.querySelector('#side .tree .file')"); import time; end = time.time() + 1
    while time.time() < end: ui.js("return 1")                         # the cd itself draws once more
    ui.js("window.R=document.querySelector('#side .tree'); window.D=0; const f=drawFiles; drawFiles=()=>{D++; return f()}"); end = time.time() + 4
    while time.time() < end: ui.js("return 1")
    assert ui.js("return D===0 && R===document.querySelector('#side .tree')")
    ui.js("startNew(filesRoot, false)"); ui.until("$('fname')"); ui.js("$('fname').value='half'"); (ws / "alpha/other.txt").write_text("x"); end = time.time() + 3.5
    while time.time() < end: ui.js("return 1")
    assert ui.js("return $('fname') && $('fname').value") == "half"
