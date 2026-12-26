import os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "app"))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
os.environ.pop("NO_COLOR", None)
import json, time
import pytest
from PyQt6.QtWidgets import QApplication
import main, providers, system
system.no_dock_icon()


def pytest_configure(config):
    config.addinivalue_line("markers", "classic: use the shell's own prompt")
    config.addinivalue_line("markers", "agent: let the AI use tools")


FAKE = r'''#!/bin/bash
[ "$1" = auth ] && exit 0
[ "$1" = -p ] || { echo "AGENT $*"; sleep 1; exit 3; }
case " $* " in *" --input-format "*) echo "$*" > "$HOME/args"; exec python3 "$HOME/bin/fake_agent";; esac
cat > "$HOME/prompt"
printf '%s\n' '{"type":"stream_event","event":{"delta":{"type":"text_delta","text":"Lists them. <img src=x onerror=alert(1)>\n```sh\necho one\necho \"two\"; touch ran\u001b[201~\n```\n"}}}'
'''


AGENT = r'''
import json, sys, subprocess
def out(o): print(json.dumps(o), flush=True)
def text(s): out({"type":"stream_event","event":{"type":"content_block_start","content_block":{"type":"text"}}}); out({"type":"stream_event","event":{"delta":{"type":"text_delta","text":s}}})
n = 0
def tool(name, given):
    global n; n += 1; i = f"t{n}"
    out({"type":"assistant","message":{"content":[{"type":"tool_use","id":i,"name":name,"input":given}]}})
    out({"type":"control_request","request_id":"r"+i,"request":{"subtype":"can_use_tool","tool_name":name,"input":given,"tool_use_id":i}})
    for line in sys.stdin:
        o = json.loads(line)
        if o["type"] == "control_response": break
        if o["type"] == "control_request" and o["request"]["subtype"] == "interrupt": return None
    a = o["response"]["response"]; ok = a["behavior"] == "allow"; res = a.get("message", "done")
    if ok and name == "Bash": res = subprocess.run(a["updatedInput"]["command"], shell=True, capture_output=True, text=True).stdout
    out({"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":i,"content":res,"is_error":not ok}]}})
    return res
for line in sys.stdin:
    o = json.loads(line)
    if o["type"] == "control_request": open("/tmp/none","a") if 0 else None; out({"type":"control_response","response":{}}); print(json.dumps(o["request"]), file=open(__file__+".ctl","a")); continue
    if o["type"] != "user": continue
    out({"type":"system","subtype":"init","session_id":"sess-1"})
    q = o["message"]["content"]; print(q, file=open(__file__+".said","a"))
    text("Let me **look**. <img src=x onerror=alert(1)>")
    if "edit" in q: res = tool("Edit", {"file_path":"a.txt","old_string":"one\ntwo","new_string":"one\n2"})
    else: res = tool("Bash", {"command":"echo from-agent","description":"Say hi"})
    if res is not None: text("Result: " + res + "\n```sh\necho next\n```")
    out({"type":"result","subtype":"success" if res is not None else "error_during_execution","is_error":res is None,"result":""})
'''


SHELL = os.environ.get("CT_TEST_SHELL") or ("/bin/zsh" if system.MAC else "/bin/bash")
ZSH = SHELL.endswith("zsh")


@pytest.fixture(autouse=True)
def no_real_trash(monkeypatch): monkeypatch.setattr(system, "TRASH", ["gio", "trash", "--"])      # the tests bring their own gio


@pytest.fixture(scope="module")
def qapp(): yield QApplication.instance() or QApplication(["claude-terminal"])


@pytest.fixture
def ui(qapp, tmp_path, monkeypatch, request):
    classic = bool(request.node.get_closest_marker('classic'))
    (tmp_path / "bin").mkdir(); f = tmp_path / "bin/claude"; f.write_text(FAKE); (tmp_path / 'bin/fake_agent').write_text(AGENT); f.chmod(0o755)
    # the two Kali habits that break simple shell integrations
    (tmp_path / ".bashrc").write_text("PS1='\\n$ '\nPROMPT_COMMAND='PROMPT_COMMAND=echo'\n")
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.setenv("SHELL", SHELL); monkeypatch.delenv("ZDOTDIR", raising=False); monkeypatch.delenv("HISTFILE", raising=False); monkeypatch.delenv("XDG_DATA_HOME", raising=False); monkeypatch.setenv("GH_CONFIG_DIR", str(tmp_path / "gh"))
    for k in ("GH_TOKEN", "GITHUB_TOKEN"): monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PATH", f"{tmp_path}/bin:/usr/bin:/bin")
    monkeypatch.setattr(main, "CONFIG", tmp_path / "cfg/settings.json")
    (tmp_path / "cfg").mkdir(); (tmp_path / "cfg/settings.json").write_text(json.dumps({"classic": classic, "agentMode": bool(request.node.get_closest_marker("agent"))}))
    (tmp_path / ".zshrc").write_text("PROMPT='%# '\nprecmd() { PROMPT='mine %# ' }\n")
    (tmp_path / ".zsh_history").write_text(": 1700000000:0;echo old one\nls -la\n")
    (tmp_path / ".bash_history").write_text("#1700000000\necho old one\necho old one\nls -la\n")
    monkeypatch.setattr(providers, "OLLAMA", "http://127.0.0.1:9")
    errors = []; monkeypatch.setattr(main.Page, 'javaScriptConsoleMessage', lambda self, level, m, line, src: errors.append(f'{m} ({os.path.basename(src)}:{line})'))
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
                assert not errors, errors[:4]
                if v := self.js(f"return typeof cur !== 'undefined' && !!({code})"): return v
                rest = time.time() + .03             # keep the app going meanwhile
                while time.time() < rest: qapp.processEvents(); time.sleep(.002)
            raise AssertionError(f"never true: {code}\n" + str(self.js("return cur && [cur.state, cur.typed, cur.blocks.length, read(cur,0,40)]")))
        def type(self, s): self.js(f"cur.term.input({json.dumps(s)}, true)")
        def key(self, k, **mods):
            self.js(f"$('ask').dispatchEvent(new KeyboardEvent('keydown',{{key:{json.dumps(k)},bubbles:true,cancelable:true,...{json.dumps(mods)}}}))")
        def put(self, s): self.js(f"box.value={json.dumps(s)}; box.setSelectionRange(box.value.length,box.value.length); box.dispatchEvent(new Event('input'))")
        def do(self, s):
            self.until("cur && cur.state==='prompt'"); n = self.js("return cur.blocks.length")
            self.put(s); self.key("Enter"); self.until(f"cur.blocks.length==={n + 1} && cur.state==='prompt'")
            return self.js("const b=cur.blocks.at(-1); return [b.command,b.exit,outputOf(cur,b)]")
        def run(self, s):
            self.until("cur && cur.state==='prompt'"); n = self.js("return cur.blocks.length")
            self.type(s + "\r"); self.until(f"cur.blocks.length==={n + 1}")
            return self.js("const b=cur.blocks.at(-1); return [b.command,b.exit,outputOf(cur,b)]")
    u = UI(); u.until("cur && cur.state==='prompt' && found.length", 8)
    yield u
    assert not errors, errors[:4]
    for t in list(w.bridge.tabs.values()): t.close()
    w.close(); w.dispose()
    for _ in range(20): qapp.processEvents(); time.sleep(.01)


