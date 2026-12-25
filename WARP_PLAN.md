# Making Claude Terminal work more like Warp

Reference copy of Warp: `~/Downloads/warp-master` (read only: don't run or change it).

## Rules
1. **Don't copy Warp's code, word lists, models, icons or text.** Everything outside its `warpui` and `warpui_core`
   crates is AGPL v3; copying would put this app under AGPL when it is shared. Learn the behaviour, then write our own.
2. No API keys. Claude and Codex go through their own programs, Ollama through localhost (`source/app/providers.py`).
3. Nothing an AI suggests runs without the user pressing Enter or approving it. Asking gives the model no tools.
4. AI answers and terminal output are only ever shown as text, never as HTML: the page can type into the shell.
5. One step at a time. Each needs a test in `source/tests`, and all tests must pass: `cd source && .venv/bin/pytest tests`.

## What we have
Tabs, a real terminal, command blocks with exit status, Explain/Fix/Copy, sentence detection at the prompt, a conversation
per tab, Insert with risk warnings, a model per tab (Claude, Codex, Ollama), Agent (Claude Code or Codex in a new tab).

## Steps, in order
**1. One input box for commands and chat.** The biggest difference. Warp has one box at the bottom that switches mode.
- The box shows its mode, Command or Chat, and switches as you type. A key switches it by hand and locks it for that line.
- Works both ways: a real command typed during a conversation runs in the shell. `!` first always means command.
- Full-screen programs (vim, less, ssh, password prompts) get the keyboard directly; the box hides.
- Done when: history (Up), Tab completion, Ctrl+R, Ctrl+C and multi-line input work as well as they do at the prompt now.
- Risk: replaces the shell's own line editor. Keep today's prompt as a setting until this is solid.

**2. Better sentence detection** (`isSentence` in `source/app/web/app.js`). Warp combines fixed words, how much of the line
looks like shell, and a small trained model.
- Short replies in a conversation ("yes", "do it", "continue") are chat. `claude`, `codex`, `sudo`, `man`, `echo` are always commands.
- Don't flip back and forth while typing. Keep a list of real lines it got wrong, as tests.
- No trained model unless rules turn out not to be enough.

**3. Conversation in the same scroll as the commands,** instead of a panel below: question, answer, then the command it led to.

**4. Add context.** Tick blocks or select text to send with a question. `@` picks a file. Show what will be sent before it goes.

**5. Slash commands:** `/new`, `/clear`, `/compact`, `/model`, `/plan`, `/agent`, and a menu when you type `/`.

**6. Agent inside the conversation** instead of a new tab: shows each step and each change, asks before acting, can be stopped
or redirected. Claude: `claude -p` with stream-json both ways and its permission prompts. Never bypass permissions.

**7. Ollama agent mode,** only for models that support tools, with the same approval step. Local models that fit a 4 GB card are weak at this.

**8. Everyday terminal things:** split panes, command search, saved commands, restore tabs after a restart, themes.

## Leave out
Warp accounts, cloud agents, team drive, billing, telemetry.

## Where to look in Warp
Sentence detection `crates/input_classifier` · mode switching `app/src/ai/blocklist/input_model.rs`, `specs/input-mode-policy`
· conversation view `app/src/ai/blocklist/agent_view` · secret removal `crates/secret_redaction` · design notes `specs/*/PRODUCT.md`
