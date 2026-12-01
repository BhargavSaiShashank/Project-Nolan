import os
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from . import windows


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
    log = ScrolledText(box, wrap="word", state="disabled", background="#101820", foreground="#e8f0f2", padx=10, pady=8)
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
        nonlocal busy
        if label == "Listening" and not engine.flags["microphone"]:
            state.set("Microphone disabled")
            return
        if busy:
            return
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
                    pystray.MenuItem("Stop", lambda: (engine.stop(), audio.set(), events.put(("stop", None)))),
                    pystray.MenuItem("Exit", lambda: events.put(("exit", None)))))
                tray.run_detached()
            root.withdraw()
        except Exception:
            messagebox.showerror("Tray unavailable", "Check the Windows desktop dependencies.")

    def poll():
        nonlocal busy, last
        while not events.empty():
            kind, data = events.get()
            if kind == "confirm":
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
                busy = False
                state.set("Ready")
                if kind == "draft" and not audio.is_set():
                    field.delete(0, "end")
                    if (data or "").strip().lower().rstrip(".") in {"stop", "stop everything"}:
                        stop()
                    else:
                        field.insert(0, data or "")
                    field.focus_set()
                elif kind == "reply":
                    last = data
                    append("Nolan · " + data)
        root.after(60, poll)

    def close():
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
