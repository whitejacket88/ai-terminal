# Making Claude Terminal work more like Warp

Reference copy of Warp: `~/Downloads/warp-master` (read only: don't run or change it).

## Rules
1. **Don't copy Warp's code, word lists, models, icons or text.** Everything outside its `warpui` and `warpui_core`
   crates is AGPL v3; copying would put this app under AGPL when it is shared. Learn the behaviour, then write our own.
2. No API keys. Claude and Codex go through their own programs, Ollama through localhost (`source/app/providers.py`).
3. Nothing an AI suggests runs without the user pressing Enter or approving it. Asking gives the model no tools.
4. AI answers and terminal output are only ever shown as text, never as HTML: the page can type into the shell.
5. One step at a time. Each needs a test in `source/tests`, and all tests must pass: `source/tests/all.sh`.

## Done (version 0.2)
Steps 1 to 5 below, except where noted: one box for commands and chat, blocks and conversation in one scroll, sentence detection both ways,
attached blocks and `@file` with a label for what is sent, slash commands, Tab completion, history search and suggestions.
Still open from those: `/plan` and `/compact`, attaching selected text, a file picker for `@` beyond Tab, a list of real lines the detection got wrong.
Version 0.3: the look follows Warp's (black, typing on the prompt line, one top bar, hints in an empty tab, command palette on Ctrl+Shift+P).
Version 0.4: step 6 (agent in the conversation, with approvals, plan mode and permission rules), step 7 (Ollama agent), and from step 8:
themes, saved commands, restored tabs. Also the settings page, configurable header bar, tab menus, custom shortcuts, notifications.
Still missing compared with Warp: split panes, conversation history after closing, a code review panel for git changes, file explorer,
Codex as an agent in the conversation, Vim keys in the input, syntax colors in the input. Left out on purpose: accounts, cloud, teams, billing.
**Next: split panes, then conversation history.** `/classic` keeps the shell's own prompt available.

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
