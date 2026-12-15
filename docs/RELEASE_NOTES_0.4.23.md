# Will It Run 0.4.23

This release adds the **Benchmark** suite: a professional, multimodal and agentic
capability test section in the desktop sidebar, separate from the Arena. It keeps
everything from 0.4.22, including the native Qwen4 Fast, Strata and Inkling chat
models and the Bionic/LM Studio model integration.

## Changes

- **New Benchmark section** beside Arena, with a **Model speed** label for the
  older speed benchmark page. The Benchmark suite has four areas and 20 built-in
  tasks: 4 Blender 5.3 modelling tasks, 5 real tool-agent tasks (browser, sandboxed
  DNS files, SQLite + local API, optional external YouTube), 6 vision tasks
  (UI grounding, invoice OCR, charts, counting, video frames and a human-judged
  visual-defects review) and 5 design/code tasks (landing page, dashboard from
  screenshot, interactive pricing widget, Python and JavaScript tests).
- **Visual results and hybrid scoring**: side-by-side Gallery per task with
  renders, screenshots, tool timelines, agent replay player, images with expected
  and model boxes superimposed, interactive HTML preview, 1–5 star human votes
  that update ranking and radar immediately, plus automatic checks and per-area
  scores.
- **Long-session resilience**: each result is saved immediately in SQLite and on
  disk; Pause, Resume and Stop now kill running processes safely; technical
  errors are recorded per task and retried on resume; hard timeouts bound model,
  tool and process work. Live watch opens visible browser and Blender windows.
- **Blender 5.3** executable path setting with version validation, background
  execution, saved `.blend`, and perspective, wireframe and top renders. Missing
  Blender or tools skip only the tasks that need them.
- **Custom inputs**: up to five images or videos (40 MB each) with your own
  question and optional expected answer; videos are sampled at six timestamps
  with FFmpeg.
- **Docs and tests**: added `docs/BENCHMARK.md`, updated architecture, design,
  decisions, lessons, Italian translations and the generated map; fixed the
  missing `design.html_from_reply` helper in the HTML design tasks.
- Arena is untouched: its questions, verifiers, runs and leaderboard remain as
  they were.

## Verification

The full project checks (Python lint, import contracts, pytest, TypeScript,
ESLint, Vitest and translation catalog) pass on the release source. On the
owner's RTX 4080 SUPER the Benchmark suite was exercised with Blender 5.3,
Playwright/Chrome and local models, and the processed tasks produced renders,
screenshots, scores and reports in the session Gallery.

## Installation

Download `WillItRun-0.4.23-Setup-x64.exe` and its `.sha256` file from this
release. Run the installer to update the existing current-user installation.
Settings, chat history, project memory and separately downloaded models stay in
their existing locations.

The installer contains the desktop app and Python core. LM Studio/Bionic,
ComfyUI, Blender and the native inference engines with their model weights
remain separate local dependencies. The installer is unsigned and Windows may
show SmartScreen.
