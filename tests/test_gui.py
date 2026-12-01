import os
import tempfile
import tkinter as tk
import unittest
from tkinter import ttk
from unittest.mock import patch
from nolan.core import Engine
from nolan.ui import dashboard


@unittest.skipUnless(os.getenv("DISPLAY") or os.name == "nt", "requires desktop")
class Dashboard(unittest.TestCase):
    def test_send_and_float(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = tk.Tk()
            engine = Engine(tmp)
            result = []
            def exercise():
                box, = root.winfo_children()
                entry = next(w for w in box.winfo_children() if isinstance(w, ttk.Entry))
                entry.insert(0, "remember that GUI works")
                buttons = {b["text"]: b for row in box.winfo_children() if isinstance(row, ttk.Frame)
                           for b in row.winfo_children() if isinstance(b, ttk.Button)}
                buttons["Send"].invoke()
                buttons["Float"].invoke()
                root.after(400, finish)
            def finish():
                result.append((engine.recent("memory"),root.winfo_width()))
                root.tk.call(root.protocol("WM_DELETE_WINDOW"))
            root.after(100,exercise)
            root.after(2500,root.destroy)
            with patch("nolan.ui.tk.Tk",return_value=root):
                dashboard(engine)
            self.assertEqual(result,[("GUI works",670)])

    def test_wake_status_speaks_and_returns_to_standby(self):
        import threading
        from nolan import windows
        standby = threading.Event()
        spoken = []
        missed = threading.Event()
        drafts = iter([windows.WakeResult("if"), windows.WakeResult("moreno and"), windows.WakeResult("open Notepad", review=True)])
        def recognize(token, *, stop_only):
            if not stop_only and not missed.is_set():
                missed.set()
                return windows.WakeResult()
            if not stop_only and not standby.is_set():
                draft = next(drafts, None)
                if draft:
                    return draft
                standby.set()
                return windows.WakeResult("how much memory am I using?")
            token.wait(3)
            return windows.WakeResult()
        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(tmp)
            root = tk.Tk()
            seen = []
            def buttons(widget):
                for child in widget.winfo_children():
                    if isinstance(child, ttk.Button):
                        yield child
                    yield from buttons(child)
            def enable():
                next(b for b in buttons(root) if b["text"] == "Enable Hey Nolan").invoke()
            def check():
                if spoken and listener.call_count >= 2:
                    box, = root.winfo_children()
                    transcript = next(w for frame in box.winfo_children() for w in frame.winfo_children()
                                      if isinstance(w, tk.Text))
                    seen.append((transcript.get("1.0", "end"), spoken[0]))
                    root.tk.call(root.protocol("WM_DELETE_WINDOW"))
                else:
                    root.after(50, check)
            root.after(100, enable)
            root.after(200, check)
            root.after(4000, lambda: root.tk.call(root.protocol("WM_DELETE_WINDOW")))
            with patch("nolan.ui.tk.Tk", return_value=root), patch.object(
                windows, "wake_command", side_effect=recognize
            ) as listener, patch.object(windows, "speak", side_effect=lambda text, *_: spoken.append(text)):
                dashboard(engine)
            self.assertTrue(seen)
            transcript, response = seen[0]
            self.assertIn("missed the command", transcript)
            self.assertIn("Heard “moreno and”", transcript)
            self.assertNotIn("You · moreno and", transcript)
            self.assertIn("Heard “if”", transcript)
            self.assertIn("Heard “open Notepad”", transcript)
            self.assertNotIn("You · if", transcript)
            self.assertIn("RAM", response)
