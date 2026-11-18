# TARA: UI/UX Design Specification

> Read this file only when working on the UI track (Phase 12 in `PHASES.md`).
> All rules in `RULES.md` still apply, especially security (the UI is never the
> security boundary) and performance (the UI must never starve the local model).

Build a cinematic, immersive AI command center, not a chatbot window. It must be
visually striking AND usable, fast, and private.

---

## 1. Visual direction

A **hybrid futuristic** design combining:
1. Iron Man-style holographic command interfaces
2. Cyberpunk 2077-style futuristic lighting
3. Apple Vision Pro-style glassmorphism
4. Premium sci-fi operating-system aesthetics

**Avoid:** ordinary Bootstrap dashboards, generic admin templates, ChatGPT
clones, cartoonish rounded UI, flat lifeless backgrounds, decorative clutter,
poor contrast, unreadable text.

**Brand identity:** product name TARA, "Personal AI Intelligence System",
tagline "Beyond Intelligence. Beyond Limits." Create a unique logo and emblem,
futuristic typography (free fonts only), a signature animated AI core, custom
icons, and consistent branding on every screen. Never use "JARVIS" as branding.

## 2. Color system

All design tokens are CSS variables defined in ONE central theme file.

| Token | Value | Name |
|---|---|---|
| Primary background | `#050711` | Obsidian Black |
| Secondary background | `#0B1020` | Deep Space Navy |
| Panel background | `#101A30` | Dark Glass |
| Primary accent | `#00D9FF` | Electric Cyan |
| Secondary accent | `#713BFF` | Holographic Violet |
| Additional accent | `#00F5B0` | Neon Energy Green |
| Warning | `#FFB547` | Amber |
| Danger | `#FF416C` | Neon Red |
| Text | `#EAF2FF` | Ice White |

Use glowing borders, ambient lighting, subtle gradients, transparent glass
panels with background blur, neon highlights, and soft shadows. Keep text
contrast at WCAG AA or better.

## 3. Application shell

**Left sidebar**
- TARA logo and name; Home, Chat, Research, Coding, Memory, Tasks, System
  Monitor, Skills, Settings.
- Animated neon highlight on the active item.
- Expanded and collapsed (icon-only) modes with smooth transitions; customizable
  navigation.

**Top status bar**
- TARA system status, local AI model status, date and time, local/online mode,
  privacy indicator, notifications, window controls.
- Use live data. NEVER invent hardware readings or claim a model is loaded when
  it is not.

## 4. TARA Core (the signature feature)

A holographic AI visualization: a large central energy orb, rotating holographic
rings, cyan and violet lighting, particles, sound-wave visualization, pulsing
energy, a subtle atmosphere, and a smooth idle animation.

It reflects the backend state:

| State | Visual |
|---|---|
| `idle` | Slowly rotating rings, gentle ambient glow |
| `listening` | Cyan pulses, animated audio waveform |
| `thinking` | Faster rotating rings, processing particles |
| `speaking` | Reactive sound-wave animation |
| `error` | Subtle red warning illumination |
| `disconnected` | Dimmed visualization with a connection indicator |

**Rendering:** the default renderer uses Canvas 2D / CSS / SVG (cheap on the
GPU). WebGL is an OPTIONAL "high quality" setting. Always provide a clean
fallback if WebGL or advanced animation is unavailable.

## 5. Home screen (the most important screen)

- **A. Shell:** sidebar and status bar as above.
- **B. Central TARA Core.**
- **C. Greeting panel:** a configurable greeting (default "Hey Boss! How can I
  assist you today?", never forced on every interaction), voice activation
  button, text input, quick command suggestions, conversation shortcut.
- **D. System monitor widgets:** CPU, RAM, GPU, VRAM, CPU and GPU temperature,
  battery, storage, network. Animated circular gauges, live graphs, temperature
  warnings. Use real data from the Python backend; until connected, show clearly
  labelled sample data.
- **E. Quick action cards:** Open Application, Search Web, Take Screenshot, Set
  Reminder, Control PC, Write Note, Research, Coding Mode. Each has a unique
  icon, hover animation, and clear feedback. No button may look functional while
  doing nothing: unavailable actions are visibly disabled with a reason.
- **F. Recent activity:** conversations, completed tasks, system actions,
  research history, reminders, notifications, with timestamps and icons.
- **G. Daily overview:** today's tasks, meetings, unread email count, headlines,
  weather. Show each only when its integration is connected.

## 6. Other screens (one consistent design language)

- **Chat:** streaming responses, user and TARA message bubbles, Markdown
  rendering, code highlighting, copy, regenerate, stop generation, conversation
  history and search, voice input, model selection, a subtle TARA core as a
  visual element.
- **Research:** split panel (left: search and sources; center: answer; right:
  source details and citations). Local document search, web search, PDF support,
  file and page references, research history, summarized findings.
- **Coding Studio:** file explorer, editor with syntax highlighting, terminal,
  test results, error diagnostics, coding model selector, run and stop controls.
  Clearly distinguish VIEWING, EDITING, and EXECUTING code. Execution only
  through the sandboxed, permission-checked backend.
- **Memory Center:** personal facts, preferences, projects, conversation
  history, semantic memories, search, edit, delete, privacy controls. I must be
  able to inspect and manage everything TARA remembers.
- **Task Center:** reminders, timers, alarms, to-dos, notes, calendar, scheduled
  and completed tasks, with calendar and list views.
- **System Monitor:** CPU, RAM, GPU, VRAM, temperature, battery, disk, network
  activity, running applications, real-time charts and gauges.
- **Skills Center:** installed and available local skills, descriptions,
  required permissions, enable/disable, installation approval, skill activity.
  Clearly distinguish installed, trusted, and unapproved skills.
- **Settings:**
  - General: appearance, theme, startup behavior, language, personalization
  - AI Models: general and coding Ollama models, temperature, context length,
    online fallback
  - Voice: speech-to-text, text-to-speech, wake word, voice, microphone,
    speaker, speech speed
  - Privacy: local-only mode, private conversations, memory controls, audit
    logs, online model permissions
  - Permissions: SAFE / CONFIRM / BLOCKED actions, approved skills

## 7. Voice interface

A dedicated immersive voice experience: large microphone button, animated
waveform, listening indicator, live recognized text, response visualization,
speaking indicator, stop-speaking button, voice-activity status. Distinct
animations for listening, thinking, and speaking. Support interruption and
cancellation.

## 8. Motion

Smooth screen transitions, animated core, rotating rings, subtle particles, neon
hover effects, loading indicators, waveforms, animated charts, glowing active
navigation. Keep it GPU-friendly and not excessive. Respect
`prefers-reduced-motion` and provide an in-app reduced-motion setting.

## 9. Customization system (extremely important)

A centralized theme architecture. Without editing source code I can change:
backgrounds, accent colors, glow intensity, panel transparency, border radius,
typography, font size, sidebar width, dashboard layout, widget positions and
visibility, AI core size and animation speed, background effects, interface
density, light/dark appearance.

**Preset themes**
1. TARA Original: cyan and violet
2. Cyberpunk: purple and magenta
3. Plasma: electric blue
4. Emerald Intelligence: neon green
5. Stealth: minimal dark
6. Custom: user-defined colors

Users can save custom themes. Store preferences locally.

## 10. Performance and responsiveness

- Support 1920x1080, 1600x900, 1366x768, and resizable windows. Desktop first,
  reasonable at smaller sizes.
- Fast startup, lazy-load secondary screens, optimize assets, no unnecessary
  background work, handle missing hardware gracefully.
- Pause or throttle heavy animation when the window is hidden or minimized.
- Provide a **Performance mode** that switches the core to its cheapest renderer
  and turns off particles and blur. Offer an automatic option that enables it
  when GPU or VRAM pressure is high, so the UI never slows the local model.

## 11. Frontend code quality

```
frontend/src/
├── theme/        tokens.css  presets.ts  ThemeProvider.tsx
├── components/   core/  layout/  widgets/  common/
├── screens/      Home  Chat  Research  Coding  Memory
│                 Tasks  SystemMonitor  Skills  Settings
├── hooks/  services/  types/  assets/
```

- TypeScript types, reusable components, small focused files (no giant
  components), CSS / components / services / hooks / assets / config kept
  separate.
- Loading states, empty states, error handling, responsive layouts.
- Accessible controls: keyboard navigation, visible focus rings, ARIA labels.
- Never put secrets in frontend code. Talk to the backend only through the
  documented REST and WebSocket endpoints.
