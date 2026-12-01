import json
from dataclasses import dataclass
import os
import subprocess
import time
from pathlib import Path


def powershell(script, token, *, timeout=25, **values):
    if os.name != "nt":
        raise ValueError("Requires a Windows desktop")
    system = Path(os.environ["SystemRoot"]) / "System32"
    exe = system / "WindowsPowerShell/v1.0/powershell.exe"
    with subprocess.Popen([str(exe), "-NoProfile", "-NonInteractive", "-Command",
                           "$ErrorActionPreference='Stop';" + script],
                          env={**os.environ, **values}, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW) as process:
        deadline = time.monotonic() + timeout if timeout is not None else None
        while True:
            if token.is_set() or (deadline is not None and time.monotonic() > deadline):
                process.kill()
                process.communicate()
                raise ValueError("Windows operation stopped or timed out")
            try:
                out, err = process.communicate(timeout=.1)
                break
            except subprocess.TimeoutExpired:
                pass
        if process.returncode:
            raise ValueError("Windows operation failed. Check the desktop, language pack and audio devices.")
        return out.decode("utf-8", errors="replace").strip()


ENC = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);"
VOICE = ENC + "Add-Type -AssemblyName System.Speech;"
SYNTH = VOICE + "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"


def listen(token, released):
    import tempfile
    import wave
    import sounddevice
    if os.name != "nt":
        raise ValueError("Dictation requires Windows")
    with tempfile.TemporaryDirectory() as tmp:
        recording = str(Path(tmp)/"utterance.wav")
        with wave.open(recording, "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", ""))
            with sounddevice.RawInputStream(samplerate=16000, channels=1, dtype="int16") as mic:
                for _ in range(150):
                    if token.is_set() or released.is_set():
                        break
                    data, overflow = mic.read(1600)
                    if overflow:
                        raise ValueError("Microphone buffer overflow")
                    wav.writeframes(bytes(data))
        if token.is_set():
            return ""
        return powershell(VOICE + "$r=New-Object System.Speech.Recognition.SpeechRecognitionEngine;"
                          "$r.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar));"
                          "$r.SetInputToWaveFile($env:NOLAN_WAV);$r.Recognize().Text",
                          token, NOLAN_WAV=recording)


def global_stop(callback, closed, unavailable):
    import ctypes
    from ctypes import wintypes
    user = ctypes.windll.user32
    if not user.RegisterHotKey(None, 1, 0x4003, 0x7B):  # Ctrl+Alt+F12
        unavailable()
        return
    msg = wintypes.MSG()
    try:
        while not closed.wait(.05):
            if user.PeekMessageW(ctypes.byref(msg), None, 0x0312, 0x0312, 1):
                callback()
    finally:
        user.UnregisterHotKey(None, 1)


def speak(text, voice, token):
    powershell(SYNTH + "if($env:NOLAN_VOICE){$s.SelectVoice($env:NOLAN_VOICE)};"
               "$s.Speak($env:NOLAN_TEXT)", token, NOLAN_TEXT=text[:1500], NOLAN_VOICE=voice)


def notepad(token, launch):
    script = ("Start-Process (Join-Path $env:SystemRoot 'System32/notepad.exe');" if launch else "")
    return powershell(script + "$w=New-Object -ComObject WScript.Shell;"
                      "foreach($i in 1..25){foreach($p in @(Get-Process notepad -ErrorAction SilentlyContinue)){"
                      "if($p.MainWindowHandle -and $w.AppActivate($p.Id)){return 'Activated Notepad window.'}};"
                      "Start-Sleep -Milliseconds 150};throw 'No window'", token)


def type_in_notepad(text, token):
    """Deliver mouse and character messages only to an empty Notepad editor."""
    if os.name != "nt":
        raise ValueError("Requires Windows")
    from pywinauto import Desktop
    import psutil
    for window in Desktop(backend="win32").windows(class_name="Notepad"):
        if psutil.Process(window.process_id()).name().lower() != "notepad.exe":
            continue
        for edit in window.descendants():
            if edit.class_name() not in {"Edit", "RichEditD2DPT"} or edit.window_text():
                continue
            if token.is_set():
                return "Stopped."
            edit.click(coords=(4, 4))
            for char in text:
                if token.is_set():
                    return "Stopped. The editor may contain partial text."
                edit.send_message_timeout(0x0102, ord(char), 1, timeout=1)
            if edit.window_text() != text:
                raise ValueError("Could not verify editor text")
            return "Typed and verified text in an empty Notepad editor."
    raise ValueError("Open an empty supported Notepad editor first")


@dataclass(frozen=True)
class WakeResult:
    text: str = ""
    review: bool = False


def wake_command(token, *, stop_only=False):
    """Recognize one local wake request, or only Stop during spoken output."""
    script = r"""
$r = New-Object System.Speech.Recognition.SpeechRecognitionEngine
try {
    $grammar = New-Object System.Speech.Recognition.GrammarBuilder
    $grammar.Culture = $r.RecognizerInfo.Culture
    $phrases = [System.Speech.Recognition.Choices]::new([string[]]@(
        'status', 'system information', 'how much memory am I using',
        'help', 'recall', 'open notepad', 'switch to notepad', 'stop everything',
        'prepare my coding environment', 'history', 'audit', 'list voices', 'resume'
    ))
    # Free dictation is available only after an explicit tool or chat prefix.
    function Add-PrefixedCommands([bool]$withWake) {
        $prefixes = [System.Speech.Recognition.Choices]::new([string[]]@(
            'ask', 'remember that', 'find', 'read', 'summarize', 'look up package',
            'search Wikipedia for', 'type'
        ))
        $builder = [System.Speech.Recognition.GrammarBuilder]::new()
        $builder.Culture = $r.RecognizerInfo.Culture
        if ($withWake) { $builder.Append('hey Nolan') }
        $builder.Append($prefixes)
        $builder.AppendDictation()
        $r.LoadGrammar([System.Speech.Recognition.Grammar]::new($builder))
    }
    if ($env:NOLAN_STOP_ONLY -eq '1') {
        $grammar.Append('stop')
    } else {
        $grammar.Append('hey Nolan')
        $fixed = [System.Speech.Recognition.GrammarBuilder]::new()
        $fixed.Culture = $r.RecognizerInfo.Culture
        $fixed.Append('hey Nolan')
        $fixed.Append($phrases)
        $inline = [System.Speech.Recognition.Grammar]::new($fixed)
        $inline.Priority = 1
        $r.LoadGrammar($inline)
    }
    $r.LoadGrammar([System.Speech.Recognition.Grammar]::new($grammar))
    if ($env:NOLAN_STOP_ONLY -ne '1') {
        Add-PrefixedCommands $true
    }
    $r.SetInputToDefaultAudioDevice()
    while (Get-Process -Id $env:NOLAN_PARENT -ErrorAction SilentlyContinue) {
        $heard = $r.Recognize([TimeSpan]::FromSeconds(4))
        if (!$heard -or $heard.Confidence -lt 0.72) { continue }
        if ($env:NOLAN_STOP_ONLY -eq '1') { return (ConvertTo-Json -Compress @{text="stop"; review=$false}) }
        $command = ($heard.Text -replace '^hey Nolan\b[ ,]*','').Trim()
        if ($command) { return (ConvertTo-Json -Compress @{text=$command; review=$false}) }
        $r.UnloadAllGrammars()
        $commands = [System.Speech.Recognition.GrammarBuilder]::new()
        $commands.Culture = $r.RecognizerInfo.Culture
        $commands.Append($phrases)
        $known = [System.Speech.Recognition.Grammar]::new($commands)
        $known.Priority = 1
        $r.LoadGrammar($known)
        Add-PrefixedCommands $false
        # Signal readiness only after both follow-up grammars have loaded.
        [Console]::Beep(880, 120)
        $next = $r.Recognize([TimeSpan]::FromSeconds(10))
        if ($next) { return (ConvertTo-Json -Compress @{text=$next.Text; review=($next.Confidence -lt 0.72)}) }
        return
    }
} finally { $r.Dispose() }
"""
    output = powershell(VOICE + script, token, timeout=None,
                      NOLAN_PARENT=str(os.getpid()), NOLAN_STOP_ONLY="1" if stop_only else "0")
    return WakeResult(**json.loads(output)) if output else WakeResult()
