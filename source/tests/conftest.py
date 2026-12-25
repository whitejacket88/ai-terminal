import os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "app"))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
os.environ.pop("NO_COLOR", None)
import json, time
import pytest
from PyQt6.QtWidgets import QApplication
import main, providers


def pytest_configure(config):
    config.addinivalue_line("markers", "classic: use the shell's own prompt")


FAKE = r'''#!/bin/bash
[ "$1" = auth ] && exit 0
[ "$1" = -p ] || { echo "AGENT $*"; sleep 1; exit 3; }
cat > "$HOME/prompt"
printf '%s\n' '{"type":"stream_event","event":{"delta":{"type":"text_delta","text":"Lists them. <img src=x onerror=alert(1)>\n```sh\necho one\necho \"two\"; touch ran\u001b[201~\n```\n"}}}'
'''


@pytest.fixture(scope="module")
def qapp(): yield QApplication.instance() or QApplication(["claude-terminal"])


@pytest.fixture
def ui(qapp, tmp_path, monkeypatch, request):
    classic = bool(request.node.get_closest_marker('classic'))
    (tmp_path / "bin").mkdir(); f = tmp_path / "bin/claude"; f.write_text(FAKE); f.chmod(0o755)
    # the two Kali habits that break simple shell integrations
    (tmp_path / ".bashrc").write_text("PS1='\\n$ '\nPROMPT_COMMAND='PROMPT_COMMAND=echo'\n")
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.setenv("SHELL", "/bin/bash")
    monkeypatch.setenv("PATH", f"{tmp_path}/bin:/usr/bin:/bin")
    monkeypatch.setattr(main, "CONFIG", tmp_path / "cfg/settings.json")
    (tmp_path / "cfg").mkdir(); (tmp_path / "cfg/settings.json").write_text(json.dumps({"classic": classic}))
    (tmp_path / ".bash_history").write_text("#1700000000\necho old one\necho old one\nls -la\n")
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
    u = UI(); u.until("cur && cur.state==='prompt' && found.length")
    yield u
    for t in list(w.bridge.tabs.values()): t.close()
    w.close(); w.dispose()
    for _ in range(20): qapp.processEvents(); time.sleep(.01)


