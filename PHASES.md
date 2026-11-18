# TARA: Phases and Acceptance Criteria

> Follow `RULES.md` for every phase. Work on ONE phase at a time, then stop and
> wait for my approval. Each phase ends with exact run instructions, how to test
> it, measured numbers where a budget applies, and what could go wrong. Commit to
> git after each approved phase.

---

## MVP (v1): a working voice assistant with a real interface

Phases 0 to 4, plus UI steps 12a to 12d. When these are done, TARA can talk,
remember, use tools safely, run reminders, and has a themed desktop window with
the animated core, Home dashboard, and Chat.

> The line between MVP and later phases is mine to move. The morning digest
> (Phase 5) is the first item after the MVP.

### Phase 0: Setup
- Install steps for Python, Ollama, and a model (Windows 11).
- Repo layout, `config.yaml`, `.env.example`, pinned `requirements.txt`, git init.
- Hardware detection that prints the recommended model.
- **Done when:** `python main.py --check` prints my hardware and the chosen
  model, and a one-line test prompt to Ollama gets a reply.

### Phase 1: Brain
- Terminal chat with the TARA persona, streaming replies, conversation history,
  SQLite memory, memory export/backup command.
- **Done when:** I can chat, restart, and TARA still remembers my name and a fact
  I told her. First-token latency is measured and reported.

### Phase 2: Tools and permissions
- Tool registry with schemas, function calling, permission layer
  (SAFE/CONFIRM/BLOCKED), audit log.
- Three tools: time/date, system status, open app.
- Tool-calling test set (20+ prompts) with a reported success rate; constrained
  fallback if below 90% (see `RULES.md` section 10).
- Prompt-injection tests (malicious email and web page text).
- **Done when:** "open notepad" asks for confirmation, "how's my battery?" works,
  the injection tests cannot trigger a tool without confirmation, and the audit
  log shows every action.

### Phase 3: Voice
- Speech-to-text, text-to-speech (Kokoro), wake word, interruptible speech.
- **Voice audition:** generate the same short TARA lines (a greeting, a reminder,
  and a warning) in both voice-pack voices, `af_heart` and `bf_emma`, and save
  the audio files for me to compare. I choose one as the default and keep the
  other as the alternate. Both go into `config.yaml`.
- Report the latency of each voice on my hardware. If Kokoro misses the budget,
  test the Piper fallback voices and report those numbers too.
- Check and report the license of each voice model before using it.
- **Done when:** "Hey TARA, what time is it?" gets a spoken answer in my chosen
  voice, I can switch between `af_heart` and `bf_emma` from config, and the
  latency budgets in `RULES.md` section 9 are measured and reported.

### Phase 4: Assistant tasks
- Reminders, timers, alarms, to-do list, notes, scheduler.
- **Done when:** "remind me in 2 minutes to drink water" fires by voice and
  survives a restart.

### UI track for the MVP (read `DESIGN.md`)
May begin in parallel once Phase 3 works. Build each screen only when its backend
exists.

- **12a API and shell:** FastAPI REST + WebSocket on 127.0.0.1 with token auth and
  documented endpoints, theme system with all 6 presets, app shell (sidebar,
  status bar, routing), pywebview launcher.
  **Done when:** the window opens, themes switch live, the status bar shows real
  model and connection status, and a request without a token is rejected.
- **12b TARA Core and voice interface:** animated core driven by backend state
  events, Canvas/CSS renderer, optional WebGL, fallback, Performance mode.
  <!-- coderabbit-ai-generated:v1 -->

  <!-- coderabbit-ai-generated-section:v1:447b195439d4d0975959fbed7afaa75fa3eadd51e7a74badec585b76b73d7a88 -->

  <!-- coderabbit-ai-generated:v1 -->

  <!-- coderabbit-ai-generated-section:v1:c7b446c8a53e90ad5497cc22f581369c5185c5b7682a1ecd36acf60493c0999c -->

  **Done when:** the core visibly switches idle/listening/thinking/speaking/error/
  disconnected from real backend events. Test both the system
  `prefers-reduced-motion` preference and the in-app reduced-motion setting. With
  either enabled, suppress nonessential motion while keeping every backend state
  distinguishable. Close the WebSocket while idle and verify a distinct
  disconnected indicator under each reduced-motion setting, and with both enabled.

  <!-- /coderabbit-ai-generated:v1 -->

  <!-- /coderabbit-ai-generated:v1 -->
- **12c Home dashboard:** greeting panel, quick actions, live system monitor
  widgets, recent activity, daily overview.
  **Done when:** gauges show real psutil/GPU data, and every quick action either
  works through the backend or is visibly disabled with a reason.
- **12d Chat, Settings, and Memory Center:** streaming chat, model selection,
  settings, memory view/edit/delete.
  **Done when:** I can hold a streaming conversation, change a setting that
  persists, and delete a memory that TARA then no longer recalls.

---

## Later (v2 and beyond)

### Phase 5: Morning digest
- Gmail + Calendar + weather + RSS, then a ~2-minute spoken briefing saved as
  audio. On demand and on a schedule. Email content is untrusted data.
- **Done when:** `python main.py --digest` produces and plays a ~2-minute audio
  file.

### Phase 6: Research mode
- Local-document RAG with file and page citations, plus web search.
- **Done when:** she answers a question from my PDFs and names the file and page.

### Phase 7: Coding mode
- Coding model, sandboxed workspace (as defined in `RULES.md` section 8),
  run-and-fix loop.
- **Done when:** she writes a function, runs its tests, and fixes a failing one,
  and code that tries to read outside the workspace is blocked.

### Phase 8: Router and fallback
- Local/online routing and private-data rules.
- **Done when:** a task marked private never leaves the device, verified by a
  test.

### Phase 9: Proactive alerts and security hardening
- Rate-limited alerts (battery, temperature, meetings, disk), encrypted storage
  for tokens and sensitive memory, optional voice or face authentication.

### Phase 10: Vision
- Describe images, OCR, optional on-request face recognition. The camera never
  runs continuously.

### Phase 11: Skills system
- Local `skills/` folder, manifests with permissions, install-time approval,
  enable/disable. Design the public library only after the permission and
  sandbox model is proven.

### UI track for v2
- **12e Tasks, Research, and Coding Studio.**
<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:0143129083080dd4678c662eb1315810cf399cb210d57856ed3b135fe25aac75 -->

- **12f Skills Center, Permissions UI, audit log viewer, and additional
  accessibility, reduced-motion, and performance polish.** Baseline reduced-motion
  support and its acceptance tests are required in 12b.

<!-- /coderabbit-ai-generated:v1 -->
