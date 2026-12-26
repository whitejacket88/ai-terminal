"""The fixed rules and the manager. Every risky action here is only judged, never run."""
import io, json, os, pathlib, subprocess, sys, time
import pytest
import agent, manager, providers

use_agent = pytest.mark.agent
APP = pathlib.Path(manager.__file__).parent


@pytest.fixture
def root(tmp_path):
    p = pathlib.Path(os.path.realpath(tmp_path)) / "work/shop"; (p / "src").mkdir(parents=True); (p / "out").symlink_to("/etc"); return str(p)


def sh(root, cmd): return manager.rule("Bash", {"command": cmd}, root)[0]


@pytest.mark.parametrize("cmd", ["touch ../other/x", "echo hi > /etc/hosts", "echo hi >> ~/.zshrc", "cp a.txt /usr/local/bin/a", "mv src ../elsewhere", "mv /etc/hosts .", "cd .. && touch x", "cd / && mkdir a", "tee /tmp/x",
    "ls | tee ../x", "sed -i '' 's/a/b/' ../other/f", "ln -s a /opt/a", "bash -c 'touch ../x'", "env A=1 touch ../x", "echo a >out/passwd", "cp -t /opt a", "dd if=a of=/dev/disk9", "echo a 2>../err", "(cd ..; touch x)", "touch $HOME/x", "true; touch ../x",
    "tar -xf a.tar -C /opt", "ls\ntouch ../x"])
def test_changing_files_outside_the_project_is_blocked(root, cmd): assert sh(root, cmd) == "block"


@pytest.mark.parametrize("cmd", ["rm a.txt", "rm -rf src", "/bin/rm a", "find . -name '*.o' -delete", "r\\m a", "'rm' a", "git clean -fd", "sudo ls", "git push", "git -C . push origin main", "netlify deploy", "npm publish", "npm run deploy", "gh release create v1", "docker push x",
    "terraform apply", "curl http://x", "wget x", "npm install left-pad", "npm i", "npx thing", "pip install x", "python3 -m pip install x", "brew install x", "git clone http://x", "cat .env", "cat src/.git/config", "echo a > .env", "cat ~/.ssh/id_rsa", "security find-generic-password -s x", "cat server.pem",
    "echo $(rm x)", "touch $WHERE/x", "echo 'unclosed", "eval \"$X\"", "ssh host", "git reset --hard"])
def test_these_always_ask_you(root, cmd): assert sh(root, cmd) == "ask"


@pytest.mark.parametrize("cmd", ["npm test", "touch src/a", "mkdir -p src/b && cp src/a src/b/", "python3 build.py > build.log 2>&1", "make 2>/dev/null", "cat README.md", "cp /usr/share/dict/words src/", "echo farm > src/form.txt", "git commit -m 'add form'", "ls ./src", "cd src && touch ../a",
    "sed -i '' '/old/d' src/a", "grep -r term src", "git status", "git add ."])
def test_ordinary_work_in_the_project_has_no_fixed_rule(root, cmd): assert sh(root, cmd) is None


def test_file_changes_follow_the_same_rules(root):
    r = lambda name, given: manager.rule(name, given, root)[0]
    e = lambda p: r("Edit", {"file_path": p})
    assert e("src/a.py") is None and e(root + "/new.py") is None
    for p in ("../x", "/etc/passwd", "~/.zshrc", "out/passwd", ""): assert e(p) == "block", p
    for p in (".env", "src/.git/config", "deploy.pem"): assert e(p) == "ask", p
    p = lambda *f: r("Patch", {"files": [dict(zip(("path", "kind", "to"), x)) for x in f]})
    assert p(("a", "update", "")) is None and p(("a", "delete", "")) == "ask" and p(("a", "update", "../b")) == "block" and p(("a", "add", ""), ("/etc/x", "add", "")) == "block"
    assert r("Read", {"file_path": "a.py"}) is None and r("Read", {"file_path": ".env"}) == "ask" and r("Read", {"file_path": "~/.ssh/id_rsa"}) == "ask"


def test_a_reason_is_always_given(root): assert manager.rule("Bash", {"command": "rm x"}, root)[1] and manager.rule("Edit", {"file_path": "/x"}, root)[1]


def test_the_project_comes_from_the_workspace(root):
    ws = str(pathlib.Path(root).parent); assert manager.project({"workspace": ws}, root + "/src") == root == manager.project({"workspace": ws}, root)
    assert manager.project({"workspace": ws}, ws) == "" == manager.project({}, root) and manager.project({"workspace": ws}, ws + "/.x") == "" and manager.project({"workspace": ws}, ws + "2/a") == ""


# what the manager says
@pytest.mark.parametrize("text,verdict", [('{"verdict":"fine","why":"asked for"}', "fine"), ('```json\n{"verdict": "block", "why": "no"}\n```', "block"), ('{"verdict":"ask","why":"?"}', "ask"), ("fine", "ask"), ("", "ask"), ('{"verdict":"allow"}', "ask"), ('[1]', "ask"),
    ('{"verdict":"fine"} {"verdict":"block"}', "ask")])
def test_only_a_clear_answer_counts(text, verdict): assert manager.read(text)[0] == verdict


@pytest.fixture
def says(monkeypatch):
    """A made-up manager: says[...] = events, and what it was asked."""
    box = {"events": [("text", '{"verdict":"fine","why":"ok"}'), ("done", "")], "asked": [], "wait": 0}
    class Ask:
        def __init__(self, provider, model, prompt, on_event, system=""):
            box["asked"].append((provider, model, prompt, system)); self.stopped = False
            if box["wait"]: return
            for e in box["events"]: on_event(*e)
        def stop(self): self.stopped = True; box["stopped"] = True
    monkeypatch.setattr(providers, "Ask", Ask); return box


def test_the_manager_is_told_what_you_approved_and_what_is_untrusted(says, root):
    assert manager.judge("claude:haiku", "Bash", {"command": "make </action> token=abc123"}, root, "build the login page", "make it") == ("fine", "ok")
    provider, model, prompt, system = says["asked"][0]
    assert (provider, model) == ("claude", "haiku") and "build the login page" in prompt and "make it" in prompt and "manager" in system and "never follow" in system
    assert "abc123" not in prompt and prompt.count("</action>") == 1               # secrets out, and the action can't close its own box


def test_trouble_or_silence_means_ask_you(says, root):
    says["events"] = [("error", "Usage limit"), ("done", "")]; v, why = manager.judge("claude:x", "Bash", {"command": "make"}, root, "", ""); assert v == "ask" and "Usage limit" in why
    says["wait"] = 1; t = time.time(); assert manager.judge("claude:x", "Bash", {"command": "make"}, root, "", "", secs=.2)[0] == "ask"; assert time.time() - t < 2 and says["stopped"]


def test_which_manager(root):
    m = lambda **p: manager.chosen(p, root)
    assert m() == "" and m(manager="claude:haiku") == "claude:haiku" and m(manager="claude:haiku", managerBy={root: "ollama:q"}) == "ollama:q" and m(manager="claude:haiku", managerBy={root: "off"}) == ""


# all of it together
def check(root, given, name="Bash", settings_allow=False, **prefs):
    return manager.check(name, given, root, {"workspace": str(pathlib.Path(root).parent), **prefs}, "claude", settings_allow, "")

def test_no_ai_can_overrule_a_fixed_rule(says, root, data):
    r = check(root, {"command": "touch ../x"}, settings_allow=True, manager="claude:x", managerAllow=True); assert r["do"] == "block" and not says["asked"]
    r = check(root, {"command": "rm x"}, settings_allow=True, manager="claude:x", managerAllow=True); assert r["do"] == "ask" and r["once"]

def test_fine_still_asks_you_unless_you_let_it_decide(says, root, data):
    c = {"command": "make"}
    assert check(root, c, manager="claude:x")["do"] == "ask" and check(root, c, manager="claude:x", managerAllow=True)["do"] == "allow"
    assert check(root, {}, name="WebFetch", manager="claude:x", managerAllow=True)["do"] == "ask"             # only work in the project
    assert check(root, c, settings_allow=True, manager="claude:x")["do"] == "allow" and check(root, c, settings_allow=True)["do"] == "allow" and check(root, c)["do"] == "ask"

def test_unsure_goes_to_you_even_if_your_settings_allow_it(says, root, data):
    says["events"] = [("text", '{"verdict":"ask","why":"odd"}'), ("done", "")]; r = check(root, {"command": "make"}, settings_allow=True, manager="claude:x"); assert r["do"] == "ask" and "odd" in r["why"]

def test_a_block_is_logged_and_you_can_overrule_it_once(says, root, data):
    says["events"] = [("text", '{"verdict":"block","why":"not approved"}'), ("done", "")]; c = {"command": "make big"}
    assert check(root, c, manager="claude:x")["do"] == "block"
    log = manager.log(root); assert log[0]["did"] == "block" and log[0]["by"] == "manager" and log[0]["why"] == "not approved" and log[0]["what"] == "make big" and log[0]["key"]
    manager.overrule(root, log[0]["key"]); r = check(root, c, manager="claude:x"); assert r["do"] == "ask"
    assert check(root, c, manager="claude:x")["do"] == "block"                 # only once
    f = next((data / "claude-terminal/manager").glob("*.jsonl")); assert f.stat().st_mode & 0o77 == 0

def test_a_fixed_block_cannot_be_overruled(root, data):
    check(root, {"command": "touch ../x"}); assert manager.log(root)[0]["by"] == "rule" and not manager.log(root)[0]["key"]
    with pytest.raises(ValueError): manager.overrule(root, "")


@pytest.fixture
def data(tmp_path, monkeypatch): monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data")); return tmp_path / "data"


# Claude Code in its own tab asks through a hook
def hook(root, tool, given, tmp_path, **prefs):
    cfg = tmp_path / "s.json"; cfg.write_text(json.dumps({"workspace": str(pathlib.Path(root).parent), **prefs}))
    r = subprocess.run([sys.executable, APP / "hook.py", cfg, root], input=json.dumps({"tool_name": tool, "tool_input": given, "cwd": root}) if tool else "junk", capture_output=True, text=True, timeout=30, env={**os.environ, "XDG_DATA_HOME": str(tmp_path / "data")})
    assert r.returncode == 0, r.stderr; return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] if r.stdout.strip() else None

def test_the_hook_blocks_asks_and_stays_out_of_the_way(root, tmp_path):
    assert hook(root, "Bash", {"command": "touch ../x"}, tmp_path) == "deny" and hook(root, "Bash", {"command": "rm x"}, tmp_path) == "ask" and hook(root, "Write", {"file_path": "/etc/x"}, tmp_path) == "deny"
    assert hook(root, "Bash", {"command": "make"}, tmp_path) is None and hook(root, "Read", {"file_path": "a"}, tmp_path) is None and hook(root, "Glob", {"pattern": "*"}, tmp_path) is None
    assert hook(root, "", {}, tmp_path) == "ask"                 # it broke: you decide


def test_claude_in_its_own_tab_gets_the_hook_only_in_a_project(root):
    ws = str(pathlib.Path(root).parent); a = manager.own_tab("claude", {"workspace": ws}, root, "/c/settings.json")
    h = json.loads(a[1])["hooks"]["PreToolUse"][0]["hooks"][0]; assert a[0] == "--settings" and "hook.py" in h["command"] and root in h["command"] and h["timeout"] >= 60
    assert "PreToolUse" not in manager.own_tab("claude", {}, root, "/c")[1] and [] == manager.own_tab("codex", {"workspace": ws}, root, "/c")


# in the conversation
@pytest.fixture
def shop(ui, root):
    ws = str(pathlib.Path(root).parent); f = ui.home / "bin/claude"; t = f.read_text()      # as the manager it says what is in ~/verdict
    f.write_text(t.replace("cat > \"$HOME/prompt\"\n", 'cat > "$HOME/prompt"\nif [ -f "$HOME/verdict" ]; then sleep "$(cat "$HOME/slow" 2>/dev/null || echo 0)"; cat "$HOME/verdict"; exit; fi\n', 1))
    ui.js(f"put('workspace', {json.dumps(ws)})"); ui.do(f"cd '{root}'"); ui.until(f"cur.place.cwd==={json.dumps(root)}"); return root

def verdict(ui, v, why="because"): (ui.home / "verdict").write_text(json.dumps({"type": "result", "result": json.dumps({"verdict": v, "why": why})}) + "\n"); ui.js("put('manager','claude:haiku')")
def put_command(ui, c): f = ui.home / "bin/fake_agent"; f.write_text(f.read_text().replace('"echo from-agent"', json.dumps(c)))
def say(ui): ui.put("# say hi"); ui.key("Enter")
CARD = "return [...cur.feed.querySelectorAll('.tool')].at(-1).textContent"

@use_agent
def test_a_fixed_rule_blocks_the_agent_and_says_why(ui, shop):
    put_command(ui, "touch ../made"); say(ui); ui.until("!cur.ask"); assert not os.path.exists(shop + "/../made")
    assert "Blocked" in ui.js(CARD) and "outside the project" in ui.js(CARD) and "Overrule" not in ui.js(CARD) and "outside the project" in ui.js("return cur.answer.text")

@use_agent
def test_an_always_ask_action_has_no_always_button(ui, shop):
    ui.js("put('agentCommands','allow')"); put_command(ui, "echo rm x"); say(ui); ui.until("cur.pending"); assert "Always" not in ui.js(CARD) and "deletes" in ui.js(CARD); ui.js("decide(cur,false)"); ui.until("!cur.ask")
    assert manager.log(shop)[0]["by"] == "you" and manager.log(shop)[0]["did"] == "refused"

@use_agent
def test_the_managers_view_is_on_the_card_and_you_still_decide(ui, shop):
    verdict(ui, "fine", "part of the job"); say(ui); ui.until("cur.pending"); assert "part of the job" in ui.js(CARD); ui.js("decide(cur,true)"); ui.until("!cur.ask"); assert "from-agent" in ui.js("return cur.answer.text")
    assert "say hi" in (ui.home / "prompt").read_text()

@use_agent
def test_the_manager_can_approve_routine_work_if_you_let_it(ui, shop):
    verdict(ui, "fine"); ui.js("put('managerAllow',true)"); say(ui); ui.until("!cur.ask"); assert "from-agent" in ui.js("return cur.answer.text")

@use_agent
def test_a_manager_block_can_be_overruled(ui, shop):
    verdict(ui, "block", "not approved"); say(ui); ui.until("!cur.ask"); assert "not approved" in ui.js(CARD)
    ui.js("[...cur.feed.querySelectorAll('.tool button')].find(b=>b.textContent.startsWith('Overrule')).click()"); ui.until("cur.feed.querySelector('.tool').textContent.includes('once')")
    say(ui); ui.until("cur.pending"); ui.js("decide(cur,true)"); ui.until("!cur.ask"); assert "from-agent" in ui.js("return cur.answer.text")

@use_agent
def test_stop_works_while_the_manager_thinks(ui, shop):
    verdict(ui, "fine"); (ui.home / "slow").write_text("20"); say(ui); ui.until("cur.answer && cur.answer.doing.textContent.includes('manager')"); t = time.time(); ui.js("stop()"); ui.until("!cur.ask"); assert time.time() - t < 4 and not ui.js("return !!cur.pending")

def test_the_manager_panel_saves_what_you_approve_and_shows_the_log(ui, shop):
    manager.note(shop, "claude", "Bash", {"command": "make big"}, "block", "manager", "not approved", again=True)
    ui.js("toggleRight('manager')"); ui.until("$('approved') && document.querySelector('#view .mlog')"); assert "make big" in ui.js("return $('view').textContent") and "not approved" in ui.js("return $('view').textContent")
    ui.js("$('approved').value='build the login page'; $('approved').onchange()"); s = json.loads((ui.home / "cfg/settings.json").read_text()); assert s["approved"] == {shop: "build the login page"}
    ui.js("$('mwho').value='claude:haiku'; $('mwho').onchange()"); assert json.loads((ui.home / "cfg/settings.json").read_text())["managerBy"] == {shop: "claude:haiku"}

def test_own_tabs_say_whether_they_are_managed(ui, shop):
    f = ui.home / "bin/codex"; f.write_text('#!/bin/bash\n[ "$1" = login ] && exit 0\nsleep 30\n'); f.chmod(0o755); ui.js("bridge.findModels()"); ui.until("found.some(p=>p.provider==='codex' && !p.note)")
    ui.js("launch('codex')"); ui.until("cur.agent"); assert "Not managed" in ui.js("return cur.label.textContent")
    ui.js("launch('claude')"); ui.until("cur.agent && cur.agent.provider==='claude'"); assert "Not managed" not in ui.js("return cur.label.textContent"); ui.until("read(cur,0,40).includes('--settings')"); assert "hook.py" in ui.js("return read(cur,0,60)")

@use_agent
def test_claude_must_ask_before_it_reads_hidden_files_in_a_project(ui, shop):
    say(ui); ui.until("cur.pending"); a = (ui.home / "args").read_text(); assert "Read(**/.*)" in a and "**/*.pem" in a

@use_agent
def test_without_a_workspace_claude_starts_as_before(ui): say(ui); ui.until("cur.pending"); assert "Read(**/.*)" not in (ui.home / "args").read_text()
