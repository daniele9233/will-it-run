# Decisions

## 2026-12-15 — A Benchmark suite beside the Arena, scored by checks and by the person

The **Benchmark** page is a new capability suite, separate from the **Arena**, whose questions,
verifiers, runs and leaderboard are untouched. The older **Benchmarks** page (measured speed,
load time and VRAM on this PC; its sidebar entry now reads **Model speed**) also stays. The new
section reuses the Arena's model gateway
(one model at a time, confirmed unload, confirmed cloud spend) but refuses to start while an
Arena or workflow run is working. It has four areas and 20 tasks: four Blender 5.3 scripts,
five tool-agent tasks (local shop browser, support form fill, sandboxed DNS files, SQLite +
local HTTP API, and an opt-in YouTube task), six vision tasks (five with known fixture truth
and a human-judged visual-defects review), and five design/code tasks
(three HTML pages rendered in a real browser, and Python/JavaScript whose code runs in a
child process while the checks and expected values stay in the parent).

No model judges anything. Code checks only what it can prove (scene statistics, renders, file
fixtures, DOM and console, hidden tests, IoU of a box, exact expected text); the person gives
1–5 stars for what should be looked at. When both exist the effective score is their mean;
skipped tasks (model cannot see, tool missing) are left out, never failed. The Gallery is the
primary result: renders, screenshots, agent steps and images with boxes are shown side by side,
and a vote updates the report, ranking and radar immediately. Each result is committed to
`bench_result` when it ends, so a paused, stopped or crashed session keeps its work; resume
re-runs only missing tests (and technical errors). The Blender driver starts from an empty
factory scene, saves the `.blend` before adding helper cameras/lights, renders perspective,
wireframe and top views, and refuses subprocesses, sockets and writes outside the attempt
folder; that guard is not a security sandbox and the code says so. The browser is the clone
engine's Playwright host, injected through `BrowserEnv` so `benchmark` does not import `clone`;
the helper gained a `fill` command for the agent. Agent DNS/API/SQL tasks use fixtures only and
never touch the real PC network or data. With **Live watch** on, Blender runs without
`--background` (a visible window the driver closes after writing the result) and the visible
browser page is brought to the foreground, so the person can watch the work on this PC. The
Gallery's agent replay is an in-app player over the recorded step screenshots (play, pause,
prev/next, scrub) rather than an encoded video, so it works with no FFmpeg. A browser agent
that reaches its time limit saves a best-effort screenshot of the page before the browser is
closed.

## 2026-12-14 — Active models in the desktop studios

The Images studio offers KreaNoct V4 INT8. The desktop video API offers MiniMax H3
FL2VA. The active lists also govern setup,
generation and image catalog imports, so removing weights cannot leave a model
available for download in the studio. Layout to Render is no longer a desktop
route or control. Gallery entries and prompt collections keep their original
model names and media so the user can still view or export old work.

## 2026-12-14 — Optional LiteCa on native MiniMax H3

The upstream ComfyUI integration targets FLUX.1. Will It Run's MiniMax H3 node
binds the pinned LiteCa feature cache to the packed native H3 video, audio and
text streams. Its first scope is the ordinary Text-to-Video recipe at 20 steps
with the existing FL2VA INT8 weights. The model setup and default output stay
independent of this optional runtime. The app persists the selected LiteCa mode
in video recipes.

## 2026-12-14 — Native engines in D:\Models, DFlash2 for Strata and Inkling

The native chat engines are detected primarily from `D:\Models`: Strata under
`D:\Models\Qwen4-Strata-512K` with its PLE table under
`D:\Models\strata-engine\Qwen4-35B-A3B-Strata`; Inkling IQ3_S with its BF16
projector and DFlash2 Q8_0 draft under
`D:\Models\ISTA-DASLab\Inkling-2-Mini-GSQ-RCO-GGUF`; and Qwen4 Fast under
`D:\Models\qwen4_fast`. The `F:` locations remain fallbacks and the existing
environment variables still override them.

For Strata the saved `runtime-0.1.77`/`control-0.1.77` pair is preferred. The
worker passes DFlash2 (`--spec 3`, `--draft-conf 0.5`,
`--draft-tap block-input`) only with an engine build 0.1.77 or newer and a
context of at most 16,384 tokens; that path uses the measured Q4_0 KV cache.
Longer windows keep the safe INT8 cache and no drafter until they are measured.
On the RTX 4080 SUPER the verified 8K and 16K runs used about 12.8 GiB of GPU
memory and 11.8 GiB of process RSS including the resident worker; the engine log
confirmed the DFlash2 drafter.

Inkling's private llama.cpp server uses full GPU offload (`-ngl 99`,
`--fit on`), `--reasoning off`, its DFlash2 draft with `-ngld 99` and
`--spec-draft-n-max 6`, and keeps the BF16 projector on the CPU.
`runtime-b13145` is copied with the CUDA runtime DLLs from `runtime-b12977`,
because without them the server silently falls back to CPU inference.

## 2026-12-15 — Strata 0.2.31 engine in the runtime and model folders

Strata 0.2.31 ships control 0.1.80 and the Qwen4 engine 0.1.79. Both are
installed under `D:\Models-Runtime\Qwen4-Strata-512K` alongside the existing
1.77 pair; the Compact v2 model, tokenizer and DFlash2 pack stay in
`D:\Models\Qwen4-Strata-512K`. Their runtimes must stay out of the LM Studio
models folder: Bionic refuses to index a models directory with more than 7000
entries, and the two Python control environments pushed `D:\Models` to 10,376
files. LM Studio then showed only its bundled Nomic embedding model and Qwen3.8
MTP and Aggressive disappeared from the Chat picker even though their GGUF
files were intact. Detection checks the model folder first, then the runtime
folders, and `WILLITRUN_STRATA_RUNTIME_DIR` overrides them. The worker prefers
0.1.79/0.1.80, then
0.1.77/0.1.77, then the unversioned `runtime`/`control` folders. The model and
the DFlash2 spec-3 setup stay unchanged; the 0.1.79 engine measured a small
improvement over 0.1.77 (about 2–7% on the fixed short and long probes) with no
regression, and the installed app loaded it end to end.

## 2026-12-14 — Profiles and estimated speed beside each Chat model

The model picker shows each model's verified roles and an estimated local
generation speed. Strata advertises Blender, tool calling and vision with an
estimated 155 tok/s; Inkling advertises computer use, tool calling and vision
with 110 tok/s; Qwen4 Fast advertises fast tool calling with 91 tok/s. In LM
Studio, the benchmarked Qwen3.8 MTP model gets reasoning, coding and tool
calling with 76 tok/s; other models get the roles their declared capabilities
support and no invented speed. The values come from the local 8,192-token
profile and are shown as estimates.

## Qwen4 in Chat, Blender and Arena

Qwen4 Compact accepts image attachments when the local Strata engine advertises vision and the
matching Vision component is installed. Chat passes PNG or JPEG attachments to the current run
and they stay available through its Blender tool calls. The Strata worker gives request-local
image files to the native CPU reader, leaving the GPU for the language model. Earlier turns
are represented by their text transcript.

Strata uses the installed Qwen4 template and tool-call parser. The regular chat workflow receives structured calls,
so file tools write into the connected workspace and events and approvals follow the same path as other models.
Chat enables the bundled Blender MCP tools when Qwen4 Compact and Blender are available. The tool opens the
workspace's `Scene.blend` with auto-execution disabled, or starts an empty scene. Successful changes are saved first
to a temporary file and then replace `Scene.blend`. Blender Python goes through the high-risk approval flow. The
chat can open the saved scene in Blender. `WILLITRUN_BLENDER` overrides executable discovery for both Chat and Video.

With Qwen4 Vision available, the Blender selector also offers Blender Skills · Archviz and Drovex Technique.
The first guides scale, camera, materials and architectural detail. The second guides procedural construction,
motivated lighting and atmosphere. Both apply to the scene described in the current message. After a successful
Blender edit, Will It Run renders the camera in a separate CPU process. For animations it samples the start,
middle and end and reports the frame numbers, camera positions and duration. The latest preview appears in the
chat and returns to Qwen4 with any original references. Up to three saved passes allow feedback without
unbounded rendering. The existing permission setting continues to apply to every generated Python call.

Arena discovers the runnable Compact model just like Chat and uses the fixed context leased for the challenge.
The PLE table is hidden from both lists. Earlier Arena runs retain the model that was selected when they were created.
The model picker reports all loaded instances, including embedding models, so the existing unload consent is visible
whenever the runner requires it.

## Context usage in single chat

The chat shows the context window granted for the current model call and the
tokens in that call. During generation the counts are estimates. Runtime usage
replaces them when the model reports it. Each tool round begins a new model call,
so adding token usage across rounds would overstate how full a single context
window is. The draft count is shown separately.

Single chat can request a context window per turn. Qwen4 Compact defaults to
512K and offers automatic 32K, 64K, 128K, 256K and 512K based on the tokenized
prompt and output budget. Auto reuses the loaded window while the request fits.
LM Studio loads toward the requested size within its model
and memory limits. The default context length in Settings remains the input
for catalog fit estimates.

## 0.4.13 — Qwen4 Compact in Chat

Chat replaces the PLE table entry with the installed Qwen4 Compact Strata model.
The old key remains valid for saved conversations. Strata opens its native
runtime on demand, counts exact prompt tokens against the fixed 524,288-token
context, streams text through the existing chat run, and releases GPU memory
when the request finishes or is cancelled. It uses its isolated tokenizer and
engine and accepts no tool or structured-output requests. LM Studio still
provides the other local chat models.

## 0.4.12 — Layout to Render and the local 3D runtime

Layout to Render offers a bundled nine-second FPV shot or an uploaded layout. The bundled
shot uses an MP4 layout and three Qwen-Image references made from the same Blender camera. Its
reference frames are 0, 108 and 216 at 24 FPS. The default resolution is 1024 × 576 for
a 16 GB GPU. The preview is a completed LTX render. Custom guides, camera layout settings and direct Blender import remain
under Advanced settings.

The sidebar uses the packaged Tauri version. The core and desktop version are advanced
together in the local build. TRELLIS.2 prefers the saved WSL distribution and checks
other registered distributions for a complete installation when the saved one fails.
The installer persists the selected distribution only after verifying the model weights.

## 2026-11-22 - pi-H3 DWD added alongside MiniMax H3 FL2VA for direct comparison

Added `pi-h3-dwd` (`imagegen/pi_h3.py`, `data/pi_h3_assets.json`) as a separate video profile
sharing `D:\Models\video\minimaxh3` with MiniMax H3 FL2VA so the owner can compare 20-step /
8-step Turbo MiniMax H3 directly against Lakonik's 4-step / 2-step DWD adapters without
duplicating the 42.5 GB base weights. `pi-H3` requires pinned `Lakonik/ComfyUI-piFlow` and
ComfyUI `>= 0.45.0`; it omits ComfyUI's built-in INT8 `BlockSparseAttention` because Lakonik
documents visible quality degradation from INT8 Sol-Attn and recommends bypassing sparse
attention when Spark-Attn/Triton is not installed.

## 2026-11-22 - Text-to-Video shares the existing video profiles

The video request selects the input mode explicitly, defaulting to keyframes for existing
recipes. Both models share verified weights, setup state and the gallery across modes.
LTX-2.5 omits the image guides in both sampling stages. MiniMax H3 uses the native FL2VA
conditioning node with no first or last frame connected.

## 2026-11-08 - Remove Voice and Qwen 3D Coder; observe video progress

The owner withdrew Voice and the Qwen 3D Coder panel. Remove their active UI,
routes, services and build wiring, preserving TRELLIS.2, Hi3D, the comparison
lab, the 3D gallery and all other model families. Earlier Voice/Qwen entries
in this document describe superseded decisions. Local model cleanup is limited
to the dedicated Voice folder and must be reported separately from code removal.
The updater must never run prepare-voice or redownload the removed models.

Video progress uses observed ComfyUI sampling events filtered to the submitted
prompt, with monotonic stage weights and the same progress element as 3D.
Socket failure is optional telemetry loss, not generation failure. Display an
unknown remaining duration instead of inventing an ETA; reserve 100% for a
validated, persisted result.

The choices that shaped Will It Run, with the reason for each. One `##` section is one decision. Read this before reopening one of them: the reason is usually the thing that is easy to forget.

Every section is also copied into the project memory (`willitrun memory import-docs`, run by the git hooks), so `willitrun memory recall "<topic>"` finds it by words. The longer arguments stay in the document an entry points to.

To add a decision: a new `##` section at the end, with the date, what was decided, why, and where it shows in the code. To change one: edit its section and say what replaced it and when. Do not delete the old reason.

## Tauri and React for the interface, not a native Windows toolkit
*From the first version. Detail: ARCHITECTURE.md.*
The interface is dense and custom (model rows, a node editor, a live activity feed), which web tooling does well, and Tauri packages it with the system WebView2 in a small installer. The Rust side stays tiny on purpose, about 150 lines that manage a child process (`desktop/src-tauri`). Do not move logic into Rust.

## A Python core, not a Rust one
*From the first version. Detail: ARCHITECTURE.md.*
LangGraph is a Python library and the workflow engine is the centre of the product. Hardware detection and scoring live in the same process, so there is one language, one test suite and no IPC schema between "analysis" and "orchestration". The cost is a bundled interpreter (about 40 MB frozen) and a slower start, accepted. Code: `backend/src/agentfit`.

## HTTP between the interface and the core, not Tauri IPC
*From the first version. Detail: ARCHITECTURE.md.*
The same API serves the desktop shell, a browser during UI development and the test suite (`TestClient`). Live updates use one Server-Sent Events stream. The core listens on 127.0.0.1 with a bearer token chosen at each launch (SECURITY.md, "The local API"). Every new endpoint is written as `@app.get("/api/...")` in `backend/src/agentfit/api/`, because the generated map and a test read routes in that form.

## SQLite, one file, numbered migrations
*From the first version. Detail: ARCHITECTURE.md.*
One file in `%LOCALAPPDATA%\Will It Run`, no server. Schema changes are numbered SQL files in `backend/src/agentfit/migrations/` (`0001_initial.sql` ... `0006_image_components.sql`), recorded in `schema_migrations`. A migration that was committed is never edited: add the next number. LangGraph checkpoints use a second SQLite file.

## llmfit is adapted and reused as data, never wrapped
*Commit studied: 1a4e9a0. Detail: ARCHITECTURE.md, table "llmfit: reused, adapted, wrapped or reimplemented".*
The quantization tables, the memory and KV-cache formulas, the bandwidth model of speed and the GPU tables were adapted to Python (`fit/`, `hardware/gpu_tables.py`). The model database is reused as an offline seed (`scripts/build_seed_catalog.py`). Hardware detection was rewritten for Windows only. The `llmfit-core` crate is not linked: it would add a second engine and an IPC schema for a few hundred lines of arithmetic.

## LM Studio is the model runtime and is not bundled
*From the first version. Detail: LM_STUDIO.md.*
Will It Run talks to LM Studio's REST API and its `lms` CLI. The model list is merged from both because neither knows everything: the CLI knows each model's file path (which maps it back to its Hugging Face repository), the REST API knows capabilities and what is loaded. Either one alone still works. Use only documented LM Studio and LangGraph behaviour, and list new usage in LM_STUDIO.md or LANGGRAPH.md.

## The Project Brain is built into the app
*2026-10-13. Detail: MEMORY.md, "Why it is built in, and what it borrows".*
The permanent memory of a project is tables in the SQLite file the app already has, an FTS5 index, and vectors from the runtime the app already uses. No memory library was added: mem0 calls a language model twice per write and needs a graph database for its graph, claude-mem is a plugin for other tools, LightRAG and GraphRAG index documents rather than what agents do, Graphiti needs a graph database. Adopted ideas: typed entries captured from tool calls (claude-mem), one store searched by vectors and graph together with a new fact replacing the old (mem0), what was replaced is kept and marked (Graphiti). Code: `backend/src/agentfit/brain`.

## Image generation is not a ModelRuntime, and ComfyUI is the engine
*2026-10. Detail: IMAGE_STUDIO.md, ARCHITECTURE.md ("Runtime abstraction").*
A diffusion model is not loaded, given a conversation and unloaded: it is a graph of nodes that runs once and writes a file, and its "model" is several files whose names must match. So `agentfit/imagegen` is a job runner of its own against ComfyUI's HTTP API. ComfyUI is GPL-3.0 and is not bundled or installed by the app: embedding a diffusion runtime would mean shipping gigabytes of wheels, CUDA kernels and model licences in an app whose job is to measure what a PC can run. Rule for the whole feature: nothing is claimed as installed unless the file is on disk where ComfyUI looks for it, and nothing is queued unless every node class of the graph exists.

## The Images catalog is photographic, with one exception
*2026-10-27. Detail: IMAGE_STUDIO.md.*
The person who owns the project wants photoreal pictures (including uncensored ones of adults) and said cartoon models do not interest them. NoobAI, Illustrious and the Kroma builds were removed. The one exception, asked for by name, is Pony Diffusion V6 XL, which draws anime by default: its entry starts from a photographic negative prompt (`source_anime, source_cartoon, 3d, drawing`), and on this PC it only made a photograph when prompted with photographic tags, not with a descriptive sentence. Do not add anime or illustration models back without being asked.

## Every model comes from a free source, Hugging Face first
*2026-10-27. Detail: IMAGE_STUDIO.md.*
The owner wants everything free and does not want to use Civitai. Civitai answers 401 to a download without a personal API token, so its entries stay in the catalog flagged `needs_token`, are refused before queueing, and are never pushed on the person. New models are added from Hugging Face files that need no token. A source is verified (the URL answers, the size and checksum match) before it is written into `data/components.json`.

## The Arena has no judge model: code checks the answers
*Detail: ARENA.md.*
Each question has a verifier written as code, a reference answer and wrong answers that must fail. What no code can judge is never counted as right or wrong: it is shown as **not evaluated**, and a person's mark on it never enters a score. Every model gets the same messages byte for byte and the same sampling. Every score has a 95% interval from a bootstrap with a fixed seed.

## The Arena suite is versioned and pinned by hash
*Detail: ARENA.md, "Reproducible" and "In the code" (the last lines say how to add a question).*
`SUITE_VERSION` (`backend/src/agentfit/arena/__init__.py`) changes whenever a question, a verifier or the way an answer is read changes, because results of two versions are not comparable. The canonical seed (42) is pinned by hash in `tests/test_arena_bank.py`: change a question and the test stops you until you also bump the version and pin the new hash it prints. A run stores its own questions, so it can be read after the bank changes.

## Interface text: English is the key, Italian lives in a catalog
*Detail: LOCALIZATION.md.*
Both sides use the English text as the key, gettext style: `t("Explore Models")` in the interface and `tr("...")` in the core. The Italian is in `desktop/src/locales/it.txt` (which generates `it.ts`, never edited by hand) and `backend/src/agentfit/locales/it.py`. A string without an Italian translation, or a translation that drops a placeholder, fails the suite. Text sent to models and logs are never translated. The Arena stores the reason of a verdict as an English template and translates it when it is read.

## No fabrication, and every automatic choice explains itself
*Detail: DEVELOPMENT.md, "Conventions".*
A value that is not known is `None` in Python and "Unknown" or "Not measured" in the interface; no default may look like data. Anything Will It Run decides for the person returns its reasons (`reasons`, `why`, `quant_reasoning`, `explanations`).

## The internal name stays agentfit
*Detail: DEVELOPMENT.md, "Names that did not change".*
The project started as AgentFit. The Python package `agentfit`, the environment variables (`AGENTFIT_HOME`, `AGENTFIT_TOKEN`, `AGENTFIT_PARENT_PID`), the database file `agentfit.sqlite3` and the Cargo package keep that name on purpose; nothing a user sees depends on them. The `agentfit` command is an alias of `willitrun`.

## Context for coding agents: a map made from the code, a code graph, a memory made from facts
*2026-10-27. Detail: AGENT_CONTEXT.md.*
The project is large (about 40,000 lines of Python, 20,000 of TypeScript, 133 routes, 23 tables) and models change it in sessions that start empty. Chosen: `AGENTS.md` (rules, short) plus `docs/map/` generated from the code by `scripts/build_context.py` (never written by a model, so never wrong in its own way); CodeGraph (MIT, local, one MCP tool, updates itself) for symbols, callers and blast radius; and the Project Brain as the memory, fed without a model by a transcript ledger, by git hooks and by `docs/DECISIONS.md` and `docs/LESSONS.md`, and served over MCP and the command line. Everything is free, local and runs by itself. Turned down, with the reasons: GitNexus (non-commercial licence, 19 tools, too heavy for a local model with an 8k window), Serena (about 29 tools), codebase-memory-mcp (17 tools, a binary with documented Defender false positives), claude-mem (hosted observer), Graphiti (a graph database), Graphify and CodeGraph's hosted platforms (accounts, paid tiers). Evidence is mixed: vendors report large savings, an independent benchmark found none below about 25,000 nodes, and this repo has about 3,000 symbols. CodeGraph therefore stays only while it helps (`codegraph uninstall` removes it); the map and the memory do not depend on it. First measurement, the same day: on four read-only tasks fresh Haiku agents with and without all of this were equally right, equally fast and equally cheap, and the graph's caller list was incomplete (AGENT_CONTEXT.md, "Measured"). So the benefit is unproven here; it was not tested on edits, on a small local model or across sessions.

## Architecture contracts record today's layering
*2026-10-27. Detail: `backend/.importlinter`.*
`lint-imports` (import-linter) checks eight contracts computed from the real import graph: the entry stack is cli over api over doctor over app; engines and libraries never import the entry points; paths, config, database, events, translations and branding import no feature; hardware and fit know nothing of models or workflows; the Brain depends on the database and the log only; the image studio is independent of the Arena, workflows, teams, cloning and the LLM runtime; the Arena, benchmark and chat do not import one another; the Arena imports no other feature directly. Two cycles exist and are accepted: `teams` and `workflows`, `lmstudio` and `runtime`. Do not add a third. To loosen a contract, change the file and add the reason here.

## Hooks help, CI decides, generated files are never edited
*2026-10-27. Detail: AGENT_CONTEXT.md.*
The git hooks (`.githooks/`, turned on by `core.hooksPath`) and the Claude Code hooks (`.claude/settings.json`) save work and never block it: a failure inside them is skipped. The gate is CI (`.github/workflows/ci.yml`: ruff, import contracts, pytest, the Italian catalog, the map with `--check`, then tsc, eslint and vitest). `docs/map/` and `desktop/src/locales/it.ts` are generated; edit their sources and run the generator (a Claude Code hook refuses to edit them by hand).

## Commit and push only when asked, and "main" means master
*2026-10-27. Standing instruction from the owner.*
Nothing is committed or pushed unless the person asks. The repository's default branch is `master`; "push to main" means push `master`. `.shots/` (development screenshots, which can show generated pictures) is never committed: the GitHub repository is public.

## A clone is the page as the browser rendered it, not a model's description of it
*2026-10-27. Detail: CLONE.md.*
The first version had a model follow the skill of ai-site-cloner. On a local 27B model (about 27K tokens of context, 12K of them the skill) a run of 2 h 39 min on brioni.com made 776 tool calls and built no component; guards around the loop did not change that, because the skill assumes a model that keeps a whole site in its head. The default is now an exact copy: Chrome renders the page, `capture.mjs` freezes what it rendered (markup, style rules, pictures, fonts, shadow DOM flattened, a phone variant of each section), `replica.py` writes a Next.js project and `measure.mjs` compares it with the original's screenshots. Accuracy on brioni.com, measured on the built project: 99.9%, in 65 seconds, with no model for the copy. The agent mode stays for the models it works with. Code: `backend/src/agentfit/clone/pipeline.py`.

## A local model does small jobs that a number can check
*2026-10-27. Detail: CLONE.md, "From a picture".*
A model of 27B on a 16 GB card has about 27K tokens, and a long tool loop spends them on re-reading. So a model is used as a function: one bounded question (name these sections, write this region from its crop, rewrite it from its score), an answer that code validates, and a measure that decides whether the answer stays. Places and sizes come from data, not from the model; a rewrite that does not raise the score is undone; motion that moves the page at rest is removed, and the motion is a fixed GSAP component that only takes numbers (the model chose the GSAP code once and the measure threw it out). The photographs of a picture are its own crops, and the report says which share of the page that is, so the accuracy cannot be raised by copying. A step that is code (capture, build, measure) never asks a model. Code: `clone/picture.py`.

## Skills are fetched at a pinned commit and a step is given only the sentences it needs
*2026-10-27, changed 2026-10-28. Detail: CLONE.md, "Skills".*
GSAP's, Anthropic's frontend-design, Vercel's, Three.js and Playwright's skills are installed the way the clone kit is: `git fetch` of one commit, checked against its hash, never bundled, kept with their licences in `tools/skills/<owner>__<repo>@<commit>`, once per PC. A run copies the ones it wants into its project (`.skills/`). A step of a run is given a few sentences of a skill, picked by a phrase (`SkillStore.excerpt`, `picture.GUIDANCE`), only where they bear on the choice the step asks of the model: today the motion, which gets the design skill's paragraph on motion and the GSAP skill's note on the strength of the eases. Composition and refinement get none, because the design skill tells a model to take aesthetic risks and what they write is a copy. The first version said the model reads the skills with `read_file` and sees a line of each in its prompt; no step has that tool and nothing called the function that wrote the line, so no model was shown a skill. The Playwright CLI is not installed as a global npm package. Code: `clone/skills.py`, `clone/picture.py`.

## Master prompts: the library is curated and the composer is code
*2026-10-28. Detail: CLONE.md, "Master prompts".*
The prompts are Markdown files written by hand and checked at load (`clone/library.py`); which of them a page needs is decided by a table of rules in code (`clone/compose.py`), and every recipe it picks comes with its reason. No model writes or chooses a prompt, so the same DNA gives the same prompt and the reason can be read. The composer states the measured values once, in one "Site DNA" block, and a recipe's placeholder points at its line, because the same nine numbers twice would spend the 12,000-token budget on repetition. The titles and summaries carry their Italian in the file (`title_it`, `summary_it`) so the interface needs no second catalog for the library. Five pilot prompts ship; forty-five are planned, and a prompt is "Not tested yet" until a real builder has used it (`proofs.json`).

## A site's DNA is collected by a script of its own and read in Python, in a study that uses no model
*2026-10-28. Detail: CLONE.md, "Site DNA".*
`dna.mjs` only collects: counts, histograms and short lists from a live page, `null` plus a reason where it could not measure. Every interpretation (roles, palette, which library, what is recommended) is Python (`dna.py`) that tests can feed with a saved JSON, with no browser. `dna.mjs` repeats the launch code of `capture.mjs` on purpose: two scripts that share nothing but habits cannot break each other. A study is a model-less run of the workflows engine (the validator accepts a workflow with checks and no agent). An unknown value is never replaced by one that looks like data.

## Third-party skill scripts are never copied, and design packs are separate from picture packs
*2026-10-28. Detail: CLONE.md, "Skills".*
The three design packs (taste-skill, MotionSites, impeccable) keep text and data only: `scripts/`, `assets/`, `examples/` and `media/` are dropped by the copy (`SkillPack.exclude`), because a script from the internet should not land in a person's project to be run by an agent, and MotionSites' examples and media are not under its licence. The packs have a `purpose`: `picture` for what a build from a picture fetches, `design` for what the master prompts cite and are asked for by id, so that adding a pack to `PACKS` does not change what every picture build downloads. `git fetch` takes the whole commit, so the notices say "not kept", not "not fetched" (impeccable: 86 MB downloaded, 0.46 MB kept). The texts of the skills still mention the scripts; the prompts never tell a builder to run them. Impeccable's `reference/ios.md` and `android.md` come from ehmo/platform-design-skills (MIT) and are credited in the notices and in the marker.

## A skill folder is ours only if it carries our marker, and its name is the folder's, not the header's
*2026-10-28. Detail: `clone/skills.py`, `install_into`.*
`.claude/skills/<name>` may hold the person's own skill. The folders this program writes carry a marker file (`.willitrun-skill`), written first and removed last; a folder without it is never overwritten or deleted. The name a skill answers to is its folder's (taste-skill's header says `design-taste-frontend`, its folder `taste-skill`), so the copy is placed by folder name and a header that is not a safe folder name is refused. `install_into` does not raise on one bad skill: it returns `written`, `skipped`, and `failed` (the key and the reason), and the others go on.


## 2026-10-30 — Video studio shares the Images engine

Videos lives directly below Images, with its own Wan 2.2 I2V workflow and MP4 gallery.
It reuses the ComfyUI process, client, authenticated image upload and event bus; it never starts
another runtime or substitutes the user's Q6_K experts with the existing Q4 models. A separate
launch-only paths file registers D:\Models for diffusion models, leaving ComfyUI's own YAML intact.
On this PC, two same-volume hard links in ComfyUI's diffusion_models also expose the originals to
the already-running engine, without copying 24 GB or interrupting it.

Requests preserve the seed and all sampling settings. HighNoise hands its unfinished latent to
LowNoise with noise disabled. Tiled VAE decoding limits decode memory. The gallery stores an MP4
and an atomically published JSON recipe per video under app data, avoiding an unnecessary database
schema change. Cancellation deletes only its own queued prompt and interrupts only when that prompt
is running. No timing or hardware-fit guarantee is inferred from file size.


## 2026-10-30 — First/last-frame video has four explicit local profiles

Keep the original Wan 2.2 I2V A14B Q6_K pair and add Fun-InP 5B Q6_K, Fun-InP A14B Q4_K_M,
and Wan 2.1 FLF2V 14B Q4_K_M. The selected quants leave the drive's 30 GiB reserve intact and
avoid assuming both 14B experts can remain in 16 GB VRAM. No profile substitutes another file.
The model name, sampling settings and both input image names are preserved in each recipe.

The catalog describes roles, conditioning and defaults rather than copying one graph to every
family: Fun 5B uses its own Wan 2.2 VAE and one sampler; both A14B profiles use two experts;
Wan 2.1 FLF2V uses a single model plus CLIP Vision H for each endpoint. Only Wan 2.1 requires
the ending picture; the others retain a single-picture mode. Tiled decoding is shared.
Source commits, sizes and SHA-256 are pinned in video_assets.json. Dependencies remain in
role-specific directories, avoiding a flat-folder mapping to every ComfyUI model role.


## 2026-10-30 — Separate native Wan generation from verified hero export

The owner requires the same 1920x1080 / 30 distinct fps / 6-15 seconds from all four
video profiles. Generate the whole selected interval at each model's native rate;
keep native resolution adjustable for memory, then use the already-installed local
FFmpeg for motion-compensated interpolation and Lanczos resizing. No extra model,
cloud, account or neural-upscaling claim is necessary. Describe upscaled output in
the UI and preserve native versus final specifications in separate recipe fields.
Decode and measure the result before atomic gallery publication. Reject repeated
adjacent frames rather than claiming frame-rate metadata proves distinct motion.
Legacy raw recipes retain their meaning; the new UI always requests hero export.


## 2026-10-31 — Save video prompt pairs independently of generated videos

A reusable effect needs its positive and negative texts kept together. Store named pairs
in a dedicated videos/prompts directory under app data, with atomic JSON publication,
independent of gallery recipes and without a new database migration. Gallery deletion
must not remove saved pairs. Reuse fills the two text fields only, preserving current
photos and sampling choices rather than reusing stale uploaded filenames or implying a
prompt alone reproduces an identical video. Both texts stay selectable in the desktop
shell, whose global CSS otherwise disables selection; reuse the existing clipboard helper.


## 2026-10-31 — Diagnose published video separately from native generation quality

The local QA harness in scripts/video_qa uses the existing authenticated studio APIs,
sequential jobs and ignored scratch outputs. It records requested native settings and
measured Full HD output separately: interpolation and scaling do not establish native
1080p quality. Endpoint SSIM, temporal screening and optical-flow track survival are
measurements with explicit heuristic thresholds; they never certify rigid 3D geometry
or fabricate a Gaussian reconstruction. Models requiring two images remain unsupported
in a true single-image case. Qwen BF16 refers to the diffusor; its installed encoder
remains INT8. A repeated First/Last case supplies the requested fourth stress scenario.


## 2026-10-31 — Preserve entire video references and enforce 720p FLF resolution

Video inputs use core ComfyUI resize-and-pad before conditioning; portrait generation
follows source orientation and Full HD export adds borders rather than cropping.
The 720p-only FLF profile cannot silently run a tiny latent for a Full HD request.
Legacy raw recipes remain valid, while new Full HD requests enforce the native
minimum. Decode with the official VAEDecode path instead of forcing very short
temporal tiles. These are pipeline correctness fixes, not a promise of AI-generated
rigid 3D motion or a change to the explicitly selected model quantization.


## 2026-10-31 — Expose short native transitions as explicit slow motion

Keep export duration separate from native motion length. A visible Slow motion
control supplies optional motion_frames; do not silently claim 33 frames at 16 fps
were generated as eight seconds. Store native interval, requested export duration
and timing mode. Existing API requests without motion_frames keep continuous
generation. The live 720p FLF comparison used the official 33-frame recipe, with a
verified eight-second/240-frame export, and separated the object throughout the shot
instead of postponing almost all separation to the end of a long native clip.


## 2026-10-31 — TRELLIS lives in its own WSL2 runtime

The 3D page uses Microsoft TRELLIS-image-large through an isolated Python 3.10,
PyTorch 2.4 / CUDA 12.1 environment in a user-selected existing WSL distribution.
The core and ComfyUI never import its native CUDA extensions. Setup is explicit,
free and local; the official TRELLIS revision is pinned in trellis_setup.sh.
Images travel as bounded PNG payloads over stdin; the worker returns a GLB which
is validated before the core saves its recipe and exposes it in the gallery.
Video references supply one frame, not an animated reconstruction. Model weights,
DINOv2 and background removal assets may download on first use. The upstream
minimum is an NVIDIA GPU with 16 GB VRAM; this is not a guarantee that other loaded
models leave sufficient free memory. Tests use fake subprocess results.


## 2026-10-31 — Explicit 3D photo-to-export flow and high detail

The 3D page exposes Upload photo, Generate 3D model and Export GLB as three visible
steps. High detail requests 24 sampler steps, a 2048-pixel texture and 30 percent
triangle removal; Standard keeps the original 12-step, 1024-pixel, 95-percent-removal
preview recipe. Legacy API requests default to Standard. Store quality in each
recipe and release the generator weights before textured-mesh export to leave GPU
space for larger outputs. The real high-detail samurai run on the 16 GB RTX 4080
SUPER produced 132,344 triangles and 81,376 exported vertices in a 6,477,680-byte
GLB in 78.5 seconds with weights cached. This improves the local output and does
not establish equivalence with the separate proprietary Tripo Studio engine.

## 2026-11-01 — Replace TRELLIS v1 with TRELLIS.2 at explicit 1536³

The owner requested removing the old engine and installing TRELLIS.2 at 1536³.
Keep the gallery and authenticated upload/export API, replace the isolated runtime
with `willitrun-trellis2` and use only the 1536 cascade/4K PBR export profile.
CPU offloading changes model placement, not the requested spatial resolution.
Upstream can silently reduce resolution when its token limit is reached; permit
the full 1536 sparse grid and verify voxel size before accepting output instead.
On the owner's 16 GB GPU, show the official 24 GB requirement and report failure
honestly if insufficient memory prevents generation.
Pin all inference assets with size and SHA-256. Use public timm DINOv3 ViT-L/16
weights and local U2Net preprocessing to avoid requiring accounts for gated
auxiliary models. Do not delete pre-existing generated models during migration.

## 2026-11-01 — Explicit memory profiles and separate Web assets

The new action-pose samurai fails at 1536³ on 16 GB but succeeds at 1024³.
Default to explicit 1024³ while retaining the experimental 1536³ option; never
silently reduce a selected resolution. Keep original GLB bytes and build Web
copies separately with a 25–30k triangle budget, real high-to-low Normal/PBR
bake and Draco/WebP. Deletions are recoverable in a local trash directory.
Share one 3D task slot across generation, Web bake and Qwen code generation.
Qwen is a procedural scene coder: do not present it as image reconstruction.
Render its generated HTML in an opaque sandbox on a separate narrow server,
without application credentials or network access; bundle Three.js offline.
The user expressly excluded running the actual Qwen model during integration.

## 2026-11-01 — Confronto Web and explicit quality maxima

The owner chose the comparison layout and prioritizes detail over generation cost.
Give the viewer the full page width, collapse generation controls and display the
original beside its true Web copy. Use one renderer with scissored views, a shared
camera, identical lighting and the original bounds; independent auto-framing can
hide geometric differences. Resizing and expanded mode preserve the current view.
Provide drag, slider and Escape/focus behavior for resizing/expanded viewing.
Default UI controls to explicit supported maxima without changing API defaults or
claiming that a high seed/step count proves quality. Preserve the original export.
Research the author's coder constraints and adapt prompts to the existing offline
global THREE runtime; never run the owner's Qwen model to test these prompts.
# Studio and recoverable local scene generation

The 3D page uses a single Studio viewport with original/Web selection instead of
side-by-side comparison. Both exports remain available. Qwen continuation and
recovery share the existing 3D job slot and model gateway; recovered scenes get a
new identifier with a parent link. Preview errors are sent from the opaque iframe
using a narrowly checked source window; its network restrictions remain intact.

## 2026-11-02 — Keep the 3D gallery beside the Studio at desktop zoom

Use left gallery/export controls, center viewport and right generation controls,
starting three columns at lg rather than xl. The installed WebView's interface
zoom reduced its CSS viewport enough to stack settings at xl despite a 1440 px
physical window. Preserve adjustable height, with a 400 px initial value. Render
visible model thumbnails sequentially, cache their images and release temporary
WebGL contexts. Keep original GLB and separate Web export behavior unchanged.

## 2026-11-02 — Repair Qwen errors into new copies

Document termination alone is insufficient. Use local Node's parser when available,
never execution, before accepting newly generated inline JavaScript. Feed syntax
errors into bounded full rewrites; expose preview runtime errors as Repair scene.
Preserve original scenes and parent links. Scene deletion is explicit and scoped
to owned files, leaving external exports intact. The shared task slot, MTP-off
policy and opaque offline preview remain the boundaries for generated code.

## 2026-11-02 — Model research is separate from installed capabilities

The owner canceled Hunyuan3D 2.1 integration. No Hunyuan3D engine or alternative
Three.js coder was added, downloaded or enabled. Atelier, OBSIDIAN, larger Qwen
models and alternative video generators were research candidates, not measured
improvements or shipped features. The existing 4B coder remains integrated.
Do not turn recommendations into inventory.

## 2026-11-02 — Consolidate local studios and Dynamic mirror in 0.4.0

Release the accumulated local work together: TRELLIS.2 and Web exports, the Qwen
scene coder and Studio layout, four Wan video profiles with saved prompts and
explicit finishing/slow motion, and Dynamic mirror's browser recording/replay and
measured reports. Preserve separate original/Web assets, model-specific workflows
and honest quality/coverage limits. Video QA tools operate on synthetic fixtures
or explicitly requested local runs; their media and reports remain ignored.
The detailed product changes are in RELEASE_NOTES_0.4.0.md, 3D_STUDIO.md,
VIDEO_STUDIO.md and CLONE.md. Browser recordings under .playwright-cli are private
development outputs and are excluded alongside .shots. The owner authorized
committing all source changes, publishing master and creating the new version tag.

## 2026-11-03 — Optional Hi3D tests in the 3D studio

The owner explicitly requested Hi3D inside the installed application to run their
own tests, without introducing scene decomposition. Keep TRELLIS.2 generation as
it is and add an optional selected-model refinement action. Reuse the isolated
Hi3D runtime and verified pinned public assets, the existing shared 3D task slot,
authenticated routes and gallery. Each refinement stores a new GLB and recipe
with source/reference hashes, requested settings and actual geometry counts.
The original and its reference remain intact. Hi3D is geometry only; do not claim
textures, UVs or a PBR Web export. Compare the source and result in neutral gray
with a shared camera and documented uniform size normalization. Let the owner
select 512, 1024 or 1536 explicitly, never silently reduce resolution, and retain
the experimental-memory note for 1536 on 16 GB. No cloud, account or paid service.

## 2026-11-03 — Google Flow with the owner's existing Pro credits

The owner explicitly selected Google Flow as the only external video generator.
Keep Google authentication and credit spending in its normal browser interface.
Will It Run prepares first/last reference copies and the prompt, opens Flow, then
imports a downloaded MP4 and extracts 150 WebP frames locally with FFmpeg. This
is a browser-assisted handoff, not a Google API or an autonomous MCP connection.
Never store Google passwords, cookies or access tokens, infer a credit balance,
or claim an imported video's model has been independently authenticated.
Validate actual streams, duration and frame count; publish the sequence ZIP only
after complete extraction. Keep local Wan generation available separately.

The three hero experiences combine real interactive GLBs with scroll-scrubbed
Flow footage, with provenance kept alongside the project. A video adds character
motion but does not add a skeleton or animation clips to the original models.

## 2026-11-03 — Preserve source appearance on Hi3D geometry

Hi3D itself supplies geometry only. When the source contains color, transfer
approximate per-vertex RGBA from nearest source vertices after bounding-box
centering and uniform scaling. This adds appearance without UV unwrapping on the
refined million-face output. Keep the source intact; record source_vertex_colors
in the recipe and label the result as approximate, without PBR textures or UVs.
Do not offer texture-based Web baking for this representation. A source without
appearance remains explicitly geometry-only. Existing geometry-only results are
preserved when creating colored recovery copies.


## 2026-11-07 - Local 3D comparison lab and Voice

Keep TRELLIS.2, Hi3D and 3D Coder unchanged. Add isolated pinned runtimes for
Pixal3D, SUPRA-Tex and Gaussian generators; keep GLB and Gaussian PLY results
separate. Idol uses public repacked weights and compatible TripoSplat code,
explicitly experimental. Companion applications keep their own interfaces and
export/import handoff. Scenario instructions are not a generative model.

Voice uses VoxCPM2 and dots.tts SOAR for Italian, Apache-2.0 licensing and a
16 GB GPU. This is a hardware/license choice, not a measured quality ranking.
No ML dependencies enter the core. Voice is an independent engine in import
contracts; the API injects the shared 3D task slot without cross-engine imports.
Published model manifests and actual files gate readiness. No successful setup
or generation is fabricated when downloads, WSL or CUDA cannot be verified.
See VOICE_STUDIO.md and 3D_STUDIO.md for implementation and verification limits.

## 2026-11-07 - Prepare both voices and organize 3D by the task

The owner requested both voices preinstalled and a simpler 3D workflow. The
local updater now gates application replacement on `prepare-voice` verifying
both engines. Ready engines are kept; a failed download is resumable and does
not become an Installed label. Voice is wired once through AppServices for CLI
and API. The UI keeps one setup repair action and hides optional parameters.

3D starts with photo-to-object and separates text-to-HTML scenes from optional
refiners, Gaussian generators, companion studios and expert instructions. A
purpose/output/status table replaces the undifferentiated engine cards. WSL
access failures report an unknown state instead of an invented missing install.

## 2026-11-07 - Voice follows the existing model folder and verifies audio

The owner explicitly keeps models under D:\Models. Voice now reads the existing
storage.custom_model_dir setting through AppServices rather than silently using
the application-data drive. Only model files and receipts follow that folder;
recordings and history keep their existing private location.

Windows voice setup uses the already selected WSL distribution, isolating both
TTS stacks from the core and the TRELLIS environment. The pinned dots.tts code
imports WeTextProcessing/Pynini during runtime import and targets Linux/macOS;
an untested native Windows pip install is insufficient proof of compatibility.
The updater now requests actual short TTS and reference-voice jobs before
reporting completion. File/import readiness and audio verification stay distinct.
Existing verified model files do not consume a second download reservation;
the disk reserve for new downloads is unchanged.

## 2026-11-07 - Embedded dots.tts audio excludes the upstream demo UI

The pinned dots.tts package requires Gradio >=6.17,<7, pinned to 6.17.0 in its
recommended constraints. An owner's setup log proves that requirement cannot
resolve in their installation. Our worker uses DotsTtsRuntime directly and the
React app provides its interface. Install the unchanged source without resolving
its dependencies, then install its declared requirements except the exact Gradio
package, retaining all other requirements and upstream constraints. Record that
intentional profile explicitly. Do not edit the pinned checkout or downgrade
runtime dependencies opportunistically. Setup still requires imports and CUDA;
the updater still requires generated audio before replacing the app.

## 2026-11-07 - Import WhatsApp voice recordings without manual conversion

Voice accepts WAV and Ogg/Opus references in the same upload flow. Reuse the local
FFmpeg discovery used by video finishing through the shared media helper, keeping
the Voice and Images engines independent. Detect Ogg by content, force its demuxer
and local-only protocols, bound conversion time and decoded duration, then validate
the PCM WAV before retaining it. References still require 3-60 seconds and at most
20 MB compressed input. Long audio is rejected instead of quietly cropped. The
models keep their existing WAV-only private input contract; no new ML dependency,
network service or permanent copy of the source recording is needed.

## 2026-11-07 - Restore the earlier 3D layout at the owner's request

Undo the task-tab presentation and restore the existing three-column studio:
gallery/export on the left, preview in the center, generation controls/Hi3D on
the right. Show generation and export parameters directly and restore comparison
engine cards. Keep 3D Coder and the comparison lab below the main studio. This is
a presentation rollback, preserving all current engines, gallery/source comparison,
unknown WSL probe handling and Voice's new Ogg/Opus import.

## 2026-11-08 - Retire Voice and Qwen 3D Coder; report video progress

The owner superseded the earlier Voice and scene-coder decisions: remove the
Voice interface, engine integration and automatic setup, and remove only Qwen
3D Coder from the 3D studio. Keep TRELLIS.2, Hi3D, the comparison lab, galleries,
original GLBs and Web export. Do not delete a general-purpose Qwen model merely
because the removed scene-coder used it.

Observe ComfyUI progress for the submitted video prompt only. Keep percentages
monotonic across both Wan samplers and show decoding, encoding, saving and
finishing separately. Socket loss must not fail generation. A percentage is
workflow progress, not a measured ETA; an unknown remaining duration stays
unknown. Only the saved MP4 and recipe permit 100 percent. Release as 0.4.1.

Voice model cleanup is limited to the dedicated VoxCPM2 and dots.tts SOAR model
directories after checking their resolved paths. Do not treat code removal as
proof that files on the owner's drive were deleted; record the actual result.

Initial verification on 2026-11-08: GitHub CI passed 2,635 backend tests (25 skipped),
158 frontend tests, lint, import contracts, translations and generated maps.
The 0.4.1 source is published on master and tagged v0.4.1. A local update package
with 310 files passes its SHA-256 manifest check. The existing installed app was
still 0.4.0 when inspected; replacement has not been verified. The dedicated
Voice model directories still contain 10,125,641,076 bytes. Cleanup is unfinished:
shell writes outside the workspace are restricted and the native Explorer
connection could not inspect its minimized window. Do not report those files
deleted or the installed application updated on the basis of this release.

Follow-up on 2026-11-08: the local checkout was compared with published master;
its source changes were identical, with only generated maps out of date. A local
Git stash preserves that snapshot; the checkout was fast-forwarded to the
published commits. After inspecting the installed-model markers and rejecting
redirected folders, only `D:\Models\Voice\voxcpm2` and
`D:\Models\Voice\dots-soar` were deleted, then their empty Voice parent.
Verified removal: 24 files, 10,125,641,076 bytes; all three
paths are now absent. This completes the previously unfinished model cleanup.

The retry of the existing v0.4.1 tag completed on GitHub:
<https://github.com/daniele9233/will-it-run/actions/runs/42473799795>.
The release now contains `WillItRun-0.4.1-Setup-x64.exe` (33,765,498 bytes) and its
SHA-256 file. Downloaded both assets and verified the installer against both the
checksum file and GitHub's asset digest:
`6b71112f2da1b7b82a7649d403eb6301ac3cc203020e64077b16df3f3e025bd6`.
The complete local `python -X utf8 scripts/check.py --all` also passed. The verified
release was installed over the idle 0.4.0 application: installer exit code 0,
desktop ProductVersion 0.4.1, frozen-core `version` reporting Will It Run 0.4.1.
Both the installed desktop and its core remained running after launch. The Voice
model directory remains absent. No new real GPU generation was run.

## 2026-11-08 - Keep two Wan profiles and add explicit Ref2VA input semantics

The owner removed Google Flow and the Fun-InP 5B/A14B video profiles. Keep only
the original Wan 2.2 I2V Q6_K pair and Wan 2.1 FLF2V 720P Q4_K_M among the Wan
models. Remove the retired GGUFs, the exclusive 5B VAE and their verified hard
links; preserve shared encoders, retained weights and saved videos. Verified
cleanup removed 24,951,591,008 bytes of underlying model files. Flow's active UI,
routes and service are removed, superseding its earlier browser-handoff decision.

Add the requested Kablex Ref2VA-VSA project as a separate MiniMax H3 profile.
Use the pinned upstream four-step workflow with its own encoders, VAEs, LoRA,
gate, sampler and 17n+5 temporal grid. Never pass these controls or weights to a
Wan graph. Preserve generated audio through Full HD finishing. Keep a first/last
endpoint distinct from a subject reference in the UI and reject unsupported
request fields. The 24 GB upstream recommendation remains visible on this 16 GB
PC; verified prerequisites and downloaded weights are not a measured generation.

All six immutable sources were checked against publisher metadata and HTTP HEAD.
Setup downloaded and SHA-256-verified 48,280,301,087 bytes under D:\Models\video\ref2va
and verified the custom-node commit 323a0a5f7c636cc70f95464145732f81f04a72e9.
Setup runs locally, is cancellable and resumable, and never installs ML libraries
in the core's environment. The selected ComfyUI already provides CUDA sol_attn.

The local build and installed-WebView verification succeeded. All three active
profiles reported ready. A real Ref2VA generation on the 16 GB RTX 4080 SUPER
completed in 153.7 seconds with seed 42, 4 steps, sparsity 0.75 and a 768 x 1344
portrait canvas. The saved five-second Full HD MP4 has 150 distinct frames at
30 fps and retained generated audio. The bar completed at 100% after persistence.
The 24 GB upstream recommendation remains the documented baseline; this records
one successful local configuration. Details and the job ID are in VIDEO_STUDIO.md.

## 2026-11-08 - Add RelayVSR as existing-video restoration with measured limits

The owner requested both Comfy-Org RelayVSR INT8 models in Videos, under D:\Models,
with real disk/GPU verification, then supplied test.mp4 for the test. Add a separate
upscaling panel, preserving the two Wan and Ref2VA generation profiles. Pair each
scale with its own Flash VAE; reuse the verified downloader and the shared video
task slot. Preserve source files and publish upscaled copies only after validation.

Use official native ComfyUI RelayVSR support, pinned runtime commit
0decb39ee5b5e17c200334589fc317dbbe98310e and CUDA window_attention, rather than
adding another runtime. Four SHA-256-verified files at HF revision
4aa28ada1785a03e9355c28f989b9ed3fdcb9f8e occupy 10,582,994,448 bytes under
D:\Models\video\relayvsr. Keep average frame rate and audio; make normalization
of irregular timestamps explicit and respect anamorphic display geometry.

Bound 4K RAM by retaining coarse temporal context but trimming that context from
latents and images before Flash decoding. Keep each requested frame once, in order.
The recipe returns reasons for output preparation and memory-window choices.
Display actual whole-job throughput, not an inherited real-time marketing claim.

On the owner's whole 312-frame, 16:9 anamorphic test.mp4, both models produced
1080p and 4K with matching average FPS and audio. End-to-end times were 55.08/52.27
seconds at 1080p and 307.85/258.00 at 4K (2x/4x). Sampled whole-GPU usage peaked
at 11,762 MiB on the 16 GB RTX 4080 SUPER. Source hash was unchanged. Real time
was not reached. The updated local installer was built and installed; details,
resource measurements and ignored result paths are in VIDEO_STUDIO.md.

## 2026-11-08 - Publish the accumulated video work as 0.4.2

The owner explicitly requested GitHub publication and a new tagged release after
the local Ref2VA/RelayVSR work. Publish the validated source, updated documentation,
translations, model manifests and tests together as v0.4.2 on master. Keep private
inputs, generated media, local runtime installations and model weights out of the
public commit. Existing v0.4.1 remains immutable.

Use the GitHub Windows release workflow to build the tagged source and attach
the versioned installer and SHA-256 checksum. Verify the remote CI and release
workflow, downloaded checksum and installer version, then install that published
package on the owner's PC. Record publication and upgrade evidence after these
steps complete; a local build or an existing tag alone does not prove publication.

Verification completed on 2026-11-08: master and the annotated v0.4.2 tag were
published at source commit `c8e718f57ec6993aca2f8e1158357867fd9b06d3`.
The [release](https://github.com/daniele9233/will-it-run/releases/tag/v0.4.2)
contains `WillItRun-0.4.2-Setup-x64.exe` (33,812,106 bytes) and its checksum.
[Source CI](https://github.com/daniele9233/will-it-run/actions/runs/42518848038)
and the [Windows release build](https://github.com/daniele9233/will-it-run/actions/runs/42518849395)
both succeeded. The local complete project checks also passed.

Downloaded both assets and verified the installer against the checksum file and
GitHub's asset digest:
`3587d83412158c53d2000138ade4adfc21d4f0bb2f7831fa826cbf12302425e6`.
The published installer was applied successfully on the owner's PC. Desktop
ProductVersion and the frozen-core version both report 0.4.2; the installed
HTTP health endpoint returns `ok: true`, app `Will It Run`, version `0.4.2`.
All six Ref2VA and four RelayVSR verification markers remain valid, and test.mp4's
SHA-256 is unchanged. The ignored local updater now verifies and runs this
published installer instead of replacing the app with the older 0.4.1 payload.
Its CheckOnly and actual update paths both succeeded. The unversioned local
installer copy was also updated to the verified published package.

## 2026-11-11 - The video catalog becomes multi-reference and drops both Wan profiles

The owner asked for three changes together: MiniMax H3 Ref2VA must accept nine
reference images; the two Wan entries (Wan 2.2 I2V A14B Q6_K pair and Wan 2.1
FLF2V 720P Q4_K_M) must disappear from the app and from disk; and two
multi-reference replacements must take their place.

Ref2VA now sends `ref_images.ref_image_0..8` to the already-installed
`MiniMaxH3ReferenceToVideo` autogrow input. `VideoRequest.images` keeps the old
`image` field readable, and every reference still gets its own LoadImage node
and recipe entry. Uploads are capped by the profile's `max_images`.

The two Wan profiles, their catalog code, the FLF2V-only CLIP Vision dependency
and 32.9 GB of weights were removed. `fsutil hardlink list` found the ComfyUI
NTFS links as well; both names were unlinked. The shared UMT5 encoder and Wan
VAE were kept for the replacement, and the owner's separate D:\nsfh Wan setup
was not touched.

Replacement one is the owner's exact request: LTX-2.5 distilled INT8 with the
LiconStudio MSR IC-LoRA V2 and the pinned `ComfyUI-LTX2.5-MSR` plus
`ComfyUI-LTX-AssetGuide` nodes. The published LTX files resolve through the
non-gated `comfyicu/LTX-2.5` mirror because `Lightricks/LTX-2.5` is gated
(`gated=auto`), and the app must not demand an HF account. Images without an
explicit `at Ns` mention go through `inject_msr_references`, which places their
latents at negative temporal slots; `LTXVCropGuides` removes those slots before
decoding. The graph is single-stage, uses the published eight-step sigma list
and keeps the generated audio.

Replacement two needed a scope correction. ComfyUI (installed commit and
current master) has no Wan 2.2 VACE model class: `wan2.2_fun_vace_*` uses
48-channel latents and only `WAN21_Vace` exists, so the full 2.2 Fun VACE model
cannot be loaded natively, and the community node that handles it pulls in the
separate WanVideoWrapper stack. The truthful native replacement is Wan 2.1
VACE 14B with the pinned Tessiiiz multi-reference node, exposed as
"Wan 2.1 VACE · Multi-Ref"; its first image is the start frame and the others
are positioned reference frames, and `TrimVideoLatent` removes the reference
prefix before decoding. Calling it Wan 2.2 would claim a model the engine cannot
load. The 2.2 Fun VACE module route stays documented as future work.

Verification on 2026-11-11: nine references were uploaded through the real API
and a Ref2VA job completed in 57.5 s on the RTX 4080 SUPER 16 GB, publishing
1920 x 1080, 30 fps, 150 distinct frames and audio; the recipe kept all nine
ordered names. The Wan multi-reference graph was smoke-tested with the 1.3B
variant (two references, 512 x 288, 17 frames, 4 steps) and produced a valid
MP4 in about 9.7 s. All five LTX files matched their pinned SHA-256 values; the
setup verified all 40.9 GB and a two-reference, 25-frame, 8-step LTX job
produced a 512 x 288 MP4 in 36.7 s. The Wan 14B weights (34.7 GB) were not
downloaded in that session, so the 14B profile reports Ready only after the
owner's setup run completes; the app setup downloads and verifies it.

## 2026-11-17 - Two keyframe video models replace the three reference profiles

The owner makes FPV one-takes (piano sequenza) and first/last-frame transitions and
found that LTX-2.5 + MSR + AssetGuide, Wan 2.1 VACE Multi-Ref and MiniMax H3
Ref2VA-VSA failed most of the time. All three conditioned on pictures as
*references* (identity at negative times, positioned VACE frames, Ref2VA tags);
none pinned a picture to a frame of the output, and Ref2VA ran a 4-step Turbo LoRA
plus a 0.75 sparse-attention gate where the official templates use 20 full steps.
The owner asked to delete the three and install the two best models for the job.

Chosen: **MiniMax H3 FL2VA** (the family's first/last-frame variant, pruned INT8)
and **LTX-2.5 keyframes** (same distilled INT8 weights, native `LTXVAddGuide`,
official two-stage recipe with the x2 latent upscaler). Both accept 1 to 9 ordered
pictures with a time each: H3 puts the first and last on `MiniMaxH3ImageToVideo`
and pins the others with chained `MiniMaxH3AddGuide`; LTX pins all of them with
guide strengths 1.0 / 0.6 / 0.9. One generation therefore passes through every
picture without cuts or stitched clips. Both are native ComfyUI 0.44 nodes, so no
custom node is installed or pinned any more. Wan 2.2 Fun Camera/InP were rejected:
a camera trajectory or two ends, not several anchors, and an older generation.

H3 prompts are wrapped by the core in the official FL2VA/I2VA/L2VA layout from
MiniMax's prompt guide (alignment line plus the three fields), because the model
was trained on it and the owner should not have to write it. A prompt already in
that layout is left alone.

Weights shared with the new profiles were kept instead of being deleted and
downloaded again (LTX transformer, encoder and VAEs; H3 encoder and VAEs, moved
from `video/ref2va` to `video/minimaxh3` with their verification markers). New
downloads: FL2VA pruned INT8 (20.97 GB), FL2V Turbo 8-step v1.1 LoRA (1.96 GB; v1.2 does not fit the pruned model) and
the LTX x2 spatial upscaler (1.00 GB), each checked against the Hub's SHA-256.
Deleted: 33.5 GB of Ref2VA, VSA gate, Ref2VA Turbo, MSR LoRA and Wan VACE files and
the four custom nodes. Measured results are in docs/VIDEO_STUDIO.md.

## 2026-11-18 - Prompt collections, and sampling per kind of workflow

The owner wanted the prompts of the twenty Scroll Heroes videos inside the app, next to
their videos, so the work can be repeated. A collection is a folder of finished files
plus a `collection.json` (video prompt and settings, each keyframe picture with its
image prompt and how it was made), shown read-only on the Videos page with a button
that loads one entry into the generator. It is a folder and not a database table
because it is written once by whoever assembled it, carries its own MP4 and pictures,
and must survive the gallery being cleared; the app never writes to it. Every value in
the first collection comes from a record (generation rows, gallery recipes), not from
the plan, because the plan and the finished videos differed.

Qwen-Image 2.1 UC generates at CFG 1 but its edits ignore the instruction at CFG 1.
A model in `models.json` can now carry `kind_sampling` (`{"edit": {"cfg": 2.5}}`),
applied over `sampling` for that kind of workflow in the core and on the Images page.
It is data per model, not a rule per family, because SDXL checkpoints are tuned for
editing at their own CFG.

The generated `docs/map/api.md` passed its 15,000-character limit with the new routes;
it now becomes an index with one card per routes file (`api-<file>.md`) whenever the
single card would not fit, the same rule the package cards already follow.

## 2026-11-18 - Publish the keyframe video work as 0.4.3

The owner asked to push everything to GitHub, build the new version and commit. The
two keyframe video models, the keyframe editor, prompt collections, the Qwen-Image
edit CFG fix and the busy-engine tolerance are published together as v0.4.3 on
master, with an annotated tag and a GitHub release whose Windows workflow builds the
installer on a clean runner and attaches it with its SHA-256. Private inputs and
outputs stay out of the public repository: `reference-video-test/`, `test.mp4`,
generated pictures, `3dheropages/` and the local `.codex/` configuration, as well as
the Scroll Heroes files in `D:\render-work`. The published installer, not a local
build, is then verified and installed on the owner's PC.

Verification completed on 2026-11-18: master and the annotated v0.4.3 tag were
published at source commit `ef74ad4f2afc40521f0ceb5725f10b7ccc9184c7`. The
[release](https://github.com/daniele9233/will-it-run/releases/tag/v0.4.3) contains
`WillItRun-0.4.3-Setup-x64.exe` (34,019,115 bytes) and its checksum.
[Source CI](https://github.com/daniele9233/will-it-run/actions/runs/44260046497) and
the [Windows release build](https://github.com/daniele9233/will-it-run/actions/runs/44260077316)
both succeeded. The downloaded installer matches the checksum file and GitHub's asset
digest `5c91a3b7a1d5a8fdb86a66a6ea10511cf23d852367db024615135b6c49d3b446`. It was
applied on the owner's PC through the ignored local updater (now pointing at 0.4.3):
desktop ProductVersion and the frozen core report 0.4.3, and the installed HTTP health
endpoint returns `ok: true`, version `0.4.3`. Publishing from the agent is blocked by
a local Sixth Sense hook, so the owner sent the branch and the tag to GitHub.

## 2026-11-18 - Videos page lists become dropdowns; published as 0.4.4

The owner found the Videos page too long: every generated video was a full-width button
under the gallery player, and each prompt collection stacked its side list, a long
description and one large card per keyframe with its own text box. Lists that only
choose what to show are now dropdowns (gallery video, saved prompts, collection and
video of the collection), the collection description folds away, and the keyframes are
thumbnails with one picture and prompt shown at a time. Nothing is hidden for good:
every prompt and setting is one choice away. A gallery entry carries its date and
seconds because prompts written for one series often share their opening words. The
change is UI only and was released as 0.4.4 the same way as 0.4.3: release commit and
annotated tag sent by the owner, installer built by the Windows release workflow,
then verified and installed.

The 0.4.4 build stopped on the code-map index limit (see LESSONS) and attached no
installer. Offered the choice between moving the published 0.4.4 tag onto the fix and
a new version, the owner chose a new version: the same changes and the map fix are
released as 0.4.5, and the 0.4.4 notes say it was not built. Published tags are not
moved.

Verification completed on 2026-11-18: master and the annotated v0.4.5 tag were
published at source commit `74f73d7fce35056158cd7b15dd5e481cc43b16d7`. The
[release](https://github.com/daniele9233/will-it-run/releases/tag/v0.4.5) contains
`WillItRun-0.4.5-Setup-x64.exe` (34,021,011 bytes) and its checksum.
[Source CI](https://github.com/daniele9233/will-it-run/actions/runs/44337954049) and
the [Windows release build](https://github.com/daniele9233/will-it-run/actions/runs/44337980390)
both succeeded. The downloaded installer matches the checksum file and GitHub's asset
digest `090e5b15de1f91630bb3840501154e1a389201469587e21d551b609a3e677376`. It was
applied on the owner's PC through the ignored local updater (now pointing at 0.4.5):
desktop ProductVersion and the frozen core report 0.4.5, and the installed HTTP health
endpoint returns `ok: true`, version `0.4.5`.

## 2026-11-26 - 10Eros-Max v1.0 is a fourth video profile

The owner asked what separates the installed video models from `TenStrip/10Eros-Max`,
the official and Unsloth MiniMax H3 repositories and `Lakonik/pi-H3`, then asked for
10Eros-Max to be added. The other three were already covered: the Comfy-Org pruned
INT8 FL2VA is the same model as Unsloth's pruned FL2VA at Q8 size, and pi-H3 was
already a profile. 10Eros-Max is a community finetune of H3 (author's own description:
grafts from LTX 2.3, Wan 2.2 and Krea 2, Sulphur3 data) under the same H3 licence plus
the donors' licences, so the Videos page says it is unofficial.

Choices. Only `10Eros_Max_8stepTurbo_v1.0_hybrid-int8_HQ.safetensors` is offered: the
repository is full of betas the author calls corrupted or to be avoided, and v1.0 is
the one he points to for first/last-frame and multi-image input. It is pinned to repo
revision `875036a9…` with the size and SHA-256 from the Hub tree API. Its header uses
the same native format as the Comfy-Org file (`int8_tensorwise`, ConvRot, group 256;
edge blocks kept in BF16) and ComfyUI 0.46.2 detects H3 checkpoints by `adaln_t_table`,
which it has; it carries two extra tensors (`adaln_basis`, `adaln_mean`) that the
Comfy-Org file lacks, so loading is plausible but is not proven until a real run.
The Turbo is fused in, so there is no Turbo LoRA (and the v1.2 LoRA does not fit pruned
H3 anyway, see LESSONS) and no Turbo switch. The recipe is the author's starting point
for 8stepTurbo files: shift 12/3, 8 Euler/simple steps, CFG 1. The author's best setup
adds Fast v2 VSA sparsity and a two-pass upscale; neither is native, so the profile runs
dense, single pass, at 960 × 544. Text-to-Video was kept off until it was tried because the
card describes the file as mainly for image-conditioned input; the real run below turned it on.

The conditioning nodes shared by MiniMax H3 and 10Eros-Max moved into
`minimax_h3.add_conditioning` with the same node IDs; pi-H3 keeps its own copy.

Verified on 2026-11-26: the file was downloaded by the app's own downloader and verified (size and SHA-256), the
app reported the profile ready (every node class exists in ComfyUI 0.46.2, the two extra `adaln` tensors are
accepted), and real runs through the API worked: keyframes 72 s against 65 s for the stock Turbo on the same
pictures, and Text-to-Video 64 s with 73 distinct frames and audio (numbers and the comparison in VIDEO_STUDIO.md).
Euler/simple stays the sampler; the card's LCM/simple was not compared. Dense attention and a single pass at 960 ×
544 were used, as designed. One scene and one seed are not a ranking of the two models.

## 2026-11-26 - Inkling-2-Mini was tried and taken out again; what the run showed

The owner asked for Inkling, which is not a video model: it is an LLM family (Thinking Machines, Apache 2.0). Only
Inkling-2-Mini (26.4B total, 3.4B active, 128 experts with 8 per token, a looped 24-layer decoder, text and image in)
fits this PC; Small is 594B and the first Inkling 952B. LM Studio's llama.cpp 2.83.0 already contained `inkling2`,
`inkling2_loop` and the vision tower. Unsloth's UD-Q4_K_XL (17.6 GB plus the 0.6 GB projector) was downloaded and
verified (98.0% same-top-token against its UD-Q8_K_XL reference by Unsloth's table), and run through the app's
runtime. The owner then stopped the download of a second file (the UD-Q3_K_XL) and asked for everything downloaded
for Inkling and the code written for it to be removed; they will download it themselves. Nothing of Inkling is left
in `D:\Models` or in the code.

What the run showed, kept here because the next person to add a mixture-of-experts will meet the same thing:

- The app estimates a Hub model as mixture-of-experts only when its name says "-A3B" or its GGUF architecture
  contains "moe". `inkling2_loop` and "Inkling-2-Mini" say neither, so it was estimated as a dense 26B: 9 tok/s for
  the Q4_K_XL, 3 for the Q8_K_XL. The card says 8 of 128 experts and 5.4B parameters executed per token (the 12
  middle layers run three times), and the Hub does not carry that.
- Giving it those facts alone predicted 42 tok/s for the Q4_K_XL, and the real run did not agree. LM Studio loaded it in
  21 s and gave 7.2 tok/s with its own offload choice (9.7 GB on the card), 6.7 with `--gpu 0.75` and 10.5 with
  `--gpu max` (15.4 GB on the card, system RAM down to 0.7 GB available), with parallel 1 or 4 making no difference.
  The estimate assumed that only the routed experts of the part that does not fit in VRAM are read; the measurement
  says the whole spilled part is read for each token (spilled GB over DDR bandwidth gives 8 tok/s, inside the range).
  A model that fits the card does follow the active-expert roofline.
- Also measured: prompt processing about 210 tok/s (3,628 tokens in 17 s), time to first token 1.2-2.8 s, an image
  described correctly in Italian, a tool call returned in the OpenAI format. The model reasons before it answers, so
  a 300-token budget can end inside the reasoning with an empty answer, and LM Studio reports `tool_use: false` and
  `reasoning: false` for it although both work.

Not verified: the speed correction rests on one model and three measurements on one machine; the Q3_K_XL (13.6 GB),
which should sit almost entirely on the card, was never run, and neither were the Q8 or any other mixture-of-experts.
The code was reverted exactly to its state before: `catalog/declared.py` and the change to `fit/speed.py` no longer
exist, so Inkling is estimated as dense again until someone redoes them with the facts above.

## 2026-11-26 - Publish pi-H3 and 10Eros-Max as 0.4.7

The owner asked for everything to be committed and pushed, the documentation updated, a new version tagged and the
installer put on this PC, without further questions. The first plan was 0.4.6 and it was wrong: GitHub already
held the tag and release v0.4.6 (2026-11-22, commit `53329a7`, Text-to-Video), which the local clone had not
fetched. The work was replayed on top of that commit, the duplicate Text-to-Video changes dropped out as already
upstream, and the next version is 0.4.7: its manifests and `RELEASE_NOTES_0.4.7.md`; `RELEASE_NOTES_0.4.6.md` is
back to what was published. Only source, data, tests and documents are committed. Left out on purpose, because the
repository is public and `AGENTS.md` forbids committing generated pictures: `3dheropages/`, `hero-scroll-16/`,
`REF/`, `stile-2D-Pixar/`, `reference-video-test/`, `test.mp4`, a loose PNG in the root, `.codex/` and the pytest
leftovers under `backend/SotwareKikko.shotst3af32ep/`. They stay untracked on the owner's disk.

Verification completed on 2026-11-26, locally: the release commit `583615c` and the annotated tag `v0.4.7` exist in
the owner's clone and were **not** sent to GitHub, because a hook of the owner's Sixth Sense plugin refuses every
push command and the instruction to push was not allowed to override it; sending the commits and the tag, and
publishing the GitHub release, are left for the owner to run. The complete checks (`scripts/check.py --all`: ruff,
import contracts, the whole test suite, tsc, eslint, vitest, Italian catalog) passed on that tree. The installer was
built on this PC from that commit with `scripts\build.ps1 -SkipTests` in 3 minutes (`dist\WillItRun-Setup-x64.exe`,
43,510,896 bytes, SHA-256 `dace1f42b6f22dde5812b48a759d57afd8b524a273bdda66624dadf408b4fae8`; the GitHub build will
give a different file and checksum). It was installed over 0.4.5 with `/S` after copying the old core to
`willitrun-core.backup-before-0.4.7`: the uninstall entry, `WillItRun.exe` and the frozen core report 0.4.7, the
installed core's health endpoint returns `ok: true` and version 0.4.7, and the same installed core, started aside
with a test token and a scratch data folder, lists four video models (MiniMax H3 FL2VA, pi-H3 DWD, 10Eros-Max,
LTX-2.5) with verified weights and Text-to-Video on every one. The window of the app itself was not looked at.

## 2026-11-27 - LTX 2.5 Layout to Render is a fifth video profile, not a mode of the keyframe one

The owner asked for the LTX-2.5 22B IC-LoRA Layout to Render model, to turn Blender scenes into video. It is video to
video (a grey layout clip plus a Look Still), so it has its own profile `ltx25-layout-to-render`
(`imagegen/ltx25_layout.py`), input mode `layout`, and none of the keyframe profile's options (no Full HD finishing, no
negative prompt, no Turbo, no slow motion): the output follows the layout's timing and is silent. Every base file is
the LTX-2.5 one already installed, in the same folder; only the 1.31 GB adapter is new.

- The adapter's repository is gated. The setup uses the owner's own Hugging Face login, sends it only to huggingface.co,
  and reads the file's SHA-256 from the Hub API for the pinned revision at download time (the API masks it, with
  asterisks, for an account that was not granted access, which is also how the app tells "not granted" from "wrong
  hash"). The manifest holds a null hash and `gated: true`; a gated asset is never trusted without that check.
- One tiny ComfyUI node ships with the app (`data/comfy_nodes/WillItRun-LTX`) instead of installing Lightricks'
  ComfyUI-LTXVideo, which needs five Python packages the engine's environment lacks (including OpenImageIO). It differs
  from the core `LTXVAddGuide` in one thing: a negative frame index is a RoPE position before the clip (the Look Still at
  -1), not "counted from the end". The setup copies it and compares it byte for byte.
- The layout is measured with ffprobe when it is uploaded (`POST /api/videos/layout`) and the generator refuses one it
  has not measured: wrong frame rate, fewer frames than asked, a size that would stretch it. Sizes up to 1920 are allowed
  for this profile only (`VideoProfile.max_side`), the model card's 1920 x 1088.
- The first graph was written from the model card because the official workflow JSON is gated too. It was wrong in two
  places (Look Still pasted in frame 0 instead of the RoPE -1 guide; a joint audio latent) and was corrected the day
  access was granted; the docs say so. Verified: 33, 73 and 97 frames really generated and measured (see
  `docs/VIDEO_STUDIO.md`). Not committed; the installed app has none of this until it is rebuilt.

## 2026-12-05 - Prepare photographic guides inside the Layout to Render job

The same cancellable video job exports a selected Blender scene when needed,
extracts exact frames from the layout, edits them through an installed Qwen-Image
workflow, then runs LTX with those guides. Later edits get the first photograph
as a style reference and their own layout frame as the spatial reference. Keep
the camera's 24 FPS timing and record the actual image model, input files and
anchor indices with the video. Keep the existing manual guides available.

## 2026-12-06 - Persistent Strata worker and hardened Blender MCP for Qwen4 chat

`StrataChat` (`backend/src/agentfit/strata.py`, `strata_worker.py`) runs one persistent
`strata_worker.py --serve` process that loads the Qwen4 tokenizer once and keeps one
resident `strata-q4-lite.exe --serve` engine alive across consecutive chat turns and tool
rounds. Requests remain strictly serialized under `StrataChat._gpu`. Startup uses
`--kv int8` (avoiding `strata-q4-lite` 0.1.75.1's `q4_0` illegal memory access when
elastic KV grows during decode), passes `--ram-reserve-mib` (20% of physical RAM), and
falls back through a higher reserve and `--ram-budget-mib 128` if WDDM pinned-memory
allocation fails before `READY`. Fatal CUDA `ERR` responses tear down the resident engine
immediately so retries start clean instead of hitting `Broken pipe`. When vision weights
are installed, `--vision <file> --vision-device cpu` is attached at startup (0 MiB VRAM
reserved) so text and image turns share the same resident process. Mid-generation
cancellation sends `STOP` to the live engine without discarding it; idle timeout (default
10 minutes), LM Studio model swaps (`ModelManager._swap`), FastAPI lifespan shutdown,
`atexit`, and Windows Job Objects (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`) guarantee clean
VRAM/RAM release even on hard process termination.

`blender_mcp.py` stays on the in-process MCP SDK `MCPServer`/`Client` transport with
automatic lifecycle management, exposes detected Blender version and readiness through
`GET /api/chats/blender`, propagates real `BlenderError` messages via `MCPToolError`,
strips accidental outer Markdown code fences before `compile()`, retries atomic
`Scene.blend` replacement briefly on Windows file locks, and returns a structured post-save
scene summary alongside `blender_scene_info`. `chat.py` restates the active turn at the end
of multi-turn history so follow-up Blender edits consistently inspect and modify `Scene.blend`.

## 2026-12-07 - Reuse the chat workspace for memory and skill discovery

A chat without a selected project now opens the Brain keyed to its persistent workspace.
Chats using a selected project continue to share that project's Brain. Explicit notes are
written as user entries directly by the app. A successful Blender save enters the recorder
through verified tool metadata.

The chat discovers workspace `SKILL.md` files in conventional skill locations and ordinary
cloned packs. It uses guide names and paths to match the current request, injects a bounded
amount of guide text, and refreshes the guides after tools that can install or modify them.
Linked documents remain available through existing file tools and tool permission rules.

## 2026-12-07 - Chat replies, visual attachments and selected ECC guides

Chat renders the model's Markdown as the main reply, with fenced code copyable and
diagnostic tool activity collapsed. The composer accepts dropped photos and videos
with Qwen4 Vision. WebView2 decodes a video locally into a sheet of six timestamped
frames sent through the existing vision input. The original video and audio are not
part of the model request.

The ECC picker uses the upstream skills catalog and profiles. Install reads guides and
text references from a pinned Git revision into the local app data. Selected guides
are available to a chat through its system context and read-only file tools. Agents and
commands are applied as guidance in Will It Run's existing runtime. The upstream hook
runner, MCP configurations and installers stay outside that runtime.

## 2026-12-08 - qwen4_fast as a second local chat engine

`qwen4_fast.py` adds the native C++/CUDA `qwen4_fast_iq` engine as a local Chat
model next to Strata. The weights and the source checkout live outside the
repository, by default under `D:/Models/qwen4_fast`; the path can be moved with
`WILLITRUN_QWEN4_FAST_DIR`. The service starts the checkout's
`tools/serve.py` on a free loopback port, waits for `/health`, and talks to its
OpenAI-compatible `/v1/chat/completions` route with streaming enabled.

The model is listed first in `AppServices.chat_models()` (Chat and the Arena),
but it is deliberately not added to `installed_models()`: the Models page and
its LM Studio cards stay LM Studio-only, exactly as they are for Strata. The
context is fixed at 16K with INT8 KV, because the 15.0 GB IQ3_XXS trunk plus
the 11.5 GB PLE table leaves no room for a larger window on a 16 GB card. Chat
slots use `KEEP_LOADED` so the engine stays warm between turns; an idle timer
(default 10 minutes) and the FastAPI lifespan, the CLI parent watch and
`atexit` release it. `ModelManager` treats it like Strata when measuring VRAM
for an LM Studio swap and when a run ends.

The engine has no per-request cancel endpoint. A Stop or a broken stream
therefore unloads the server process tree; the next turn cold-starts the engine
instead of leaving it generating into a closed socket. The trade-off is a
slower next answer after Stop, not a wrong one.

The Windows/sm_89 build also needed a local engine patch: the 64-token MoE
prefill tile (`k_moe_gu_silu_q8_pf`) reads out of bounds for any prefill batch
above 16 tokens, so the 16 GB tier now uses `pf_chunk = 16` and `d_out_ids` is
sized for `max(pf_chunk, max_verify_T)`. Decode is measured at 187 tok/s on
prose, 329 on code and 396 on JSON; prefill is about 850–1,010 tok/s. The
README's full-prefill speed needs an upstream kernel fix, not a configuration
change.

## 2026-12-08 - Chat at 128K, Blender for every local model, spend per prompt

A chat now opens at **128K** tokens (`chat.DEFAULT_CONTEXT`) instead of 8K, automatic or 512K for
Strata. The selector still offers 16K to 512K when the model and this PC allow them. Strata's
advertised maximum is capped by `strata.safe_context()` from the usable VRAM: 128K up to 18 GB,
256K up to 28 GB, 512K above. On a 16 GB RTX 4080 SUPER a 512K Strata turn filled the driver's
shared memory and raised a Windows LiveKernelEvent 141 / bugcheck 9F; the PC rebooted and the run
was left "Interrupted when Will It Run closed." A larger request is clamped in `chat.definition`
and rejected by the API with a reason. The gateway also catches a native engine that refuses to
stop, so a chat with another model cannot be taken down by the previous engine.

Blender MCP is offered to **every local model**, not only Qwen4 Strata: the server no longer
rejects `blender: true` for other keys. The per-pass visual review (`blender_preset`) still needs
Qwen4 Vision, because it feeds rendered previews back to the model.

`ChatService.get()` returns a `stats` object per turn: model key, input/output tokens, wall time,
generation seconds, average tokens per second and the cost. Local models report exactly `$0.00`;
cloud models report an estimate from `cloud/pricing.py` and the interface marks it with `≈`. The
context panel shows the current/last tokens per second in red, and every turn ends with average
speed, time taken and money spent.

Tool calls are shown the way a coding agent shows them: a short title (`Write file`, `Run Python`),
the path or command, and the line count, never the raw arguments. `write_file`/`edit_file` open a
diff; a script and the changes sit behind "Show changes"/"Show the script". The same applies to
the approval card, which no longer prints a file's whole text as JSON. The PROMPT still asks the
model not to narrate tool names or paste file contents into the reply.

## 2026-12-08 - Qwen4 Fast at 128K and one native engine at a time

`qwen4_fast` now advertises and uses **128K** (`CONTEXT = 131072`), with the selector offering
32K, 64K and 128K (Qwen4 Fast, Strata) or whatever the model supports. On the 16 GB RTX 4080
SUPER the engine keeps 93.7% of the experts in VRAM and 0.71 GB in pinned RAM, uses 15.79/15.99
GiB and leaves 0.20 GiB free; a probe generated a correct answer at `max_seq=131072`. A smaller
window chosen for a turn is honoured: the engine is restarted only when the running window is
smaller than the new request.

The native engine binary has to be rebuilt after `qwen4-fast-sm89-prefill.patch`: the 15:28 build
still had `pf_chunk=512` and `k_moe_gu_silu_q8_pf` crashed with an illegal memory access on a
long prefill, which Windows reported as a driver watchdog / Kernel-Power 41 reboot. The rebuilt
binary prints `pf_chunk=16`; the same long prompt now completes.

The gateway also keeps **one model on the card**. Before `strata` or `qwen4_fast` starts, every
LM Studio model and the other native engine are unloaded (`ModelManager._stop_native` and
`_free_card_for_native`). Previously these two branches bypassed `_swap`, so a chat with another
local model could load a second 11-25 GB engine beside the first one: that was the reboot when a
chat was stopped and another model was asked. A stopped Strata turn also left the model reasoning
for 16K tokens without an answer; at 128K Strata now gets up to 32K output tokens.

Live speed for a turn that only calls tools: Qwen4 Fast used to stream no text and report
"Non misurato" while it produced tool-call JSON. The engine now reports those chunks as token
counts (`LiveText` kind `tokens`), Strata sends an empty delta per tool-call token, and the
interface falls back to chunks since the first event when the runtime leaves the speed empty.
A script tool now shows its line count and the first line that says what it does (imports are
skipped), and identical repeated calls collapse into one card with "× N" instead of twelve
identical "Esegui Python" rows.

## 2026-12-11 - Native Inkling 2 Mini and per-model chat context

Inkling 2 Mini IQ3_S appears in Chat when the complete local GGUF and compatible
`llama-server.exe` are present. The optional BF16 projector enables image attachments
and visual Blender review. The engine uses the existing chat workflow for project
memory, tool approvals and Blender MCP. The gateway stops other GPU models before
starting Inkling and reuses the process while its context is unchanged.

`WILLITRUN_INKLING_SERVER` and `WILLITRUN_INKLING_MODEL_DIR` allow moving the
engine and weights independently. The integration also finds the tested local
paths from the Blender trials without another download.

Model Settings starts at 128K. The old 8K default migrates on read and an explicit
choice made after migration is preserved. Chat allows a context override for each
model, bounded by the reported model or provider limit. With cloud models this is
an input budget applied by the app. A local engine may grant a smaller window based
on available memory. ECC's Italian catalog localizes the picker while guide IDs
and the files used by the agent follow their pinned upstream revision.
