import os
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from . import windows
from .core import route


def dashboard(engine):
    root = tk.Tk()
    root.title("NOLAN")
    root.geometry("740x490")
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background="#172029", foreground="#edf3f6")
    style.configure("TEntry", fieldbackground="#253441", insertcolor="white")
    style.configure("TButton", padding=(7, 4))
    style.map("TButton", background=[("active", "#375468")])
    box = ttk.Frame(root, padding=12)
    box.pack(fill="both", expand=True)
    state = tk.StringVar(value="Ready")
    ttk.Label(box, textvariable=state).pack(anchor="w")
    log = ScrolledText(box, height=1, width=1, wrap="word", state="disabled", background="#101820", foreground="#e8f0f2", padx=10, pady=8)
    log.pack(fill="both", expand=True)
    field = ttk.Entry(box)
    field.pack(fill="x", pady=6)
    row = ttk.Frame(box)
    row.pack(fill="x")
    events = queue.Queue()
    busy = False
    compact = False
    audio = threading.Event()
    released = threading.Event()
    closed = threading.Event()
    tray = None
    last = ""

    wake_enabled = False
    listener = None
    activity = "Ready"

    def cancel_listener():
        if listener is not None:
            listener.set()

    def set_wake():
        nonlocal wake_enabled
        if not engine.flags["microphone"]:
            state.set("Microphone disabled in settings")
            return
        wake_enabled = not wake_enabled
        wake_button.configure(text="Mute wake word" if wake_enabled else "Enable Hey Nolan")
        cancel_listener()
        state.set(activity)

    def arm_listener():
        nonlocal listener
        if not wake_enabled or listener is not None or (busy and activity != "Speaking"):
            return
        token = listener = threading.Event()
        interrupt = busy
        if not interrupt:
            state.set("Listening for Hey Nolan")

        def recognize():
            try:
                text = windows.wake_command(token, stop_only=interrupt)
                events.put(("heard", (token, interrupt, text, False)))
            except Exception:
                events.put(("heard", (token, interrupt, "", True)))
        threading.Thread(target=recognize, daemon=True).start()

    def append(text):
        log.configure(state="normal")
        log.insert("end", text + "\n\n")
        log.see("end")
        log.configure(state="disabled")

    def approve(message):
        answer = []
        ready = threading.Event()
        events.put(("confirm", (message, answer, ready)))
        ready.wait()
        return bool(answer and answer[0])

    def start(label, fn, kind):
        nonlocal busy, activity
        if label == "Listening" and not engine.flags["microphone"]:
            state.set("Microphone disabled")
            return
        if busy:
            return
        cancel_listener()
        activity = label
        busy = True
        audio.clear()
        state.set(label)

        def worker():
            try:
                result = fn()
            except Exception as exc:
                result = f"Unavailable ({type(exc).__name__}). Check Windows device and language settings."
                events.put(("reply", result))
            else:
                events.put((kind, result))
        threading.Thread(target=worker, daemon=True).start()

    def send(event=None):
        text = field.get().strip()
        if text.lower() in {"stop", "stop everything", "stop everything."}:
            stop()
            return
        if text and not busy:
            field.delete(0, "end")
            append("You · " + text)
            start("Working", lambda: engine.run(text, approve), "reply")

    def stop():
        if wake_enabled:
            set_wake()
        audio.set()
        engine.stop()
        state.set("Stopping" if busy else "Ready")

    shortcuts = ttk.Frame(box)
    shortcuts.pack(fill="x")
    def shortcut(command):
        if not busy:
            field.delete(0, "end")
            field.insert(0, command)
            send()
    for title, command in [("System", "status"), ("Memory", "recall"), ("History", "history"),
                           ("Activity log", "audit"), ("Commands", "help")]:
        ttk.Button(shortcuts, text=title, command=lambda c=command: shortcut(c)).pack(side="left")

    wake_button = ttk.Button(shortcuts, text="Enable Hey Nolan", command=set_wake)
    wake_button.pack(side="left")

    def toggle():
        nonlocal compact
        compact = not compact
        if compact:
            shortcuts.pack_forget()
        else:
            shortcuts.pack(fill="x")
        root.attributes("-topmost", compact)
        root.geometry("670x180" if compact else "740x490")

    def hide():
        nonlocal tray
        try:
            import pystray
            from PIL import Image, ImageDraw
            if tray is None:
                icon = Image.new("RGB", (64, 64), "#18283a")
                ImageDraw.Draw(icon).text((24, 24), "N", fill="white")
                tray = pystray.Icon("Nolan", icon, "NOLAN", pystray.Menu(
                    pystray.MenuItem("Show NOLAN", lambda: events.put(("show", None)), default=True),
                    pystray.MenuItem("Toggle wake word", lambda: events.put(("toggle_wake", None))),
                    pystray.MenuItem("Stop", lambda: (engine.stop(), audio.set(), events.put(("stop", None)))),
                    pystray.MenuItem("Exit", lambda: events.put(("exit", None)))))
                tray.run_detached()
            root.withdraw()
        except Exception:
            messagebox.showerror("Tray unavailable", "Check the Windows desktop dependencies.")

    poll_timer = None

    def poll():
        nonlocal busy, last, listener, activity, poll_timer
        poll_timer = None
        while not events.empty():
            kind, data = events.get()
            if kind == "toggle_wake":
                set_wake()
            elif kind == "heard":
                token, interrupt, text, failed = data
                if token is not listener:
                    continue
                listener = None
                if token.is_set() or not wake_enabled:
                    continue
                if failed:
                    set_wake()
                    append("Wake listening stopped. Check Windows microphone permissions and installed speech recognition language.")
                elif interrupt:
                    if busy and activity == "Speaking" and text.text == "stop":
                        audio.set()
                elif text.text and not busy:
                    uncertain = text.review
                    text = text.text
                    explicit_chat = text.casefold().startswith("ask ")
                    if uncertain or (route(text)[0] == "chat" and not explicit_chat):
                        append(f'Heard “{text}”. Edit the command below and press Enter to send it.')
                        if not field.get():
                            field.insert(0, text)
                            field.selection_range(0, "end")
                            field.focus_set()
                        continue
                    append("You · " + text)
                    start("Working", lambda command=text: engine.run(command, approve), "voice_reply")
                elif not busy:
                    append("I heard Hey Nolan but missed the command. Try saying “Hey Nolan system information” in one breath.")
            elif kind == "confirm":
                message, answer, ready = data
                answer.append(messagebox.askyesno("Allow this action?", message))
                ready.set()
            elif kind == "exit":
                close()
                return
            elif kind == "show":
                root.deiconify()
            elif kind == "hotkey_error":
                append("Ctrl+Alt+F12 is unavailable. Use Stop or Escape.")
            elif kind == "stop":
                stop()
            else:
                cancel_listener()
                activity = "Ready"
                busy = False
                state.set("Ready")
                if kind == "draft" and not audio.is_set():
                    field.delete(0, "end")
                    if (data or "").strip().lower().rstrip(".") in {"stop", "stop everything"}:
                        stop()
                    else:
                        field.insert(0, data or "")
                    field.focus_set()
                elif kind in {"reply", "voice_reply"}:
                    last = data
                    append("Nolan · " + data)
                    if kind == "voice_reply" and wake_enabled and not audio.is_set():
                        start("Speaking", lambda reply=data: windows.speak(reply, engine.voice, audio), "spoken")
        arm_listener()
        poll_timer = root.after(60, poll)

    def close():
        if poll_timer is not None:
            root.after_cancel(poll_timer)
        closed.set()
        stop()
        if tray:
            tray.stop()
        root.destroy()

    for label, fn in [("Send", send), 
                      ("Speak", lambda: start("Speaking", lambda: windows.speak(last, engine.voice, audio), "spoken")),
                      ("Stop", stop), ("Float", toggle), ("Tray", hide)]:
        ttk.Button(row, text=label, command=fn).pack(side="left")
    def press(event):
        if not busy:
            released.clear()
            start("Listening", lambda: windows.listen(audio, released), "draft")

    mic = ttk.Button(row, text="Hold to talk")
    mic.pack(side="left")
    mic.bind("<ButtonPress-1>", press)
    root.bind_all("<ButtonRelease-1>", lambda _: released.set(), add="+")
    root.bind("<KeyPress-F8>", press)
    root.bind("<KeyRelease-F8>", lambda _: released.set())
    if os.name == "nt":
        threading.Thread(target=windows.global_stop, args=(
            lambda: (engine.stop(), audio.set(), events.put(("stop", None))), closed,
            lambda: events.put(("hotkey_error", None))), daemon=True).start()
    root.minsize(650, 160)
    field.bind("<Return>", send)
    root.bind("<Escape>", lambda _: stop())
    root.protocol("WM_DELETE_WINDOW", close)
    append("Type help for commands. Hold F8 to dictate one utterance for review.")
    field.focus_set()
    poll()
    root.mainloop()
