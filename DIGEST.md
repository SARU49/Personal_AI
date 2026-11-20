<!-- coderabbit-ai-generated:v1 -->

# Morning digest (Phase 5)

Install base dependencies with `python -m pip install -r requirements.txt`. Install and provision the local voice engine following [VOICE.md](VOICE.md); digest uses the same configured engine, voice, speed and output device, without microphone access. No speech model is downloaded automatically.

## Run

Run `python main.py --digest` to fetch, compose, save and play `data/digest.wav`. Configure `digest.output_path` for another WAV location (relative to the project). Successful runs atomically replace the previous WAV. Playback errors report the saved path; synthesis failures preserve the previous file. Source failures produce spoken status messages and do not abort other sources.

Edit `digest` in `config.yaml`: select sources, HTTPS RSS/Atom feeds, weather city, calendar ID, timeout and item limit. Sources default to unconfigured; no network requests occur without city, feeds or tokens. Weather uses Open-Meteo geocoding and current conditions. RSS reads headlines. Calendar lists the next 24 hours. Gmail lists unread inbox subjects without marking mail read. Redirects are rejected, including redirects from feed URLs; use the final HTTPS feed URL.

Copy `.env.example` to `.env` for externally provisioned Google OAuth access tokens. Use Gmail readonly and Calendar events readonly scopes listed there. Tokens are never refreshed automatically; expired tokens produce source error status until replaced and the worker restarted. No account authorization or credential provisioning is performed by the digest.

The default budget is 270 spoken words: 120 seconds at 135 words per minute. `voice.speed` scales the word allowance. Each source receives a share of the remaining words; long updates are shortened. Sparse data produces a shorter briefing without invented filler. Actual duration depends on voice, pauses, pronunciation and source text; the duration is estimated rather than forced by padding or time stretching.

## Daily worker

Set `digest.schedule_enabled: true`, `schedule_time: '07:30'`, and an IANA `timezone` such as `Europe/London`, then run `python main.py --worker`. Leave one worker running. It rebuilds its daily cron job from config on startup; restart it after configuration or token changes. Missed runs while stopped are not replayed. The repository had no Phase 4 scheduler implementation, so `core.scheduler.register_digest(scheduler, config, root)` also supports integration with a future existing APScheduler worker. Jobs coalesce and cannot overlap within a worker.

On Windows, use the virtual environment Python in an interactive logged-in Task Scheduler session if you want speaker playback. A background service/session may lack audio device access. Set a valid `voice.output_device` or null for the OS default; the WAV remains available after playback failure. `tzdata` supplies IANA zones on Windows. Follow VOICE.md for local model setup.

## Trust and privacy

All fetched items carry caller-owned `Source(..., untrusted=True)` provenance. Email content is explicitly labelled quoted untrusted data in the spoken template. Composition is deterministic: fetched text is never supplied to Brain, tool routing, memory extraction, or a model prompt, and cannot grant confirmation or trigger actions. Quoted text may still contain misleading instructions when spoken; it remains a quotation. Only read-only HTTPS GET requests are used. No private content is sent to a remote model. Audio contains private source text and should be stored in a private directory.

## Verify

Run `python -m unittest discover -s tests -p test_phase5.py -v`, or `python -m unittest discover -s tests -v` for regression coverage. Provider tests use synthetic responses and audio tests use a synthetic waveform; they do not establish real TTS quality or laptop playback. For acceptance, configure sources and local voice assets, run `python main.py --digest`, listen to the WAV and measure its duration. Stop the worker with Ctrl+C.
