# Claude Terminal

A terminal with AI help. It uses the AI programs you are already logged in to (Claude Code, Codex) or Ollama. No API keys.

    ./run.sh                 start it
    ./run.sh --add-to-menu   add it to the apps menu

## Using it
You type on the line at the top. The newest result is right under it and older ones move down (Settings → Appearance → Input position
has two other ways). It takes both commands and questions; the label on its right
shows which it will be: **Command** or **Chat**. Ctrl+Shift+P opens the command palette: every action, model and earlier command.

- **Commands** become blocks: folder, command, output, time, and buttons to copy, run again or attach to a question.
- **Chat:** type a sentence. The answer appears in the same scroll. **Insert** puts a suggested command in the box; you press Enter.
- **Failed commands** turn red with **Explain** and **Fix**. If you ask a question next, that command goes along. An orange
  "sends:" label shows everything that will be sent; click a command's label to leave it out. `@file` sends a file.
- **Force it:** `!` first is always a command, `#` first is always chat, Ctrl+I switches.
- **Slash commands:** type `/` for the list. `/new` forgets the conversation, `/model opus` switches, `/plan` plans without changing anything,
  `/classic` gives new tabs the shell's own prompt.
- **Keys:** Tab completes, Right takes the grey suggestion, Up/Down earlier commands, Ctrl+R searches them, Shift+Enter new line,
  Ctrl+C stops or clears, Ctrl+L clears the screen, Ctrl+Shift+T/W new/close tab, Ctrl+Tab next tab, Ctrl+Shift+C/V copy/paste, Ctrl +/-/0 text size.
- **Settings:** Ctrl+, or the round button at the top right. Themes, fonts, input position, tabs, shortcuts, permissions, MCP servers, rules, privacy.
- **Tabs:** right-click to rename, color or duplicate; drag to move. The arrow next to + has more ways to open one.

- **Split panes:** Ctrl+Shift+D to the right, Ctrl+Shift+E downward, Alt+arrows to move, Ctrl+Shift+Enter makes one big and back,
  Ctrl+Shift+W closes one. Drag the line between them; double-click it to even them out.
- **Files** (Ctrl+Shift+F): browse the tab's folder, open and edit a file, right-click for more.
- **Git changes** (Ctrl+Shift+G): see, stage, undo and commit changes, or ask the AI about them. Undo can't be taken back; a new file goes to the trash.
- **Conversations** (Ctrl+Shift+H): open and earlier ones. Opening an earlier one lets you go on with it.
- **Input:** commands are colored as you type; red means the program wasn't found. Vim keys are a setting, under Features.

## The agent
Type what you want. With Claude, Codex or an Ollama model that supports tools, the AI works in the conversation: it runs commands, reads and edits
files, and asks first. **Run** or Ctrl+Enter says yes, **Skip** or Esc says no, **Edit** changes the command, and typing a sentence tells it what
to do instead. The label at the end of the input line ("Asks first") changes how much it may do; `/plan` lets it only look and plan.

- Harmless reading, like `ls` or `cat` inside the folder, never asks. Hidden files and anything outside the folder do.
  Claude Code has its own list of read-only commands and can read files in the folder.
- "Always ask" words are a safety net, not a guarantee. "Run without asking" means what it says.
- Its commands run in the tab's folder but not in your shell, and have no keyboard: `sudo` commands are handed to you to run.
- Codex's commands can be allowed or skipped, but not edited.

## Good to know
- What is sent: your question, the folder's name, the conversation, and whatever has a "sends:" label.
  Explain and Fix send that command and its output.
  Common kinds of passwords and keys are taken out first, but that can't catch everything.
- Conversations are saved in `~/.local/share/claude-terminal`, readable only by you, with command output in them. Settings → Privacy turns
  that off or deletes them. Claude Code and Codex keep their own copy.
- API keys are removed from the AI programs' environment, so usage goes to your plan, not to a key.
- The box and blocks need bash. Other shells work as a plain terminal.
- For your own use. If you give this to others, Claude has to go through API keys, and the name needs to change.

## Code
`app/main.py` window and bridge · `app/pty_session.py` shell · `app/agent.py` agent · `app/providers.py` answers · `app/completion.py` Tab · `app/project.py` git and files · `app/store.py` conversations · `app/shell/` bash marks · `app/web/` interface
Tests: `tests/all.sh`
