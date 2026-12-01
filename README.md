# Project NOLAN

NOLAN is a local-first Windows desktop assistant with a terminal interface for development. Start with **System**, then type **remember that I prefer concise answers**. Close and reopen the app and choose **Memory** to verify persistence.

## Install and launch on Windows 11

Install 64-bit Python 3.12 with Tk and the Python launcher. Open PowerShell in the project directory as your normal user.

```powershell
.\scripts\setup.ps1
.\scripts\launch.ps1
```

If your PowerShell policy restricts scripts, the equivalent commands are

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m nolan
```

Use the same interpreter with `-m nolan --cli` for the terminal or `-m unittest discover -s tests -v` for tests. The first install requires package downloads. Voice input needs a microphone capable of 16 kHz mono recording, Windows desktop microphone access, and an installed System.Speech-compatible recognition language. Voice output uses installed Windows speech voices. Hold F8 or **Hold to talk**, release, review the draft, then press Enter. **Speak** reads the last reply.

## Local language model

The command engine starts without a model. For open-ended conversation, install Ollama on the laptop, enable local-only mode with `OLLAMA_NO_CLOUD=1` in its service environment, and restart Ollama. With the service running, use `ollama pull qwen2.5:1.5b` to download the optional CPU model. NOLAN sends chat to the loopback Ollama API on port 11434. Model replies are display text. The latest four conversational exchanges supply context. Tool output and stored personal notes are excluded from the model prompt.

## Try the tools

| Input | Behavior |
|---|---|
| Why is my laptop slow? | Samples CPU, RAM and disk utilization |
| Find my notes about algorithms | Searches approved filenames recursively |
| Read notes.md / Summarize notes.pdf | Reads bounded content or selects representative sentences from the extracted passage |
| Remember that I prefer concise answers / Recall | Stores or lists explicit personal notes |
| Open Notepad / Switch to Notepad | Requests permission, then activates a matching window |
| Type hello into Notepad | Targets an empty supported Notepad editor, clicks, types, and checks its contents |
| Type hello and save it as a test document | Creates test-document.txt directly in the approved folder and reads it back. An existing file is preserved. |
| Prepare my coding environment | Samples system use and opens Notepad, reporting each step |
| Search Wikipedia for algorithms | Shows the outbound query for approval and returns linked results |
| Look up package pystray | Retrieves current public PyPI package metadata and its source link |
| Stop everything / Resume | Requests cancellation and pauses or resumes computer-changing tools |
| List voices / History / Audit | Lists available voices, saved conversation, or tool outcomes |

The dashboard and compact always-on-top view share a session. **Tray** hides the window on Windows. Use its menu to show NOLAN, stop or exit. Escape stops tasks in the window. Ctrl+Alt+F12 requests Stop system-wide on Windows while the dashboard process is running.

## Settings and private data

Start once to create `%LOCALAPPDATA%\Nolan`. Copy config.example.json there as config.json, edit it, and restart. Linux uses ~/.local/share/Nolan by default. The default approved folder is Documents **inside** this application data directory.

| Setting | Default and effect |
|---|---|
| approved_folder | Optional absolute path to an existing trusted directory. Choose a narrow folder owned by you. |
| model / voice | Local Ollama model tag / installed voice name. An empty voice selects the Windows default. |
| safe_mode | false. Set true to disable app activation, editing, workflow launch and file creation. |
| network | true. Set false to disable public web tools. Local Ollama remains available. |
| microphone | true. Set false to disable push-to-talk. |
| disabled_tools | Empty list. Use route names from nolan/core.py, e.g. ["status","web","type"]. |
| save_conversations | false. Opt in to save chat, explicit memory commands and system conversations across restarts. |

SQLite stores explicit notes and action outcomes even with transcript saving off. Audit rows contain timestamps, tool names and outcomes. The database is local plaintext. Anyone with access to your user files can read it. Common secret patterns are rejected but detection is incomplete. Keep sensitive data out of conversation. To back up, exit NOLAN and copy nolan.sqlite and config.json to a private location.

## Linux development

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m nolan --cli
```

On the managed cloud machine, run `export XDG_DATA_HOME=/workspace/.nolan-data` before launching NOLAN so SQLite uses writable persistent storage.

The GUI test runs with an active display. Use Python 3.12 with Tk. See [engineering and security](ENGINEERING.md) and [verification, limitations and manual checks](DEVELOPMENT_STATUS.md).

## Hands-free voice on Windows

Click **Enable Hey Nolan** in the dashboard. Leave the app running on an awake laptop. Say **“Hey Nolan, how much memory am I using?”** or say **“Hey Nolan”**, wait for the Windows sound, then ask. Windows System.Speech handles recognition locally with the default microphone and an installed English speech recognizer. The system usage response works offline without Ollama. NOLAN speaks the reply and returns to standby. During a spoken reply say **“Stop”** to interrupt it. The dashboard Stop button also turns off wake listening. The tray menu can toggle it while the window is hidden. Wake listening starts disabled on each launch.

For hands-free conversation, say “Hey Nolan, ask what is a prime number?” with Ollama running. For desktop commands, say “Hey Nolan, open Notepad” directly. Wake listening uses command phrases and explicit dictation prefixes to limit spurious transcripts. You can still use F8 to dictate arbitrary text and review it before sending.
