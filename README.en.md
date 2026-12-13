![Flint — your AI desktop companion](docs/images/flint.png)

<p align="center">
  <a href="README.md">Русский</a> · <b>English</b>　 | 　<a href="https://github.com/lolpook111-prog/Flint-Furry-Ai-Pet/releases/tag/1.1">Windows EXE · 1.1</a>　 · 　<a href="https://github.com/lolpook111-prog/Flint-Furry-Ai-Pet/archive/refs/heads/main.zip">Source · ZIP</a>
</p>

**Flint** is an animated tanuki who lives on your Windows desktop. He walks around, naps and sometimes starts a conversation. Click him to open a chat, ask for help with a file or start a story in a separate roleplay chat.

For AI replies, connect a local model through **Ollama** or **LM Studio**, or use **OpenAI** or **OpenRouter**.

## Get started

| Version | How to run it |
| --- | --- |
| [Windows release 1.1](https://github.com/lolpook111-prog/Flint-Furry-Ai-Pet/releases/tag/1.1) | Download `Flint-1.1-Windows-x64.exe` under **Assets** and run it. |
| [Current source from main](https://github.com/lolpook111-prog/Flint-Furry-Ai-Pet/archive/refs/heads/main.zip) | To run Flint from source, follow the steps below. |

Flint checks GitHub for stable releases at startup. Select **Install latest version** to download the update and restart Flint, or **No thanks** to defer until the next launch.

### Run from source

Install [Python for Windows](https://www.python.org/downloads/windows/) with the `py` command. Extract the ZIP, open PowerShell in the folder containing `main.py` and run these commands in order.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

For subsequent launches, run just the last command. On first launch, choose English or Russian and a light or dark theme. Both options are available later in **Settings**.

## Connect a model

Open **⚙ Settings → Model** and choose a preset. Both chats use the same model and keep separate instructions and histories.

| Preset | Setup |
| --- | --- |
| Ollama | Start Ollama and enter the name of an installed model. The default endpoint is `http://localhost:11434/v1`. |
| LM Studio | Load a model, start the local server and enter its model ID. The default endpoint is `http://localhost:1234/v1`. |
| OpenAI or OpenRouter | Enter your provider’s API key and choose a model available to your account. |

Click **Save** and send a short message. File operations and commands require tool calling. Images require a vision model. The default assistant prompt asks for Russian replies. Edit the system prompt under **Assistant** or the character card under **Roleplay** to change the reply language.

## Two chats

**Assistant** supports text, files and photos. You can stop a reply while it streams. If a task needs more than 100 tool rounds, Flint asks whether to continue.

![Example conversation in dark mode](docs/images/chat-en.png)

**Roleplay** lets you write a character card and greeting, regenerate replies and switch between versions. Open **Settings → Roleplay → Advanced settings** to adjust the token limit, frequency penalty and Top-P.

- **Summarize older messages** sends earlier dialogue to your model to maintain a running summary. This makes extra requests.
- **Mini lorebook** adds a fact to the context when a keyword appears in the last six messages. Try `lighthouse, beacon = Ian lives in the lighthouse.`

## Pet controls and wardrobe

Right-click Flint and choose **Wardrobe…**. Preview any of the 14 outfits in motion, then click **Wear**.

![Star mage outfit in the light theme](docs/images/wardrobe-en.png)

| Action | Result |
| --- | --- |
| Click | Show or hide the chat |
| Double-click | Pet Flint |
| Drag and release | Pick up Flint and move him |
| Right-click Flint or his tray icon | Open the menu to change outfits, adjust settings or quit |

## Computer access and data

By default, Flint asks before running commands or writing files. Review commands before approving them. Computer access in roleplay is a separate option, disabled by default.

Flint stores settings, the API key and chat history in `%USERPROFILE%\.flint`. The key is saved in plain text in `config.json`. When you use a cloud model, the provider receives the context you send, which can include attachments and command results.

[Report a bug](https://github.com/lolpook111-prog/Flint-Furry-Ai-Pet/issues/new) · Include your Flint version, model and steps to reproduce the issue. Remove keys and personal information from examples.

---

Built with Python and PySide6 (Qt), with development assistance from Claude Code and Codex.
