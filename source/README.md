# Claude Terminal

A terminal with AI help. It uses the AI programs you are already logged in to (Claude Code, Codex) or Ollama. No API keys.

    ./run.sh                 start it
    ./run.sh --add-to-menu   add it to the apps menu

## Using it
- **Chat:** type a sentence at the prompt. It moves down into the conversation. **Esc** sends it back if it was a command.
  The **Auto-chat** button turns this off. `#` at an empty prompt also opens the chat.
- **Suggested commands:** **Insert** puts one at the prompt. It runs only when you press Enter.
- **Failed commands:** Explain and Fix send that command and its output to the chosen AI.
- **Model:** the list at the bottom left, separate for each tab. "Other model…" takes any name.
- **Agent:** opens Claude Code or Codex itself in a new tab, in the same folder, with its own permission questions.
- **Keys:** Ctrl+Shift+T/W new/close tab, Ctrl+Tab next tab, Ctrl+Shift+C/V copy/paste, Ctrl+Shift+A ask, Ctrl +/-/0 text size.

## Good to know
- What is sent: your question, the folder's name, the conversation, and (Explain/Fix only) the command and its output.
  Common kinds of passwords and keys are taken out first, but that can't catch everything.
- API keys are removed from the AI programs' environment, so usage goes to your plan, not to a key.
- Blocks and chat-at-the-prompt need bash. Other shells work as a plain terminal.
- For your own use. If you give this to others, Claude has to go through API keys, and the name needs to change.

## Code
`app/main.py` window and bridge · `app/pty_session.py` shell · `app/providers.py` AI · `app/shell/` bash marks · `app/web/` interface
Tests: `.venv/bin/pytest tests`
