# Development status

## Implemented and verified

Linux Python 3.12 ran 14 automated tests with a virtual X display. A real dashboard submission wrote a memory, and switching to floating mode resized the window. Tests exercised command routing, permission callbacks, stop during confirmation, paused desktop actions, safe file creation and read-back, traversal and symlink denial, PDF extraction and summary, persistent memory and opt-in history, disabled tools, and offline diagnostics. A controlled loopback HTTP server verified the Ollama request, response and two-turn context. The Windows workflow used a controlled adapter. Tests also exercised safe mode and secret-pattern rejection. A separate live PyPI lookup returned pystray 0.19.5 and its public package link.

One Linux dashboard idle sample used 29.9 MiB RSS and 0.5% CPU over two seconds. One fresh CLI status invocation took 0.27 s including its 0.2 s CPU sample and peaked at 13,952 KiB RSS. These measurements exclude models, speech and Windows services.

## Implemented and awaiting manual verification

Run on a standard-user Windows 11 desktop. Use a private disposable approved folder and an empty Notepad window.

- [ ] Install with scripts/setup.ps1, launch with scripts/launch.ps1 and run the tests. The symlink security fixture can require Windows Developer Mode.
- [ ] Open and switch to Notepad. Decline once and verify no action occurs. Approve, then verify activation. Type hello into Notepad and inspect the editor.
- [ ] Create the test document, inspect its content, and repeat with different text. Verify the original survives.
- [ ] Hold F8, speak and release. Verify that recognized text remains editable before submission. Test missing microphone, disabled microphone and the 15-second capture limit.
- [ ] List voices, configure one installed voice, speak a reply and interrupt it. Check tray hide/show, Stop, Exit and Ctrl+Alt+F12 while another application is focused.
- [ ] Try search, remember, recall and diagnostics with Wi-Fi off. Restart and verify notes and opt-in transcripts.
- [ ] Enable safe_mode, attempt editor input, and verify denial. Stop during confirmation and verify the action cannot run until resumed.
- [ ] Start a local Ollama model and verify a two-turn conversation and service-offline recovery. Measure RAM, CPU and latency on the owner's laptop.
- [ ] Approve a Wikipedia query, open a source and compare the title. Decline a second query. Verify that instructions found in a document are displayed as text.

## Partially implemented

Search matches filenames. PDF summaries are extractive and bounded; scanned pages need OCR. Desktop input supports a limited set of Notepad controls. The coding workflow is fixed. Memory supports explicit notes, optional conversations, inspection and offline database backup. It lacks structured correction, deletion, expiration and export UI. The UI provides a shared conversation dashboard, small floating view and tray menu. Settings use JSON. Spoken Stop is recognized from captured dictation; the microphone does not monitor for interruptions while another action runs. Global Stop is available only in the Windows GUI. Some OS and network calls finish before cancellation takes effect. The engine runs one task per instance; do not run concurrent instances against the same desktop.

## Blocked

No Windows desktop, physical microphone, SAPI voices or live Ollama endpoint were present in the cloud run. The HTTPS proxy denied the Wikipedia connection with HTTP 403. Its domain was proposed for the environment draft. Live model quality, Windows resource use and device behavior remain unmeasured.

## Planned

First validate native Windows controls, stop latency and audio on the target laptop. Next isolate PDF parsing, strengthen private-data controls and add a memory management UI. Later priorities include incremental content indexing, configurable workflows, renderer-independent accessibility, optional cloud reasoning, reminders and wake-word support.

## Hands-free milestone update

Implemented opt-in wake listening in the dashboard and tray, same-utterance and two-stage commands, spoken replies, and a Stop grammar during speech. Added the offline memory-usage question route and fixed transcript sizing. The GUI integration test uses controlled speech adapters. Windows microphone recognition, wake accuracy, echo, interrupt latency, tray behavior, and idle CPU with listening enabled still require native verification. Start with Windows and recovery after sleep remain pending.

The two-stage Windows wake flow now loads built-in command phrases and free dictation before playing the chime, and allows ten seconds for speech to begin. An empty or low-confidence result produces a retry message in the dashboard. The controlled GUI test covers a missed command followed by a successful retry. Native speech accuracy still needs a Windows microphone test.

Windows user testing confirmed wake detection and repeated follow-up misses. The listener now also uses a fixed grammar for one-breath requests such as “Hey Nolan system information”. It finishes a short audible cue before starting separate command recognition. Low-confidence transcripts and unknown single words stay available for review. Live microphone accuracy remains unverified after these changes.

Windows user testing confirmed a spoken system-information request returned live readings and audible speech. Repeated unrelated transcripts also reached chat. Both wake recognition stages now constrain dictation to explicit prefixes, and the UI holds unrequested chat transcripts for review. Recognition accuracy after this change awaits native verification.
