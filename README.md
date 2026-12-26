<div align="center">

# Claude Terminal

**One terminal. Every AI agent. You stay in charge.**

Type a command or just say what you want. Claude, Codex, Grok and your local Ollama models<br>work right where you do, side by side.

**Works on Linux as is.** Runs on Kali, which is based on Debian: clone it, run one command, and it's in your apps menu.

Linux · macOS · No API keys

<img src="pictures/agents.jpg" alt="Claude Code, Codex and Grok running side by side in one window" width="100%">

</div>

## One line for everything

Type `git status` and it runs. Type "why did this fail?" and it asks. A failed command turns red with **Explain** and **Fix** next to it, and you always see what will be sent before it goes.

<img src="pictures/fail.jpg" alt="A failed command with Explain and Fix buttons, and a question about it on the input line" width="100%">

## Agents that ask first

Ask in the conversation and watch every step: what it reads, what it changes, what it runs. In your projects, deleting, `sudo`, `git push` and downloads wait for your yes. A second AI you pick can act as **manager** and check actions before they happen. Agents in their own tab, like Codex and Grok, follow their own permission settings.

<img src="pictures/asks.jpg" alt="An agent fixed a bug, ran the test, and waits for approval before deleting a file" width="100%">

## A browser your agents can use

Building a web app? Open it in the **side cart**, right next to your terminal. Your agent can open the page, click through it, fill in forms and spot errors, while you watch. It gets a page of its own, without your logins.

<img src="pictures/cart.jpg" alt="An agent adds two items to a shop's basket in the side cart and checks the total" width="100%">

## Your whole project in one window

Split panes, files, git changes, GitHub, notes and saved conversations. No more jumping between apps.

<img src="pictures/panes.jpg" alt="Files, two terminal panes and a git diff side by side" width="100%">

## Make it yours

Nine themes or your own colors, your own background photo, see-through windows, custom shortcuts and Vim keys.

<img src="pictures/look.jpg" alt="The Appearance settings with themes and a background photo" width="100%">

## Why you'll like it

- **Uses the plans you already have.** It works through Claude Code, Codex and Grok, signed in as you. No keys to paste.
- **Keeps local things local.** Ollama models run on your own computer. Conversations and notes are saved on your computer too.
- **Knows its own tools.** Agents started in the app are told where they are and what they can use. You can edit that text.
- **Updates safely.** A new version has to start by itself before the app switches to it, and you can always go back.

## Get started

You need Python 3 and at least one of [Claude Code](https://code.claude.com), Codex, Grok or [Ollama](https://ollama.com).

On Kali, Debian or Ubuntu, get these first:

```sh
sudo apt install git python3-venv
```

Then, on Linux or a Mac:

```sh
git clone https://github.com/whitejacket88/ai-terminal.git
cd ai-terminal/source
./run.sh --install
```

Then open **Claude Terminal** from your apps menu, or from the Applications folder in your home folder on a Mac. Just want to try it? Use `./run.sh`.

**[Read the full guide →](source/README.md)**

<sub>An independent project, not made or endorsed by Anthropic, OpenAI or xAI. Claude, Codex and Grok belong to their owners.</sub>
