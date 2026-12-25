import json, os, stat, threading
import http.server
import pytest
import providers as P


def ask(provider, model="default", prompt="hi", stop_after=None):
    ev, done = [], threading.Event()
    def on(kind, text):
        ev.append((kind, text))
        if kind == "done": done.set()
    a = P.Ask(provider, model, prompt, on)
    if stop_after is not None:
        threading.Timer(stop_after, a.stop).start()
    assert done.wait(15), ev
    return ev


@pytest.fixture
def fake(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    def make(name, body):
        f = tmp_path / name
        f.write_text("#!/bin/bash\n" + body); f.chmod(f.stat().st_mode | stat.S_IXUSR)
        return tmp_path
    return make


def test_claude_streams_without_tools_or_keys(fake, monkeypatch):
    for k in P._KEYS: monkeypatch.setenv(k, "x")
    d = fake("claude", '''printf '%s\\n' "$@" > "$(dirname "$0")/args"; env > "$(dirname "$0")/env"; cat > "$(dirname "$0")/in"
echo '{"type":"stream_event","event":{"delta":{"type":"text_delta","text":"a"}}}'
echo 'not json'
echo '{"type":"stream_event","event":{"delta":{"type":"text_delta","text":"b"}}}'
echo '{"type":"result","is_error":false,"result":"ab"}'
''')
    assert ask("claude", "opus", "$(touch pwned) `x`") == [("text", "a"), ("text", "b"), ("done", "")]
    args = (d / "args").read_text().split("\n")
    assert args[args.index("--tools") + 1] == "" and args[args.index("--model") + 1] == "opus"
    assert (d / "in").read_text() == "$(touch pwned) `x`"
    env = (d / "env").read_text()
    assert not any(k + "=" in env for k in P._KEYS)


def test_errors_are_shown(fake):
    fake("claude", '''cat >/dev/null; echo '{"type":"result","is_error":true,"result":"Usage limit reached"}'; exit 1''')
    fake("codex", "cat >/dev/null; echo 'Not logged in' >&2; exit 1")
    assert ask("claude")[0] == ("error", "Usage limit reached")
    assert ask("codex")[0] == ("error", "Not logged in")


def test_codex(fake):
    fake("codex", '''cat >/dev/null; echo '{"type":"item.completed","item":{"type":"agent_message","text":"hello"}}' ''')
    assert ask("codex") == [("text", "hello"), ("done", "")]


def test_stop(fake):
    fake("claude", "cat >/dev/null; sleep 60")
    assert ask("claude", stop_after=.3) == [("done", "stopped")]


def test_ollama(monkeypatch):
    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(200 if body["model"] == "ok" else 404); self.end_headers()
            if body["model"] == "ok":
                for w in ("x", "y"): self.wfile.write(json.dumps({"message": {"content": w}}).encode() + b"\n")
            else: self.wfile.write(b'{"error":"model not found"}')
        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(P, "OLLAMA", f"http://127.0.0.1:{s.server_port}")
    assert ask("ollama", "ok") == [("text", "x"), ("text", "y"), ("done", "")]
    assert ask("ollama", "nope")[0] == ("error", "model not found")
    s.shutdown(); s.server_close()
    assert "isn't running" in ask("ollama", "ok")[0][1]


def test_redact():
    t = P.redact("DB_PASSWORD=hunter2 ghp_" + "a" * 36 + " https://me:pw123@host/x Authorization: Bearer abc.def ls -la")
    for s in ("hunter2", "ghp_a", "pw123", "abc.def"): assert s not in t
    assert "ls -la" in t


def test_agent_prompt_cannot_become_an_option():
    assert P.agent_argv("claude", "opus", "--dangerously-skip-permissions")[-1].startswith(" ")
    with pytest.raises(P.AskError): P.agent_argv("ollama", "x", "")
