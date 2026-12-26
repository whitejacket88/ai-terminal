# Claude Terminal

A terminal with AI help, for Linux and macOS. It uses the AI programs you are already logged in to (Claude Code, Codex) or Ollama; Grok can be opened in its own tab. No API keys.

    ./run.sh                 start it
    ./run.sh --install       install it: a copy of its own, in the apps menu, that can update itself
    ./run.sh --add-to-menu   or only put this folder in the apps menu

On macOS, "apps menu" means a small Claude Terminal app in the Applications folder in your home folder.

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
- **On a Mac** the Ctrl keys are the same (Ctrl, not Cmd). These work too: Cmd+T/W new/close tab, Cmd+C/V copy/paste, Cmd+K clear,
  Cmd+, settings, Cmd +/-/0 text size, Cmd+S save, Cmd+Backspace moves a file to the trash.
- **Settings:** Ctrl+, or the round button at the top right, then Settings. Themes, your own background photo, fonts, input position, tabs, shortcuts, permissions, MCP servers, rules, privacy.
- **Tabs:** right-click to rename, color or duplicate; drag to move. The arrow next to + has more ways to open one.

- **Split panes:** Ctrl+Shift+D to the right, Ctrl+Shift+E downward, Alt+arrows to move, Ctrl+Shift+Enter makes one big and back,
  Ctrl+Shift+W closes one. Drag the line between them; double-click it to even them out.
  A pane you're not in says what it is running and for how long.
- **Passwords:** when a command asks for one, its pane says so and the input box sends nothing until you've typed it there. This works for
  programs that hide what you type, like `sudo`; a script that asks in its own way may not be noticed.
- **Files** (Ctrl+Shift+F): browse and search the tab's folder, open and edit a file. **+** or a right click makes, renames, copies, moves and
  deletes. Drag to move, with Ctrl to copy; drag onto the input to put the path there. Ctrl or Shift+click picks several; F2, Delete and
  Ctrl+C/X/V work. Nothing is ever written over, and Delete means the trash.
- **Notes** (Ctrl+Shift+N): saved while you type. A new note is pinned to the folder you're in and shows up first there. **To input** puts the
  line you're on in the input, **Ask** sends the note with a question, `/note buy milk` saves one without opening anything. They are plain
  text files in `~/.local/share/claude-terminal/notes`.
- **Git changes** (Ctrl+Shift+G): see, stage, undo and commit changes, or ask the AI about them. Undo can't be taken back; a new file goes to the trash.
- **GitHub** (Ctrl+Shift+Y, or the menu): sign in, find and clone your repositories, open pull requests. Your GitHub picture takes the place of
  your initial. The git panel's top row has branches, Pull, Push and Publish. It never force-pushes, and a new repository is private unless you
  choose otherwise. It uses GitHub's program `gh`, which keeps the login; signing out here also signs out `gh` in your terminal.
- **Conversations** (Ctrl+Shift+H): open and earlier ones. Opening an earlier one lets you go on with it.
- **Input:** commands are colored as you type; red means the program wasn't found. Vim keys are a setting, under Features.

## Workspace and projects
In the Files panel, **Choose a workspace folder** picks the one folder that holds your projects. Each folder in it is a project.
- The **Workspace** button shows the projects. Click one to open it in this tab; **New project** makes a folder.
- An agent (Claude Code, Codex or Grok in its own tab, or the one in the conversation) starts in the main folder of the project you are in.
  Outside a project it asks first: pick one, or type a new name.
- This is not a locked box, and typing `claude` yourself still starts in the folder you are in. Without a workspace nothing changes.
- The app never moves, renames or deletes a project by itself.

## Side cart
Ctrl+Shift+B, or its button at the top right, opens a browser next to the terminal for web apps that run on a server.
- Type an address: `3000`, `localhost:5173` or `example.com`. When a command prints a local address, the button gets a green dot and the panel lists it.
- Websites are kept apart from the terminal: they can't type into it, read it or take the keyboard from it. Only http and https open.
  Camera, microphone and location are refused, and it doesn't download files: use **… → Open in my own browser** for that.
- It has its own cookies, so you log in there once. **… → Forget cookies and logins** clears them.
- Agents can use it too, with the `cart` command. They get a page of their own (**Mine** / **Agents** at the top), without your logins.
  Apps on this computer open right away; for any other website the app asks you first. **Stop agents** keeps them out.

## Soul and tools
Every agent you start in the app is told where it is and which tools it has: from the menu, in the conversation, or by typing `claude`, `codex` or `grok`.
- That text is `soul.md`. Change it in Settings → Soul; **Back to the original** undoes it. Agents that already run keep the old one.
  A Claude conversation that you resume gets the new one too.
- The app's tools are in `app/tools`, each with a README for the agent. The first one is `cart`: `cart open 3000`, `cart read`,
  `cart click "Sign in"`, `cart type "Email" "a@b.c"`, `cart errors`, `cart picture`. You can use it too: `cart help`.
- An agent started some other way (over ssh, in tmux, with your own alias, or another program) isn't told. Say: "run `cart help`".
- Codex can ask before it uses `cart`, because its sandbox keeps commands away from the app.

## Rules and the manager
In a project of your workspace, what an agent wants to do is checked twice.
- **Fixed rules**, which no AI can overrule. Blocked: changing files outside the project. Always asks you: deleting, sudo, git push,
  publishing, downloads, keys and hidden files, and your own list in Settings → Permissions.
- **The manager** is an AI you pick (Claude, Codex or Ollama) in Settings → Manager, or per project in the Manager panel (shield button).
  Write there what you approve. It says fine, your call, or block, with a reason. "Fine" still asks you, unless you let it approve ordinary work.
  If it is unsure, slow or not running, you are asked. **Overrule** lets one blocked action through to you, once.
- The panel lists what was asked, what was decided and why.
- Checked: the agent in the conversation, and Claude Code in its own tab when it is opened from the app's menu. **Not** checked: Codex and Grok in their own tab
  (the tab says "Not managed"), and anything you type yourself.
- It is a safety net, not a wall. The rules read the command, so a script it starts can do more than its name says. A manager can be wrong
  or be talked into something by text in a file. Every check uses some of your plan.

## The agent
Type what you want. With Claude, Codex or an Ollama model that supports tools, the AI works in the conversation: it runs commands, reads and edits
files, and asks first. **Run** or Ctrl+Enter says yes, **Skip** or Esc says no, **Edit** changes the command, and typing a sentence tells it what
to do instead. The label at the end of the input line ("Asks first") changes how much it may do; `/plan` lets it only look and plan.

- Harmless reading, like `ls` or `cat` inside the folder, never asks. Hidden files and anything outside the folder do.
  Claude Code has its own list of read-only commands and can read files in the folder.
- "Always ask" words are a safety net, not a guarantee. "Run without asking" means what it says.
- Its commands run in the tab's folder but not in your shell, and have no keyboard: `sudo` commands are handed to you to run.
- Codex's commands can be allowed or skipped, but not edited.

## Updates
The installed copy looks for a new release on GitHub once a day, or when you click **Check for updates** (menu → About). A dot on the menu button
means there is one. **Update** downloads it next to the version you have, tries whether it starts, and only then switches; restart to use it.
**Go back** returns to the version before. Settings, notes and conversations are kept elsewhere and stay as they are.
It lives in `~/.local/share/claude-terminal/app`. A copy you start from a project folder never updates itself.

To publish an update: raise the number in `VERSION`, commit and push, then run `./release.sh` in your GitHub copy. It runs the tests and asks first.
A push alone never reaches the app.

## The Mac app
`.venv/bin/python mac/build.py` makes a signed `Claude Terminal.app` in `../builds` (or in a folder you name). Drag it to Applications. It needs Xcode's command line tools and your certificate.
- **It stays the same.** In it: a small starter, a complete Python, the icon, and a first copy of the code. The first start gets the modules from the internet.
- **Updates go next to it**, in `~/.local/share/claude-terminal/app`, so they never break its seal. Each version has its own `requirements-lock.txt`: add a module there and the update brings it.
- **Build it again** only when `mac/`, its Python, the icon or the macOS permissions change. Then raise `mac/STARTER`. If the code can't run with an older app, raise `mac/NEEDS` too: older apps then refuse that update and keep working.
- An Apple Development certificate is for your own Macs. For other people you need a Developer ID certificate and Apple's check (notarization).
- `.venv/bin/python tests/mac_check.py` builds one and tries first start, update, going back and moving it, without windows.

## Good to know
- What is sent: your question, the folder's name, the conversation, and whatever has a "sends:" label.
  Explain and Fix send that command and its output.
  Common kinds of passwords and keys are taken out first, but that can't catch everything.
- Conversations are saved in `~/.local/share/claude-terminal`, readable only by you, with command output in them. Settings → Privacy turns
  that off or deletes them. Claude Code and Codex keep their own copy.
- API keys are removed from the AI programs' environment, so usage goes to your plan, not to a key.
- The box and blocks need bash 5.1 or newer, or zsh on macOS. Other shells work as a plain terminal. The bash that comes with macOS is
  too old; a newer one from Homebrew is used if it's there. Tab knows more than file names once `bash-completion@2` is installed too.
- For your own use. If you give this to others, Claude has to go through API keys, and the name needs to change.

## Code
`app/main.py` window and bridge · `app/system.py` Linux and macOS differences · `app/pty_session.py` shell · `app/agent.py` agent · `app/providers.py` answers · `app/completion.py` Tab · `app/project.py` git and files · `app/notes.py` notes · `app/github.py` GitHub · `app/updates.py` updates · `app/store.py` conversations · `app/shell/` shell marks · `app/web/` interface
Tests: `tests/all.sh`
