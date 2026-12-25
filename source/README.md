# Claude Terminal

A terminal with AI help. It uses the AI programs you are already logged in to (Claude Code, Codex) or Ollama. No API keys.

    ./run.sh                 start it
    ./run.sh --add-to-menu   add it to the apps menu

## Using it
You type on the terminal's own line, which moves down as you work. It takes both commands and questions; the label on its right
shows which it will be: **Command** or **Chat**. Ctrl+Shift+P opens the command palette: every action, model and earlier command.

- **Commands** become blocks: folder, command, output, time, and buttons to copy, run again or attach to a question.
- **Chat:** type a sentence. The answer appears in the same scroll. **Insert** puts a suggested command in the box; you press Enter.
- **Failed commands** turn red with **Explain** and **Fix**. If you ask a question next, that command goes along. An orange
  "sends:" label shows everything that will be sent; click a command's label to leave it out. `@file` sends a file.
- **Force it:** `!` first is always a command, `#` first is always chat, Ctrl+I switches.
- **Slash commands:** type `/` for the list. `/new` forgets the conversation, `/model opus` switches, `/agent fix the tests` hands over a job,
  `/classic` gives new tabs the shell's own prompt.
- **Keys:** Tab completes, Right takes the grey suggestion, Up/Down earlier commands, Ctrl+R searches them, Shift+Enter new line,
  Ctrl+C stops or clears, Ctrl+L clears the screen, Ctrl+Shift+T/W new/close tab, Ctrl+Tab next tab, Ctrl+Shift+C/V copy/paste, Ctrl +/-/0 text size.
- **Agent** opens Claude Code or Codex itself in a new tab, with its own permission questions.

## Good to know
- What is sent: your question, the folder's name, the conversation, and whatever has a "sends:" label.
  Explain and Fix send that command and its output.
  Common kinds of passwords and keys are taken out first, but that can't catch everything.
- API keys are removed from the AI programs' environment, so usage goes to your plan, not to a key.
- The box and blocks need bash. Other shells work as a plain terminal.
- For your own use. If you give this to others, Claude has to go through API keys, and the name needs to change.

## Code
`app/main.py` window and bridge · `app/pty_session.py` shell · `app/providers.py` AI · `app/completion.py` Tab · `app/shell/` bash marks · `app/web/` interface
Tests: `tests/all.sh`
