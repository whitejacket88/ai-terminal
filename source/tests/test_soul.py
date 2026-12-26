"""soul.md: what every agent is told about the app, and the tools folder it points to."""
import json, os, pathlib, subprocess
import pytest
import agent, manager, soul

use_agent = pytest.mark.agent


@pytest.fixture
def home(tmp_path): soul.setup(tmp_path / "cfg"); yield tmp_path / "cfg"; soul.close()


def test_it_says_where_the_agent_is_and_where_the_tools_are(home):
    t = soul.text(); assert "Claude Terminal" in t and str(soul.TOOLS) in t and "cart" in t and "{tools}" not in t

def test_every_tool_has_a_readme_and_the_soul_points_to_them():
    assert (soul.TOOLS / "README.md").is_file(); index = (soul.TOOLS / "README.md").read_text()
    for d in (d for d in soul.TOOLS.iterdir() if d.is_dir() and d.name[0] not in "_."): assert (d / "README.md").is_file() and d.name in index, d

def test_you_can_change_it_and_go_back(home):
    soul.save("Call me Captain. Tools: {tools}"); assert soul.text() == f"Call me Captain. Tools: {soul.TOOLS}" and soul.load()["text"] == "Call me Captain. Tools: {tools}" and (home / "soul.md").stat().st_mode & 0o77 == 0
    soul.reset(); assert "Claude Terminal" in soul.text() and (home / "soul.before-reset.md").read_text().startswith("Call me Captain")
    soul.save("  "); assert soul.text() == "" and soul.arguments("claude") == []

def test_each_program_gets_it_its_own_way(home):
    soul.save('Say "hi"\n# and €'); c, x, g = (soul.arguments(p) for p in ("claude", "codex", "grok"))
    assert c == ["--append-system-prompt", soul.text()] and g == ["--rules", soul.text()] and x[0] == "-c"
    import tomllib; assert tomllib.loads(x[1])["developer_instructions"] == soul.text()

def test_your_own_codex_instructions_are_kept(home, tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path)); (tmp_path / "config.toml").write_text('developer_instructions = "Mine first."\n')
    import tomllib; t = tomllib.loads(soul.arguments("codex")[1])["developer_instructions"]; assert t.startswith("Mine first.") and "Claude Terminal" in t


def launch_fake(ui, name): f = soul.RUN / "bin" / name; f.write_text(f'#!/bin/bash\n[ "$1" = login ] && exit 0\nprintf "%s\\n" "$@" > "$HOME/got-{name}"\n'); f.chmod(0o755)
def got(ui, name):
    f = ui.home / f"got-{name}"
    for _ in range(200):
        if f.exists() and f.read_text(): return f.read_text()
        ui.js("return 1")
    return ""

def test_agents_opened_from_the_menu_get_it(ui):
    for n in ("claude", "codex", "grok"): launch_fake(ui, n); ui.js(f"launch('{n}')"); assert "Claude Terminal" in got(ui, n) and "cart" in got(ui, n), n

def test_agents_you_type_yourself_get_it_too(ui):
    for n in ("claude", "codex", "grok"): launch_fake(ui, n)        # all of them first: zsh remembers where programs are
    for n in ("claude", "codex", "grok"):
        ui.do(n); assert "Claude Terminal" in got(ui, n), n
    ui.do("claude 'fix it now'"); assert "Claude Terminal" in got(ui, "claude") and "fix it now" in got(ui, "claude")
    ui.do("claude mcp list"); assert got(ui, "claude") == "mcp\nlist\n"                # its own commands stay as they are

@use_agent
def test_the_agent_in_the_conversation_gets_your_version(ui):
    soul.save("The secret word is plum."); ui.put("# say hi"); ui.key("Enter"); ui.until("cur.pending"); assert "The secret word is plum." in (ui.home / "args").read_text()

def test_codex_and_ollama_in_the_conversation_get_it(home):
    soul.save("The secret word is plum."); assert "plum" in agent.guide({"rules": ["be kind"]}) and "be kind" in agent.guide({"rules": ["be kind"]})

def test_it_can_be_edited_in_the_settings(ui):
    ui.js("openSettings('soul')"); ui.until("$('soultext') && $('soultext').value.includes('Claude Terminal')")
    ui.js("$('soultext').value='New words'; $('soultext').onchange()"); ui.until("$('soulnews').textContent.includes('Saved')"); assert soul.text() == "New words"
    ui.js("$('soulreset').click()"); assert soul.text() == "New words"; ui.js("$('soulreset').click()"); ui.until("$('soultext').value.includes('Claude Terminal')")

def test_reading_the_tools_and_driving_the_cart_needs_no_question(home, tmp_path):
    s = {"commands": set(), "tools": set(), "edits": False}; d = lambda n, g: agent.decide(n, g, {}, str(tmp_path), s); sh = lambda c: d("Bash", {"command": c})
    assert d("Read", {"file_path": str(soul.TOOLS / "README.md")}) == "allow" and d("Read", {"file_path": "/etc/hosts"}) == "ask"
    for c in ("cart open 3000", "cart click 'Sign in'", "cart help", "cart picture"): assert sh(c) == "allow", c
    for c in ("cart open 3000; make", "cart read > x", "cart type a $(make)", "cartx", "cart picture /etc/x.png", "./cart open 1"): assert sh(c) == "ask", c
    assert manager.rule("Bash", {"command": "cart picture ../x.png"}, str(tmp_path))[0] == "block" and not manager.judged("Bash", {"command": "cart open 3000"}, str(tmp_path))

def test_a_claude_conversation_that_goes_on_is_told_too(home, tmp_path):
    """Claude Code keeps the instructions a conversation began with, so a resumed one needs it from a hook."""
    for prefs in ({}, {"workspace": str(tmp_path)}):
        soul.save("The word is plum."); (tmp_path / "p").mkdir(exist_ok=True); h = json.loads(manager.own_tab("claude", prefs, str(tmp_path / "p"), "/c")[1])["hooks"]["SessionStart"][0]
        assert h["matcher"] == "resume|fork" and subprocess.run(h["hooks"][0]["command"], shell=True, capture_output=True, text=True).stdout == "The word is plum."
        soul.save("Now it is pear."); assert "pear" in subprocess.run(h["hooks"][0]["command"], shell=True, capture_output=True, text=True).stdout

def test_a_claude_you_type_yourself_is_told_when_it_goes_on(ui):
    launch_fake(ui, "claude"); ui.do("claude --resume"); t = got(ui, "claude"); f = t.split("--settings\n")[1].split("\n")[0]; assert "SessionStart" in pathlib.Path(f).read_text() and "--resume" in t
    ui.do("claude --settings mine.json"); assert got(ui, "claude").count("--settings") == 1

def test_the_built_in_browser_is_the_side_cart(home): assert "built-in browser" in soul.text()
