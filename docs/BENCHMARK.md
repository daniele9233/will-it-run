# Benchmark suite

The **Benchmark** page is a professional capability suite. It puts models, one at a time,
through real work: building a scene in Blender 5.3, driving a browser and editing files with
tools, reading pictures and frame sequences, and producing design or code whose result is
opened in a browser or run against hidden tests. The result is meant to be **looked at**, not
only scored: every render, screenshot and agent step is kept for a side-by-side comparison.

It is separate from the **[Arena](ARENA.md)**. The Arena asks short questions whose answers
code can check and never changes; the Benchmark suite runs longer, multimodal tasks and adds
the person's own visual vote. The older **Model speed** page (the former Benchmarks page:
speed of a model on this PC) also stays as it was.

## The four areas

| Area | What the model has to do | How it is checked | What you see |
|---|---|---|---|
| **Blender 3D** | Write one self-contained `bpy` script for Blender 5.3: meshed gears, procedural rust metal, a product still-life, or a surgical edit of an existing script | The script runs in background Blender; the scene must not be empty, keep its camera and lights, and meet the task's object/vertex/material/node/bevel/smooth checks. The `.blend` is saved. | Three PNG renders (perspective, wireframe, top), the script, the scene statistics and the `.blend` download, one column per model |
| **Agents & tools** | Drive a real browser through the local shop and fill a support form, or open YouTube when internet is allowed; edit a sandboxed DNS configuration; combine SQLite and a local HTTP API | The file system, the database and the API are fixtures; the checks read the changed files, the filled fields and the final answer. YouTube is judged by you. | The full step timeline with tool name, arguments, result/error and a screenshot after every browser call; the final answer and the JSON log |
| **Vision** | Find a button and its coordinates in a screenshot, read a dense invoice, read a bar chart, count hidden shapes, tell at which second an animated crate reaches a door, find visual defects in a product page; or bring your own photos and videos | The fixtures know their exact truth. The box is compared by IoU; text and numbers are compared with the expected values; a model without vision is skipped. The visual-defects review is judged by you. | The input image or sampled frames beside the answer, with the expected and model boxes drawn over the picture |
| **Design & code** | Build a landing page, recreate a dashboard screenshot, build an interactive pricing widget, or implement a Python/JavaScript function | Generated HTML is opened in the browser used by the clone feature at 1440 px and 390 px: DOM text, headings/buttons, responsive overflow, console errors and external requests are checked on both viewports; the widget is exercised. The model's Python/JavaScript runs in a child process and the values it returns are compared with hidden checks kept in the app. | Desktop and mobile screenshots, console errors, the HTML with a live interactive preview, the code and the test output |

The suite has **20 built-in tasks**: 4 Blender, 5 agent, 6 vision and 5 design/code. The
YouTube task is off by default because it needs internet and is scored by a person; the other
19 are selected by default. A session can also include up to **5 custom images or videos**
(40 MB each) with your own question and, optionally, an expected answer. Uploaded videos are
sampled at six timestamps with FFmpeg.

## Setting it up

Open **Benchmark › Settings**:

- **Blender 5.3 executable.** Type the path to `blender.exe` (for example
  `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`). The path is validated when
  saved: it must be a file whose reported version is `5.3.x`. When the field is empty the app
  looks for Blender in the usual places and through `WILLITRUN_BLENDER`. A missing or wrong
  Blender skips the Blender tasks; it never counts as a model failure.
- **Browser engine.** The benchmark drives the same engine the site cloner uses: Playwright
  core kept in the app's folder, running the Chrome or Edge already on the PC. Press
  **Prepare browser** if the engine is not installed yet; no browser is downloaded.
- **Other tools.** FFmpeg samples uploaded videos; Node runs the JavaScript task; Python
  runs the Python task. Missing tools skip only the tasks that need them.

## Running a session

1. **New session.** Choose the models (local models installed in LM Studio, and cloud models
   when a key is configured), the tasks (per area or one by one), and optionally your own
   images/videos. Set seed, temperature, max tokens, context, a time multiplier for all task
   budgets and **Live watch**. A full default run is about an hour per model before model
   generation and loading overhead, so two to four models can make a three- to four-hour
   session.
2. **Consents.** The suite tests one model at a time. If LM Studio already holds models, or a
   local model is loaded, confirm that they may be unloaded. Cloud models require a separate
   confirmation because the task content is sent to the provider and paid by the answer.
   **Stop** any other Arena or workflow run first; only one heavy run works at a time.
3. **Live.** The page shows each model's state, its current task, streamed answer text and
   the tool steps as they happen. With **Live watch** on, agent browser tests open a visible
   Chrome/Edge window on this PC (brought to the foreground) and Blender tasks run in a visible
   Blender window that closes itself when the script and renders are done, so you can watch the
   work; the same run also captures a screenshot after every browser call. **Pause** stops the
   current test (and kills its Blender/browser/code process) so it is rerun on resume, **Stop
   now** kills the running model/tool/process work at once, and **Reload** refreshes the report.
4. **Gallery.** Pick any test and see every model's result in a side-by-side grid: the
   Blender renders, the agent replay player with its step timeline (screenshots and tool log),
   the vision input with boxes and the answer, the design screenshots and the interactive HTML
   preview, or the code and test output. Images enlarge in a lightbox; `.blend`, step logs and
   HTML can be saved.
5. **Ranking.** A radar over the four areas, the table with each area's score, automatic
   score, your vote, time and tokens per second, and the per-area bars. A failed model load is
   shown with its error.
6. **Vote.** Give a result 1–5 stars in the Gallery. Click the same star again (or **Clear**)
   to remove the vote. The report, ranking and radar update immediately.

## What a score means

The code's checks give the **automatic score**: the share of checks that passed (`0`–`1`).
A task that cannot run for a missing model capability or a missing tool is **skipped**, not
failed, and does not count in any average.

A person's 1–5 stars become `0`–`1`. When both exist, a result's **effective score** is their
mean; when only one exists, that one is used; with neither, the result has no score (a manual
task waiting for your vote). A model's **area score** is the mean of its scored results in
that area, and its **overall score** is the mean of the area scores that exist, so every area
weighs the same. The ranking sorts by overall score, then automatic score. Tokens per second
and duration are reported beside the score, not folded into it.

The code never judges beauty or whether a gear mesh *looks* right; those questions belong to
the person's stars. The Blender checks only prove what scene statistics can prove, and the
Gallery shows the renders so the person can judge the rest.

## Long sessions and recovery

- Each finished test is written immediately to SQLite (`bench_result`) and its files are
  written under the session folder, so a pause, stop or crash keeps everything already done.
  A session's folder is `<app data>/benchmark/<session id>/`; the `application` data root is
  `%LOCALAPPDATA%\Will It Run\Data` unless `AGENTFIT_HOME` redirects it.
- **Pause** asks the runner to stop at the next test or agent step; **Resume** continues only
  the tests that have no result. A session that was running when the app closed is marked
  **paused** with a note and can be resumed.
- A technical error (`error`) and a failed test (`failed`/timeout) are kept on their task and
  the runner moves to the next test. On resume, technical errors are cleared and retried;
  tests that already have a result are not repeated.
- Every task has a deadline: the model call checks it while streaming, agent steps check it
  before each call, Blender is killed after it, and browser/code calls have per-call limits.
  Agent loops that repeat the same tool call are warned after three repeats and stopped after
  five. The runner kills a process tree on timeout or **Stop now**, then records the failure;
  for a browser agent it first saves a best-effort screenshot of the page at the time limit.
  An uploaded video's FFmpeg sampling is stopped the same way. A model load or a local model
  that is slow to produce its first token is bounded by the runtime's own request timeout,
  so **Stop now** takes effect at the next streamed token or when the load returns.
- **Delete** removes the session rows and its entire folder (renders, screenshots, `.blend`,
  uploads); it is unavailable while the session is working.

## Safety

- Agent file tools can only touch the attempt's workspace; paths escaping it are refused.
  The DNS task edits a fixture file, never the real Windows network configuration. The API
  and SQLite tasks run against a local fixture server and a read-only copy of a small
  database. No test changes the owner's real files or network.
- Blender model scripts run from an empty factory scene with an audit hook that refuses
  subprocesses, sockets and writes outside the attempt folder. This is a guard against
  mistakes, not a security sandbox: model-written Python runs with the user's rights.
- The external YouTube task opens the real site in the browser; it is off by default and
  clearly marked as external. Use **Live watch** to see what it does.
- Model-written HTML runs in the browser at desktop and mobile sizes, and in the Gallery's
  sandboxed iframe (`allow-scripts`, without same-origin access). It is checked for console
  errors and external requests on both sizes; the HTML is shown so you can inspect or save it.
- Model-written code is not trusted with the verdict: it runs in a child process with only
  the inputs, while the expected answers stay in the parent. A reply that prints a fake
  result marker or exits early fails the tests.

## Where the code lives

Backend: `backend/src/agentfit/benchmark/` (tasks, runner, store, Blender, agents, design,
vision, fixtures, processes), `api/benchmark_routes.py`, migration
`0007_benchmark_suite.sql`; the browser environment is injected by `app.py` from the clone
engine. UI: `desktop/src/pages/BenchmarkSuite.tsx` and `desktop/src/pages/benchmark/`;
arithmetic in `desktop/src/lib/benchmark.ts`. The generated map is in
[map/benchmark.md](map/benchmark.md) and [map/api-benchmark.md](map/api-benchmark.md).
