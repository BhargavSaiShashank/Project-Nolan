# Architecture and permissions

The terminal and Tk dashboard send owner input to Engine.run. Each engine owns one active task, a cancellation event and a pause flag protected by a lock. Busy requests return immediately. Tk performs I/O on worker threads and marshals results and permission prompts back onto its event loop. Stop bypasses the normal command path. Windows speech processes are polled for cancellation. A running network request or PDF parser must return before the worker is available again. An already issued OS action can take effect even after Stop.

The ordered ROUTES registry maps full user utterances to named handlers. Unknown conversation goes to local Ollama. Databases, documents, webpages and model replies never re-enter the router. SQLite uses bound parameters and one connection per operation. SQLite row IDs and timestamps identify entries. Audit and explicit memory are distinct from optional transcripts. File reads resolve relative names against the approved root and limit input size. Filename search caps results at 50. Text extraction reads up to 16,000 characters, or the first four PDF pages. Untrusted PDFs should be isolated before use; this implementation runs the parser in process.

## Permission model

Read-only tools use the configured folder and feature flags. External searches request confirmation including the query. Routine desktop actions also request confirmation. The file writer creates a new fixed-name document exclusively. Editor input is restricted to supported empty Notepad controls and a narrow literal character set. Shell text and executable paths cannot be supplied by the model. The PowerShell bridge runs fixed scripts, with voice names and text supplied as data. There are no administrator, delete, financial, plugin installation or arbitrary execution tools. The Windows owner account is the trust boundary. This design assumes trusted configuration and an approved directory that other processes do not maliciously modify during an operation.

## Extending a skill

1. Register a full-string route and validate its arguments, lengths and allowed values. Use an explicit, reviewed handler in Engine.execute.
2. Classify its effects. Add actionable consent text to CONSENT, enforce safe mode and disabled tools, and apply the same rules to any workflow invoking it.
3. Implement a bounded adapter, check cancellation between effects, and verify the resulting state. Return partial completion precisely.
4. Add positive, denied, stopped, malformed-input and adapter-failure tests. Use temporary data. Show meaningful help and document new settings.

Keep tool registration static. No dynamic plugins or generated code are loaded.
