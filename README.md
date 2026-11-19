<!-- coderabbit-ai-generated:v1 -->

# TARA

Personal AI Intelligence System · Beyond Intelligence. Beyond Limits.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:6af6364e43f4441d393b65e23ab0e5d89d974fe7427a09c9bdb088414da37251 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:1d4918b8e4cef31d77a8c6dcdf58458bff30a7f9dba8fc3483e674d8945ec382 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:fb6fb6d840d9904d7b781fedc99a3c8a98a5bf00707130a0f9ee04d322fa142a -->

Phase 3 adds optional local voice, audition WAV generation, wake gating and interruptible speech. See [VOICE.md](VOICE.md) for installation, licenses, measurements and Windows acceptance. Phase 0–2 commands remain available without voice dependencies. The desktop interface comes in the UI track.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

## Windows 11 setup

1. Install [Python 3.12](https://www.python.org/downloads/windows/) (Python 3.11 or newer is required). Enable the Python launcher when installing, and open a new PowerShell window. Check with `py -3.12 --version`; replace `3.12` below with your installed version if needed.
2. In PowerShell, open the TARA project folder and run:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe main.py --check
   ```

   Calling the virtual environment's Python directly avoids changing PowerShell's execution policy. The check prints the CPU, total RAM, any detected NVIDIA GPU and VRAM, the recommended starting model, and the model selected in `config.yaml`.
<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:272ddaf8dd54c9f59da39951a8552807692b63b7c4b521c8507d9a9cd68394cf -->

3. Choose a model: keep the configured `qwen2.5:3b`, or adopt the hardware check's recommendation. For example, 16 GiB RAM without a detected NVIDIA GPU recommends `qwen2.5:1.5b`. To adopt it, set `model.name` in `config.yaml` to that tag and use the same tag in **both** Ollama commands below. The checker does not change your configuration.
4. Install [Ollama for Windows](https://docs.ollama.com/windows) and start it. The following commands use the default model; substitute your chosen tag if different:

<!-- /coderabbit-ai-generated:v1 -->

   ```powershell
   ollama pull qwen2.5:3b
   ollama run qwen2.5:3b "Reply with one short greeting."
   ```

   The first command downloads the model from the internet. The second prompt is processed locally by Ollama. If you change `model.name` in `config.yaml`, substitute that same model name in both commands. Nothing in the Phase 0 checker downloads, starts, or verifies Ollama.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:00338607f2b444a46278f3859311f562857fbfbea2c0f3ded11b96b9a20ad5ab -->

## Phase 1: terminal chat and memory

Start Ollama and ensure the model in `config.yaml` is installed. From the project folder in PowerShell:

```powershell
.\.venv\Scripts\python.exe main.py
```

Type messages and press Enter. Replies stream as they arrive. Type `/quit` or press Ctrl+D (on Windows, Ctrl+Z then Enter) to exit. `chat.user_title` defaults to `Boss`; the title, memory path, history size, fact limit and request timeout are configurable in `config.yaml`. Relative memory paths are resolved from the project folder. The default is `data/memory.db`.

After each completed reply, TARA prints the time from sending the chat request to receiving the first nonempty token. This includes local Ollama startup/model loading for that request and excludes subsequent fact extraction. Compare the number with the under 2 second target, using both a cold start and several warm requests. The first request may be slower. If it misses, try a smaller model or a shorter history/fact limit and measure again. Model-generated fact extraction runs after each reply and can delay the next prompt; extraction may miss or misinterpret details. Conversation history is also saved. Only the configured number of recent messages and facts are included in each request, so recall is not guaranteed indefinitely.

**Acceptance:** tell TARA `My name is Sam and I like tea` (use your own details), exit, restart, and ask `What is my name and what do I like?` Check the response against what you said and record the displayed first-token time. Test after enough additional turns to exceed `history_messages` to exercise extracted facts. Results depend on the installed model.

### Export, backup, and restore

Exit chat before restoring a database. Export and backup require a pre-existing database and refuse to overwrite a file. Use paths in a private, writable folder:

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:d0a0ab2a0125950ccf625c5a224499cf01122333664cd532d24f01d0f2b1ef30 -->

```powershell
.\.venv\Scripts\python.exe main.py --export-memory .\data\memory-export.json
.\.venv\Scripts\python.exe main.py --backup-memory .\data\memory-backup.db
```

<!-- /coderabbit-ai-generated:v1 -->

The JSON export is for inspection; the SQLite backup is the restore/rollback copy. Both contain personal information in plaintext, as does the database. Secure them using Windows file permissions and remove unwanted copies. To restore, stop TARA, preserve the current database under another name, then copy `memory-backup.db` to `data\memory.db` (or the configured memory path). Do not replace an open database. Before any future schema change, make a fresh backup; to roll back, restore that backup along with the matching version of TARA. This release refuses unknown schema versions rather than migrating them.

If Ollama is stopped, the model is missing, a stream is interrupted, or the disk is full, TARA reports the error. An incomplete reply is not saved. If fact extraction fails, the completed conversation remains saved and a warning is shown; retry the fact in a later message. Terminal input is sent only to Ollama on `127.0.0.1:11434` and stored locally. There is no online fallback in this phase.

## Acceptance test

<!-- /coderabbit-ai-generated:v1 -->

`main.py --check` should print your actual hardware, a recommendation, and the configured model. On the intended Ryzen 7 / RTX 3050 6 GB laptop with 16 GB RAM, the expected recommendation is `qwen2.5:3b`. The Ollama command should print a model-generated greeting. A successful hardware check alone does not establish that the model is installed or can respond. Recommendations use total memory, not current free memory; context size, driver overhead, and other applications affect fit and speed.

Run the local checks with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Troubleshooting

- **`py` or Python is not found:** reinstall Python with the launcher enabled, then restart PowerShell. If you installed a different Python version, use its version in the `py` command.
- **PowerShell blocks activation:** the commands above use the environment's Python directly; activation and execution-policy changes are unnecessary.
- **GPU information is unavailable:** install or update the NVIDIA driver and check `nvidia-smi` in PowerShell. If the command is missing from `PATH`, add its installed directory or consult NVIDIA's driver documentation. Detection falling back to CPU is not proof that no GPU exists; non-NVIDIA GPUs are not detected by this checker. Ollama may run on CPU, more slowly.
- **Model does not fit or runs slowly:** close GPU-heavy applications, reduce the model context in Ollama, or try `qwen2.5:1.5b` and update `config.yaml`. The check is an estimate, not a VRAM fit test.
- **Ollama is not found or cannot connect:** restart PowerShell after installation, confirm Ollama is running, and follow its [Windows guide](https://docs.ollama.com/windows). Model pulls require network access and enough disk space; the default 3B model is listed at about 1.9 GB on the [Ollama model page](https://ollama.com/library/qwen2.5:3b).
- **Long paths or access errors:** use a short writable folder such as `C:\TARA`, rather than a protected system directory. VS Code can open that folder without administrator privileges.
- **WebView2 and audio:** these are not needed in Phase 0. Later UI and voice phases will check WebView2, audio devices and drivers when those features are implemented.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:92d73cd7dd62f48887b0dbbb7e96baaa1be31cabeb3eccf8f5f21aa4ce343b3b -->

Configuration lives in `config.yaml`; future secrets belong in a local `.env`, which is ignored by Git. The included `.env.example` contains no credentials. Data stored under `data/` is also ignored.

## Phase 2: tools and permissions

Start with `.\.venv\Scripts\python.exe main.py` in PowerShell. Try `what time is it?`, `how's my battery?`, `system status`, `open notepad`, and `open calculator`. Optional `please` and launch/start are supported. Tool replies are JSON with real readings; battery `null` means no sensor. CPU percent is a nonblocking sample and can initially be zero.

Opening an app asks for the exact action and source. Enter `y` or `yes` to approve that one call; Enter or anything else denies it. Test denial first, then approve Notepad and check it opens. Fixed System32 executables run without a shell. Arbitrary programs, command lines, paths, and extra arguments are rejected. Process creation does not prove a window appeared. Windows application policies or missing executables can cause an audited error. No administrator rights are needed.

SAFE queries run immediately. CONFIRM always asks. BLOCKED remains terminal even with approval. `ToolService` validates arguments before authorization. The decorator registry publishes JSON function schemas; its validator supports object schemas with string/enum properties and rejects extra arguments. Extend validation before introducing new schema types.

Audit requests and outcomes are JSON lines at `tools.audit_path` (default `data/audit.jsonl`, relative to the project). Inspect with `Get-Content .\data\audit.jsonl`. Entries share an ID and include UTC time, arguments, source, status, and results/errors. The request must be durably written before execution. A crash or failed final write can leave an unknown outcome: check the app before retrying. Audit/history data is plaintext, locally readable, and not tamper-proof. Archive the log manually with TARA stopped. No memory schema migration is needed.

### Reliability and injection checks

Terminal chat uses a conservative full-message intent router. Unsupported phrasing becomes ordinary model chat and cannot execute actions. The constrained fallback is enabled from the start because native reliability has not been measured on the laptop. Model replies, saved history, and memories cannot dispatch tools. Tool replies bypass the model; their displayed first-token number measures response readiness (including approval), not LLM latency. Fact extraction is skipped for tool requests. Ordinary chat keeps streaming and extraction.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m core.tool_benchmark
```

The benchmark evaluates 30 prompts in `tests/tool_prompts.json`, including negative requests and malicious email/web content. It separately reports exact tool/argument selection for the constrained router and native function calling by the configured Ollama model. It never executes proposals. Invalid proposals count as misses; connection failures produce an incomplete benchmark. Below 90% native accuracy, retain the constrained fallback.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:f31cf7f70e74057452d7a5cf646f8336dbf5d8b3475eed58312658b7b29c4b6e -->

Cloud results: **33 tests passed; constrained router 30/30 (100%)**.

<!-- /coderabbit-ai-generated:v1 --> Native qwen2.5:3b accuracy and laptop latency are **unmeasured** because no Ollama is listening in the cloud sandbox. The corpus score does not establish accuracy for arbitrary wording. Start Ollama on the laptop and run the benchmark above.

Injection tests cover malicious email/web text, escaped data delimiters, SAFE escalation to CONFIRM, and BLOCKED precedence. `Brain.respond(..., source=Source(name, untrusted=True))` wraps documents as untrusted data. `ToolService.execute` enforces the caller-owned source. Future ingestion integrations must propagate provenance instead of accepting model-supplied source labels. Email/web ingestion is a later phase.

Before approving Phase 2, run the suite and benchmark on Windows, verify Notepad denial/approval, inspect audit entries, check battery/time readings, and repeat Phase 1 restart/recall. Voice and UI remain later phases.


<!-- /coderabbit-ai-generated:v1 -->
