"""Claude Code in its own tab runs this before every tool: hook.py <settings file> <project folder>. It can block or ask, never allow."""
import json
import sys


def say(decision: str, why: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": why}}))


def main() -> None:
    import manager
    import providers
    ev = json.load(sys.stdin)
    config, root = sys.argv[1:3]
    try:
        with open(config) as f:
            prefs = json.load(f)
    except FileNotFoundError:
        prefs = {}
    providers.PRIVACY.update(redact=prefs.get("redact", True), patterns=prefs.get("redactPatterns", []))
    r = manager.check(ev["tool_name"], ev.get("tool_input") or {}, root, prefs, "claude", False, "", cwd=ev.get("cwd") or "")
    if r["do"] == "block":
        who = "the project's fixed rules" if r["by"] == "rule" else "the project's manager"
        say("deny", f"Blocked by {who}: {r['why']} Don't try it another way: say what you wanted to do.")
    elif r["by"] == "rule" or r["verdict"] == "ask":
        say("ask", r["why"])


try:
    main()
except Exception as e:  # noqa: BLE001  when this can't check, you decide
    say("ask", f"The project's rules couldn't be checked ({type(e).__name__}).")
