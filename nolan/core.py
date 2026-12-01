import json
import os
import re
import sqlite3
import threading
from contextlib import closing
from pathlib import Path, PureWindowsPath

from . import services, windows

# Ordered, full-string routes. Only explicit user input reaches this table.
ROUTES = {
    "status": r"(?:status[.!]?|system information[.!]?|how much memory am i using[?.]?|why is my laptop slow\??)",
    "remember": r"remember (?:that )?(.+)",
    "recall": r"(?:recall|what do you remember\??)",
    "find": r"find (?:my notes about )?(.+)",
    "read": r"read (.+)",
    "summary": r"summari[sz]e (.+)",
    "package": r"look up package ([a-z0-9][a-z0-9._-]{0,99})",
    "web": r"search (?:the internet|wikipedia) for (.+)",
    "open": r"open notepad\.?",
    "switch": r"switch to notepad\.?",
    "workflow": r"prepare my coding environment\.?",
    "type": r"type ([a-zA-Z0-9 ,.!?]{1,250}) into notepad",
    "save_test": r"type (.{1,500}) and save it as a test document\.?",
    "voices": r"list voices",
    "history": r"history",
    "audit": r"audit",
    "help": r"help",
}
CONSENT = {"package": "Send this package name to PyPI", "type": "Click an empty Notepad editor and type", "save_test": "Create test-document.txt in the approved folder with this text", "web": "Send this query to Wikipedia", "open": "Launch and focus Notepad",
           "switch": "Focus Notepad", "workflow": "Sample system usage and launch Notepad"}
HELP = "Commands: status, remember that …, recall, history, find …, read <relative path>, summarize <relative path>, search Wikipedia for …, look up package <name>, open Notepad, switch to Notepad, prepare my coding environment, type <text> into Notepad, type <text> and save it as a test document, list voices, audit, stop everything, resume. Other messages go to local Ollama."


def route(text):
    text = re.sub(r"^nolan[, ]+","",text.strip(),flags=re.I)
    for name, pattern in ROUTES.items():
        match = re.fullmatch(pattern, text, re.I)
        if match:
            return name, match.group(1).strip() if match.groups() else ""
    if re.match(r"(delete|remove|upload|execute|run|install plugin)\b", text, re.I):
        return "deny", ""
    return "chat", text


class Engine:
    def __init__(self, home=None):
        self.home = Path(home or Path(os.getenv("LOCALAPPDATA") or os.getenv("XDG_DATA_HOME") or Path.home()/".local/share")/"Nolan")
        self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        cfg = self.home/"config.json"
        settings = json.loads(cfg.read_text(encoding="utf8")) if cfg.exists() else {}
        self.root = Path(settings.get("approved_folder", self.home/"Documents")).expanduser().resolve()
        if "approved_folder" not in settings:
            self.root.mkdir(exist_ok=True)
        if not self.root.is_dir():
            raise ValueError("approved_folder must be an existing directory")
        self.disabled = settings.get("disabled_tools", [])
        if not isinstance(self.disabled, list) or set(self.disabled) - (set(ROUTES) | {"chat"}):
            raise ValueError("Unknown disabled tool")
        self.flags = {}
        for key, default in (("safe_mode", False), ("network", True), ("microphone", True), ("save_conversations", False)):
            value = settings.get(key, default)
            if type(value) is not bool:
                raise ValueError(key + " must be true or false")
            self.flags[key] = value
        self.dialog = []
        self.paused = False
        self.model = settings.get("model", "qwen2.5:1.5b")
        self.voice = settings.get("voice", "")
        if not all(isinstance(v, str) for v in (self.model, self.voice)):
            raise ValueError("model and voice must be strings")
        self.db = self.home/"nolan.sqlite"
        self.sql("CREATE TABLE IF NOT EXISTS entries(kind TEXT, value TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)")
        self.lock = threading.Lock()
        self.active = None

    def sql(self, statement, args=()):
        with closing(sqlite3.connect(self.db)) as db, db:
            return db.execute(statement, args).fetchall()

    def store(self, kind, value):
        self.sql("INSERT INTO entries(kind,value) VALUES (?,?)", (kind, value))

    def recent(self, kind):
        rows = self.sql("SELECT value FROM entries WHERE kind=? ORDER BY rowid DESC LIMIT 20", (kind,))
        return "\n".join(r[0] for r in reversed(rows)) or "No entries yet."

    def stop(self):
        with self.lock:
            self.paused = True
            if self.active:
                self.active.set()
        return "Stop requested. In-flight system and network calls may need to finish. Type resume to re-enable desktop actions."

    def path(self, value):
        raw = Path(value)
        if (raw.is_absolute() or ".." in raw.parts or ":" in value or
                any(PureWindowsPath(part).is_reserved() for part in raw.parts)):
            raise ValueError("Use a path relative to the approved folder")
        path = (self.root/raw).resolve(strict=True)
        if not path.is_relative_to(self.root) or not path.is_file():
            raise ValueError("Outside approved files")
        return path

    def run(self, text, confirm=lambda _: False):
        if text.strip().lower() in {"stop", "stop everything", "stop everything."}:
            return self.stop()
        if not text.strip() or len(text) > 4000:
            return "Enter 1–4000 characters."
        if re.search(r"(password|passphrase|api[ _-]?key|access[ _-]?token|bearer)\s*[:= ]|"
                     r"\b(?:gh[pousr]_|sk-)[a-zA-Z0-9_-]{10,}|\b(?:\d[ -]?){13,19}\b", text, re.I):
            return "That looks like sensitive information. Remove it before continuing."
        with self.lock:
            if text.strip().lower() == "resume":
                self.paused = False
                return "Resumed."
            if self.active:
                return "Busy. Stop the current task first."
            token = self.active = threading.Event()
        name, arg = route(text)
        try:
            blocked = (name in self.disabled or (name in {"web", "package"} and not self.flags["network"])
                       or (name == "workflow" and {"status", "open"}.intersection(self.disabled))
                       or (name in {"open", "switch", "workflow", "save_test", "type"}
                           and (self.flags["safe_mode"] or self.paused)))
            if blocked:
                status, result = "denied", "Tool disabled by settings or Stop. Type resume to clear Stop."
            elif name in CONSENT and not confirm(CONSENT[name] + (" — " + arg if arg else "")):
                status, result = "denied", "Permission declined."
            elif token.is_set():
                status, result = "stopped", "Stopped."
            else:
                result = self.execute(name, arg, token)
                status = "denied" if name == "deny" else "completed"
                if name == "workflow" and result.endswith("step failed."):
                    status = "partial"
            if token.is_set():
                status, result = "stopped", "Stopped. Any action already issued may have taken effect."
            self.store("audit", f"{name} {status}")
            # Private transcripts are distinct from the argument-free audit trail.
            if self.flags["save_conversations"] and name in {"chat", "remember", "status"}:
                self.store("conversation", text + "\n" + result[:4000])
            return result
        except Exception as exc:
            self.store("audit", name + " failed")
            return f"{name} unavailable ({type(exc).__name__}). " + (
                "Check the local Ollama service and configured model." if name == "chat"
                else "Check the approved path, provider, or device.")
        finally:
            with self.lock:
                self.active = None

    def execute(self, name, arg, token):
        if name == "deny":
            return "This action is outside the enabled tools. Use status or find for inspection."
        if name == "help":
            return HELP
        if name == "remember":
            self.store("memory", arg)
            return "Remembered: " + arg
        if name == "audit":
            return self.recent("audit")
        if name in {"recall", "history"}:
            return self.recent("memory" if name == "recall" else "conversation")
        if name == "type":
            return windows.type_in_notepad(arg, token)
        if name == "save_test":
            if self.root.resolve(strict=True) != self.root:
                raise ValueError("Approved folder has moved")
            path = self.root/"test-document.txt"
            with path.open("x", encoding="utf8") as stream:
                stream.write(arg)
            if self.path(path.name).read_text(encoding="utf8") != arg:
                raise ValueError("Read-back failed")
            return "Saved and verified " + str(path)
        if name == "status":
            return services.metrics()
        if name == "find":
            results = []
            for folder, dirs, files in os.walk(self.root):
                dirs[:] = [d for d in dirs if not (Path(folder)/d).is_symlink()
                           and not os.path.isjunction(Path(folder)/d)]
                for file in files:
                    if token.is_set():
                        return "Stopped."
                    if arg.casefold() in file.casefold():
                        relative = (Path(folder)/file).relative_to(self.root)
                        try:
                            self.path(relative.as_posix())
                        except (ValueError, OSError):
                            continue
                        results.append(str(relative))
                        if len(results) == 50:
                            return "\n".join(results)
            return "\n".join(results) or "No matching filenames."
        if name in {"read", "summary"}:
            content = services.document(self.path(arg)).strip()
            if name == "summary":
                return "Extractive summary of " + arg + ":\n" + services.summarize(content) if content else "No extractable text."
            return content or "No extractable text."
        if name == "package":
            return services.package(arg)
        if name == "web":
            return services.web(arg)
        if name == "workflow":
            sample = services.metrics()
            if token.is_set():
                return sample
            try:
                return sample + "\n" + windows.notepad(token, True)
            except (OSError, ValueError):
                return sample + "\nNotepad step failed."
        if name in {"open", "switch"}:
            return windows.notepad(token, name == "open")
        if name == "voices":
            return windows.powershell(windows.SYNTH + "$s.GetInstalledVoices().VoiceInfo.Name", token)
        if name != "chat":
            raise ValueError("Unknown tool")
        rows = (self.sql("SELECT value FROM entries WHERE kind='dialog' ORDER BY rowid DESC LIMIT 4")
                if self.flags["save_conversations"] else reversed(self.dialog))
        history = []
        for (encoded,) in reversed(list(rows)):
            user, assistant = json.loads(encoded)
            history.extend([{"role": "user", "content": user}, {"role": "assistant", "content": assistant}])
        reply = services.chat(arg, self.model, history)
        if not isinstance(reply, str) or not reply.strip():
            raise ValueError("Empty model response")
        if not token.is_set():
            encoded = json.dumps([arg[:2000], reply[:2000]])
            if self.flags["save_conversations"]:
                self.store("dialog", encoded)
            else:
                self.dialog = (self.dialog + [(encoded,)])[-4:]
        return reply
