<!-- coderabbit-ai-generated:v1 -->

# Phase 4: assistant tasks

Phase 4 adds local reminders, timers, alarms, to-dos and notes. The task database is independent of conversation memory. Task Center UI and calendar integrations belong to later phases. No new HTTP endpoints or remote services are introduced.

## Run (Windows 11, PowerShell, repository root)

Use Python 3.12 and a short checkout path such as `C:\TARA`. If you already have a working Phase 3 venv and voice assets, keep them and install the updated requirements:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-voice.txt
.\.venv\Scripts\python.exe -m sounddevice
.\.venv\Scripts\python.exe main.py --voice
```

For a fresh venv: `py -3.12 -m venv .venv`. Provision the local Kokoro/STT models using VOICE.md before starting voice mode. Its older STT download example uses base.en; the current config uses small.en. Either set `voice.stt_model` to the installed base.en directory or explicitly download the selected small.en model:

```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-small.en', local_dir='data/models/faster-whisper-small.en')"
```

Set `voice.input_device` and `voice.output_device` in config.yaml to sounddevice's current indexes (or `null` for OS defaults). Use headphones. All inference uses existing local voice adapters; no new voice or license change is introduced here. Tool commands work without Ollama; ordinary conversation still needs the configured local Ollama model.

Text-only mode:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

No activation is needed, avoiding PowerShell execution-policy issues. Start only one session per task database; a second scheduler fails with a clear ownership error. Exit text with `/quit`; Ctrl+C while voice is listening exits voice mode.

## Commands

| Command | Result |
|---|---|
| `remind me in 2 minutes to drink water` | One-shot spoken notification in voice mode |
| `set a timer for 10 seconds` | Persistent countdown |
| `set an alarm at 2026-12-01T07:00:00+05:30 to Wake up` | One-shot alarm with explicit timezone offset; use a future date |
| `add todo Buy milk` | Save a to-do |
| `write note My project idea` | Save a note preserving case |
| `list tasks` | Latest 500 tasks including completed records and IDs |
| `list reminders`, `list timers`, `list alarms`, `list todos`, `list notes` | Filter records |
| `complete todo FULL_ID` | Mark a pending to-do complete |
| `cancel task FULL_ID` | Ask for terminal confirmation, then cancel a pending item |

Prefix spoken commands with **Hey TARA**. Durations accept integer seconds/minutes/hours/days, or one/two/three/five/ten; limit is 1 second to 365 days. Alarms require ISO timestamps with an explicit offset; ambiguous “7 tomorrow” or recurring schedules are not implemented. Unsupported phrasing can fall through to chat: only a completed backend result containing a persisted task ID confirms scheduling. Notes and to-dos support creation, listing, completion/cancellation; cancellation retains the record and is not erasure.

The strict router bypasses the LLM, validates arguments, and uses the existing permission/audit boundary. Local creation/list/completion are SAFE; cancellation is CONFIRM. Untrusted email/web content elevates SAFE requests to CONFIRM. Notifications speak saved text without interpreting it as instructions. Every requested tool call and result is logged in `data/audit.jsonl`, as are notification attempts and deliveries. Audit write failure prevents delivery; failed speech stays pending for retry. Failures also appear on stderr.

## Acceptance: two-minute voice reminder survives restart

1. Start `main.py --voice`. Say **Hey TARA, remind me in 2 minutes to drink water**.
2. Verify recognized text and a completed result with `kind: reminder`, an ID and due time. Say **Hey TARA, list reminders** to inspect it if needed.
3. Exit while listening before two minutes elapse. Restart with the same command and config/database.
4. At the original due time, hear **Reminder: drink water**, without another wake command. The terminal also prints it. A restart does not reset the countdown.
5. Restart again and verify that it does not repeat. `list reminders` shows `state: delivered`; audit.jsonl contains requested/delivered notification records with the same task ID.
6. Repeat, but keep TARA stopped past the due time. It speaks the overdue reminder after voice initialization on the next launch. Timers and alarms behave the same way.
7. Try the other commands above. Deny a cancellation first, then approve it; verify cancelled items never fire. Confirm notes and to-dos persist after restarting.

Windows must be awake and TARA running for on-time delivery. It cannot wake a sleeping laptop or speak while stopped. Polling defaults to one second (`tasks.poll_seconds`), plus synthesis and any current response. Voice startup must finish loading local models first. Microphone frames are discarded during output and a brief echo guard; headphones remain recommended.

## Unit tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests cover restart recovery, all five task types, explicit-offset alarms, failed speech retry, audit failure, untrusted-source confirmation, backup, schema rejection, actual APScheduler background delivery, process ownership and the actual voice-session notification callback using fake audio/TTS. They do not prove acoustic performance on your laptop.

## Persistence, backup and rollback

`tasks.database_path` defaults to `data/tasks.db`. SQLite commits before acknowledgement; UTC epoch deadlines survive process restarts. APScheduler only polls this store, so there are no serialized Python jobs. Past-due items fire oldest first, up to 50 per poll. Completed/cancelled records remain available locally.

Before upgrading a future task schema:

```powershell
.\.venv\Scripts\python.exe main.py --backup-tasks data\tasks-before-upgrade.db
.\.venv\Scripts\python.exe main.py --backup-memory data\memory-before-upgrade.db
.\.venv\Scripts\python.exe main.py --export-memory data\memory-before-upgrade.json
```

Destinations must be new files. This phase creates task schema version 1 and does not migrate memory. Unknown task schema versions are rejected. To roll back data, stop TARA and copy the task backup over `data\tasks.db` (adjust for config). To roll back Phase 4 entirely, restore the previous code/dependency versions and keep the separate task database for later recovery. Memory is unchanged. The database and audit contain plaintext task/note text: keep them private and back them up locally.

## What could go wrong

- Sleep, shutdown, missing models, broken devices, or running text mode prevent timely speech. Text mode prints due notifications; it does not synthesize them.
- A long spoken answer delays notifications. Large overdue batches speak sequentially. No OS service, wake-from-sleep integration, recurring jobs, audible repeating ring or snooze is included.
- Disk full, permissions or antivirus file locking can block SQLite/audit writes. Pending notifications retry each poll; fix the error shown in stderr. A backup file can also be locked by other Windows programs.
- A crash after speech but before recording delivery can repeat that notification. Delivery is at least once, not exactly once. Restarting from an older backup can replay already delivered tasks.
- Wall-clock changes affect deadlines; timers are persisted UTC deadlines, not monotonic stopwatches. DST does not reinterpret saved alarm instants; choose the intended UTC offset explicitly.
- STT can mishear times or content. Verify the returned task before relying on it. Wake detection is not speaker authentication. Microphone suppression is a feedback mitigation, not acoustic echo cancellation.
- The Tasks list returns the most recent 500 records; this phase has no pagination or note editor. Reminders are an assistant convenience, not a guaranteed critical alarm service.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:c41e51232169d6efb470c69718e9e8391c2eab4b6a3fc74b7bfbd99d3ea5dcdf -->

## Measured results (Linux sandbox)

- Python 3.12.14, APScheduler 3.11.2, NumPy 2.2.6: **53 tests passed in 0.884 seconds**, no skips.
- Real 120-second reminder: creator interpreter exited; restored scheduler delivered **0.0635 seconds late**, using a **0.1-second** test polling interval. Default production polling is **1 second**. This check used a notification callback, not a real speaker.
- Task store/registry initialization: **14.82 ms**. Creation including synchronous audit writes: **1.30 ms median**, **1.75 ms p95**, 100 synthetic requests.
- Voice-session callback and microphone suppression tested with fake TTS/audio. Physical Windows speech start, wake latency and app startup budgets were **not measured** here; no UI window is added in this phase. Run the acceptance procedure on the target laptop.

Stop here for Phase 4 approval; no Phase 5 work is included.

<!-- /coderabbit-ai-generated:v1 -->
