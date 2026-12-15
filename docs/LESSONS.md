# Lessons

## 2026-12-15 - The design runner needs `design.html_from_reply`

The HTML tasks in `benchmark/runner.py` call `design_runner.html_from_reply(answer)`, but
`design.py` only imported helpers from `exec.py` and never exposed `html_from_reply`; every
design HTML task ended in `AttributeError` during the first real Benchmark session. Keep a
thin wrapper on `design.py` (ruff treats a plain re-export as an unused import) and a test
that calls `design.html_from_reply` directly.

## 2026-12-15 - A new migration and new route files touch tests outside the feature

The Benchmark suite added `0007_benchmark_suite.sql` and `api/benchmark_routes.py`, so the
full suite failed in two places that look unrelated: `tests/test_core.py` pins
`schema_version() == 6` and the expected table names, and `test_context_map.py` compares the
routes the app serves with the routes `scripts/build_context.py` reads. Add the new tables and
bump the pinned schema version whenever a migration is added.

`build_context.py` only sees files git knows (`git ls-files --cached`). An untracked new module
is invisible to the map and to the route test, which then reports every route in that file as
"served but not in the map". Stage new files (or mark them intent-to-add) before running
`python scripts/build_context.py` or `scripts/check.py`; after the commit they are tracked and
CI sees them.

## 2026-12-15 — LM Studio/Bionic stops indexing over 7000 entries

Adding Strata's second Python control environment (3,541 files) under
`D:\Models\Qwen4-Strata-512K` made `D:\Models` contain 10,376 files. Bionic's
model indexer reported "Directory contains too many files (more than 7000) to
index." It then showed only its bundled Nomic embedding model, so Qwen3.8 MTP
and Aggressive disappeared from the Will It Run picker although their GGUF
files were still on disk. Moving the old Strata pair out left 6,476 files and
722 directories in the folder, and the indexer still refused it, so budget the
whole tree rather than only the GGUF files. Keep native engines and their
Python environments outside LM Studio's models folder; Will It Run looks for
Strata's runtime in the sibling `Models-Runtime` folder. After moving them,
restart Bionic; the picker updates from `lms ls`, not from the model files.

## 2026-12-15 — A worktree build can freeze the original checkout

Worktrees share `backend/.venv`, whose editable `agentfit` install still points at
the original checkout (`D:\SotwareKikko\backend\src`). Running `scripts/build.ps1`
from another worktree can therefore freeze the old package even though the
worktree's `pyproject.toml` has the new version; the smoke test prints the old
version. Set `PYTHONPATH` to the worktree's `backend/src` for the build and check
that the frozen core reports the worktree version before installing it.

## llama.cpp b13145 on a copied runtime can silently run on the CPU

The copied `D:\Models\llama.cpp\runtime-b13145` folder does not contain the
CUDA runtime DLLs. `llama-server.exe` starts and answers normally, but inference
runs on the CPU at about 12 tok/s instead of about 125–150 tok/s on the RTX
4080 SUPER. Copy `cublas64_12.dll`, `cublasLt64_12.dll` and `cudart64_12.dll`
from `runtime-b12977` into the b13145 folder, or put that runtime on `PATH` for
the child process. The engine log also lacks the CUDA initialization lines in
that case.

## Native H3 LiteCa must use eager allocation for cache steps

Skipping the regular H3 transformer blocks changes ComfyUI's allocation trace.
On ComfyUI 0.46.2, the first skip with the allocation compiler active aborted the
process. The LiteCa sampler temporarily disables that compiler for its own
prompt and restores it when sampling exits. Dynamic VRAM offload stays active.

## 2026-11-08 - Removing a media feature also requires updating local updaters

Removing the Voice UI and service left a local updater calling prepare-voice
before replacing the application. That gate could reinstall an explicitly
removed model or block an unrelated app update. Inspect ignored distribution
scripts as well as tracked code, remove the obsolete setup gate, and verify
model deletion and application publication independently. Existing historical
decisions do not prove that a requested cleanup or release happened.

Things that went wrong once and cost time, with the cause and the rule that prevents them. One `##` section is one lesson. Read the ones that touch the area you are about to change.

Every section is also copied into the project memory (`willitrun memory import-docs`), so `willitrun memory recall "<error or topic>"` finds it by words. Add a lesson when a fix was not obvious or a mistake is easy to repeat: a new `##` section at the end, with what happened, why, and the rule. Decisions (why something is the way it is) go in DECISIONS.md.

## Civitai answers 401 without a personal token
*Found 2026-10-27, in `backend/src/agentfit/imagegen`.* Models listed from Civitai could not be downloaded: its API refuses a download that carries no token. The catalog keeps those entries flagged `needs_token`, the page says "Needs your Civitai token" and refuses before queueing, instead of failing halfway. The owner does not want to use Civitai at all: add models from Hugging Face files that need no token, verify the URL, size and checksum, and never ask for or look for a token.

## Qwen-Image 2.1 needs the leejet branch of ComfyUI-GGUF
*Found 2026-10-27.* With city96's ComfyUI-GGUF the Qwen-Image 2.1 files fail to load with "Unknown model architecture". The component in `imagegen/data/components.json` installs `https://github.com/leejet/ComfyUI-GGUF` and `tests/test_imagegen.py` asserts it. Restart ComfyUI after installing a custom node. The flow the owner confirmed in ComfyUI is `imagegen/data/workflows/qwen_image_txt2img.json`: keep its defaults.

## Pony V6 draws an illustration from a sentence
*Found 2026-10-27.* Asked with a descriptive sentence it drew an illustration; asked with photographic tags (`photo (medium), realistic, real life, 1girl, solo, ...`) it made a photograph. Its entry carries a photographic negative prompt and its own workflow, `pony_txt2img`. Test a new model by looking at its picture, not by reading its model card.

## A model-written `<script>` must never reach an exported page
*Arena exports, `arena/export.py` and `arena/answers.py`.* The HTML reports contain no `<script` and no external address, and an answer that contains `<script>` is shown escaped (`&lt;script&gt;`). `tests/test_arena_api.py` checks both. A report is opened by a person with a browser; the text in it was written by a model.

## The Windows console is cp1252
A Python script that prints a character outside that code page (a star, an arrow, a dash) dies with `UnicodeEncodeError` when its output goes to a pipe or a console. Run scripts with `python -X utf8` (or `PYTHONUTF8=1`); the hook scripts switch their own output to UTF-8 and CI runs the scripts with `-X utf8`. The same applies to reading: open text files with an explicit `encoding`. The `willitrun memory` commands switch their own output to UTF-8 (`memory_output` in `cli.py`); before that, `memory recall` crashed on a cp1252 pipe when an entry held an arrow or a star.

## The code graph does not see calls made through an attribute
`codegraph callers BrainService.add` lists one caller; a text search finds ten, most of them written `memory.service.add(...)` or `self.service.add(...)`. Use the graph to find where to look, then confirm "these are all the callers" with `grep -rn "\.add(" backend/src` before changing a signature. Found by a fresh agent in the 2026-10-27 test (AGENT_CONTEXT.md, "Measured").

## A link with a `download` attribute does nothing inside the desktop window
The Images page saved pictures with `<a href="..." download>`. In the Tauri window (WebView2) the picture lives on another origin (the core on 127.0.0.1) and the attribute is ignored, so the button looked dead. Save through the window's Save dialog and a route that writes the file (`lib/imageSave.ts`, `POST /api/images/gallery/{id}/save`), the way the Arena saves its reports, and fall back to a fetched blob only in a plain browser.

## A text file that does not end with a newline glues the next appended line to it
`desktop/src/locales/it.txt` has Windows line endings and no newline after its last line; `cat >> it.txt` joined the first new pair to the last old one and the catalog check reported one string missing. Look at the end of a file (`tail -c 100 file | od -c`) before appending, and keep one kind of line ending in it.

## Some source files begin with a byte order mark
`backend/src/agentfit/api/server.py` is one. Text read as plain UTF-8 starts with U+FEFF and `ast.parse` fails with "invalid non-printable character U+FEFF". Read source with `encoding="utf-8-sig"` (the map generator and the hooks do).

## Do not write code through a shell heredoc full of escapes
*This session's mistake, twice.* A `python - <<'EOF'` that patches a file with `\n` escapes turned them into real line breaks and corrupted `brain/service.py`; the fix was `git checkout -- <file>` and writing the change with the editor tools. Create and edit files with the file tools (Write, Edit), not with a command that rewrites text inside a quoted string. Heredocs are fine for short read-only probes.

## Run ruff from `backend/`
Ruff's `src = ["src", "tests"]` is relative to where it is started. From the repository root it does not find `agentfit`, treats it as a third-party package and reports I001 (import order) on every file. CI and `scripts/check.py` run it from `backend/` (`ruff check src tests ../scripts`). Run `lint-imports` there as well.

## A `# noqa` for a rule that is not enabled is itself an error
With `RUF` selected in `backend/pyproject.toml`, `# noqa: A002` (or ANN201, E402 after a `sys.path` change) is reported as RUF100 because those rules are not on. Add a `noqa` only for a rule that is selected. The Arena's exceptions are already in `[tool.ruff.lint.per-file-ignores]` (RUF001 in the question bank and the export, which must say × and − as a reader sees them).

## The map lists what git has: stage a new file before expecting it in `docs/map/`
`scripts/build_context.py` reads the files that git tracks or has staged, so a scratch file nobody added cannot make the map differ from CI's. A brand new module is missing from the map until `git add <file>` (or `git add -N <file>`), then `python scripts/build_context.py`. The pre-commit hook does this for a commit.

## Routes must be written where the map and its test can read them
`docs/map/api.md` and `tests/test_context_map.py` read `@app.get("/api/...")` decorators in `backend/src/agentfit/api/`. A route added through a router, a computed path or `add_api_route` is served but absent from the map, and the test names the difference. Write the decorator directly, or teach `load_routes` in `scripts/build_context.py` the new form.

## The REST call that loads a model has no GPU offload and no idle timeout
*LM_STUDIO.md.* To load with a GPU ratio the app runs `lms load --gpu <ratio>`; workflow loads that need an idle timeout go through `lms load <key> -c <context> --ttl <seconds> -y` when the CLI is installed, and through REST without a timeout when it is not. Check for the CLI before assuming either.

## The MCP SDK renamed its server class
`mcp` 2.x moved `FastMCP` to `mcp.server.mcpserver.MCPServer`, and a tool object has `input_schema` instead of `inputSchema`. `brain/mcp_server.py` imports whichever exists and the tests only use `list_tools()` and `call_tool()`. When the package is upgraded, run `tests/test_project_memory.py` first.

## A fix made by a shell command is invisible to the session ledger
The ledger reads the file edits a session made through Edit and Write. A fix applied with `sed` or `python -c` leaves a failed check with no edit between the failure and the pass, so the error is recorded without a solution. Prefer the editor tools for changes to the project.

## Development screenshots are never committed
`.shots/` holds screenshots taken while testing, and they can show generated pictures. The GitHub repository is public. It is in `.gitignore`: keep it there, and do not add generated pictures to the repository.

## Two import cycles exist; do not add a third
`teams` and `workflows` import each other (a team is built from workflow definitions, a workflow store seeds the team templates), and so do `lmstudio` and `runtime`. `backend/.importlinter` leaves them alone on purpose. A new cycle between packages means the new code belongs somewhere else, usually lower: pass the thing in as an argument or put the shared part in a module both can import.

## A shell can have no `cargo` on PATH, and the release found out last
*Found 2026-10-27, publishing 0.2.0.* `scripts/release.ps1` passed lint, the tests and the frozen core, then stopped in the Tauri step with "failed to run 'cargo metadata' ... program not found". The Terminal panel's shell had no Rust folder on PATH: on this PC `~\.cargo\bin` does not exist, the compiler lives in `~\.rustup\toolchains\stable-x86_64-pc-windows-msvc\bin`, and the user PATH holds a broken entry made of PowerShell text. The release had already written the version into six files, so the tree stayed modified and the next run refused to start. `build.ps1` now looks for cargo at its start (PATH, `CARGO_HOME`, `~\.cargo\bin`, the rustup toolchains with stable first), for that run only, and stops there with a clear message when it is nowhere. If a release stops after the bump, restore the version files with `git checkout --` before running it again (`docs/RELEASING.md`).


## A cloud key can be saved with no model list, and nothing says so
*Found 2026-10-27, in `backend/src/agentfit/cloud/service.py`.* The owner saved a DeepSeek key on 14 October and DeepSeek never appeared in the Chat picker: the list of models is asked for once, right after the key is saved, and kept only on success. When that one call failed, the error went to the Settings row (gone when the page was left), nothing was logged, and nobody asked again, so the key stayed "present" with no models. `CloudService.load_missing()` now asks for the list of every provider that has a key and none (at most once a minute each), `models()` remembers and logs why it failed, and `status()["error"]` carries it to Settings and to the greyed entry of every model picker. The rule: a step that fills a cache must say why it could not, and something must try again.

## Removing a node that React owns makes the page throw
*Found 2026-10-27, capturing brioni.com (`clone/capture.mjs`).* Cookie banners and the newsletter dialog were removed with `element.remove()`; a few seconds later the site showed "Qualcosa è andato storto" and the capture was of its error page (362 elements instead of 1,300). The dialog belonged to React, which found its node gone. Pop-ups are hidden with an attribute and a rule (`[data-wir-hidden] { display: none !important }`, in a constructed style sheet so the page's head is not touched) and skipped when the page is frozen. They also come on timers: brioni.com's dialog appears about four seconds after the first scroll, so the sweep runs three times.

## A web component's shadow DOM is not in `outerHTML`
*Found 2026-10-27, brioni.com's carousels.* A frozen page showed its Swiper sections as empty boxes (sections 5, 7 and 9, a quarter of the page's height, scored 0 to 20%). `swiper-container` and `swiper-slide` keep their layout in shadow roots. The capture flattens them: the shadow styles are rewritten (`:host` to a class on the host, `::slotted` to a descendant) and each `<slot>` is replaced, where it stands in the shadow tree, by what the page put in the host. A `<slot>` first dropped as an unknown tag, found by the section's score, not by reading code.

## A site sends a phone other markup, not only other CSS
*Found 2026-10-27, brioni.com on a phone.* One copy at desktop width scored 99.9% at 1440 and 48% at 390: the header has other markup (a menu button, no map pin) and the hero another picture, chosen by script. The sections are frozen at both widths; a section whose phone markup differs has both, shown by a media query. After that: 99.8% at 390.

## The kit's skill does not fit a local model's room
*Found 2026-10-25, brioni.com, a 27B Cloner.* 776 tool calls in 2 h 39 min, 39 files written, no component, 310 trims of the conversation, 194 swaps between the model and its vision model. The room left for one answer is what the context has left after the prompt (`output_budget`, at least 1,024 tokens, thinking included): with the skill's 12K tokens and a full history, a `write_file` was cut off in the middle ("this call was cut off before its arguments were complete") and a thinking model used its turn thinking. A larger prompt cannot be made to fit a smaller model by adding guards: the work was redesigned (CLONE.md, "Why the exact copy exists"). Read a skill when it is needed, never all at the start.

## TypeScript rejects a faithful copy
*Found 2026-10-27, building the first generated project.* A copy keeps `tabindex="0"`, which React's types want as a number, `part="wrapper"` on a div, custom properties in a style, web components with no type. Converting each case is a list that never ends and changes nothing in the browser. The generated files start with `// @ts-nocheck` (said in their first line and in the README), and `npm run build` still checks everything else.

## A rewrite by a model is kept only if a number says it is better
*Rule, 2026-10-27 (`clone/picture.py`).* A region rewritten from its score can score lower. `refine` saves the code it replaces; the next `measure` compares the score over the regions the model wrote, and puts the old code back (and builds again) when it fell. The same for motion: it is measured when its intro is over, and removed if the page at rest lost more than 3 points. Check what a model did with a measure; do not ask the model whether it is better.

## A page with no doctype is drawn in quirks mode, and Next.js always writes one
*Found 2026-10-27, copying news.ycombinator.com.* The copy measured 78.7%: the phone width was fine in the markup (identical to the byte, apart from the addresses) and in the style rules, yet a row of the list was 60 px tall instead of 56, and everything after it 4 px lower, which the block-by-block structural comparison punishes hard. Hacker News has no `<!DOCTYPE>`, so the browser draws it in quirks mode, and Next.js writes `<!DOCTYPE html>` on every page. The capture records `document.compatMode`; a page in `BackCompat` is served from a document without a doctype (`public/clone/page.html`, with a `beforeFiles` rewrite of `/`). 100.0% after. When two pages with the same markup and rules measure differently, compare the rendering mode before the markup.

## A new check's label and description must be in the core's Italian catalog, and `check.py` does not run that test
*Found 2026-10-27, adding the steps of the exact copy.* `tests/test_i18n.py::test_text_translated_through_a_variable_is_in_the_catalog` fails when a registered `CheckSpec` (even one with `listed=False`) has a label or description that is not in `backend/src/agentfit/locales/it.py`, and the plan of `scripts/check.py` ("the tests that import what you changed") did not include it: it passed while the whole suite failed. After adding a check, a template or a workflow, run `python -m pytest -q` in `backend/` once, not only the selected files.

## A feature described in the UI, the docs and the release notes had no caller
*Found 2026-10-28, in `backend/src/agentfit/clone/picture.py`.* The skills card, `docs/CLONE.md`, `docs/DECISIONS.md` and the notes of v0.3.0 said that the model reads the skills with `read_file` and sees a line of each in its prompt. `prompt_catalog` and the `skills_prompt` that used it were written and tested, but nothing called them, and the steps of a build from a picture are single model calls with no `read_file`: the skills were copied into the project and no model ever saw one. A test of the function passes whatever its callers do. Before writing that a thing is used by a run, ask who calls it (`codegraph callers <name>`, then a text search for the attribute calls the graph misses); a function with no caller outside tests is not part of the feature. The rule for what a skill may be asked to do is in DECISIONS.md, "Skills are fetched at a pinned commit and a step is given only the sentences it needs".

## A test that failed only in CI: an unpinned plugin changed what a subprocess prints
*Found 2026-10-28, in the CI run of v0.3.1.* `test_a_test_report_says_what_the_suite_said_not_what_the_agent_concluded` passed here and failed on GitHub. CI installs the newest pytest-asyncio (1.4.1 that day, 1.4.0 here), which warns on stderr when a project sets no `asyncio_default_fixture_loop_scope`. The `run_tests` tool puts stderr after stdout, and the evidence of a test report quoted the last line of the whole output, the warning, instead of the suite's "1 passed". Running the test with `PYTHONWARNINGS=default` in `backend/` reproduces it here (the warning stays hidden otherwise; why CI shows it by default was not found). The evidence now comes from the suite's own lines (`checks.suite_closing_line`) and `pyproject.toml` sets the option. When a test fails only in CI, compare the versions of its "Install" step with `importlib.metadata` here before reading the test.


## A word found in a bundle is not a library
*Found 2026-10-28, reading the scripts of live sites (`clone/dna_signatures.json`).* The first signature for Rapier matched the text `rapier` and fired on `browserapierrors`; a bare word such as `paper`, `gsap` or `bodymovin` appears in minified code, in an id and in a string. A signature is a plain regular expression that needs a shape only the library has (a global it defines, a unique call, an import path), and each hit carries the label of the script that matched. A Webflow signature for Lottie (`Webflow.require("lottie")`) fired on the runtime's hook and not on any Lottie on the page: it bent the DNA to the hand measurement, so it was removed. The scroll-snap regex also matched `scroll-snap-type: none`, which is the opposite of snap. Check a signature against a page that does not use the library, not only against one that does.

## Adding a pack to `PACKS` changes what every picture build fetches and copies
*Found 2026-10-28, adding the design packs.* `install()` and `copy_into()` work on "the packs" when no id is given. Three more packs, 86 MB of download among them, would have been fetched by every build from a picture. The packs have a `purpose` and the old calls take only `picture`; the design ones are asked for by id. Before adding to a list that code walks, find what walks it.

## A name that already exists in a package is found by listing the folder before the plan is written
*Found 2026-10-28, planning the master prompts.* `clone/prompts.py` already held the prompt of the kit agent, and the plan had named its new module the same. The library is `clone/library.py`. `ls` the package first.

## A path past 260 characters fails on Windows, and the copy of a skill reaches it
*Found 2026-10-28 (`clone/skills.py`).* A skill folder copied to `<project>\.claude\skills\<name>\reference\...` can pass 260 characters in a deep project. The copy of that skill fails with an OSError; what was written of it is removed, the others go on, and the failure comes back in `failed`. Only simulated in a test, not reproduced on a real long path.

## The editor tool turns a typed unicode escape into the character
*Found 2026-10-28, writing the library loader.* A backslash-u escape for the byte order mark, typed in a source file through the editor tools, was written as the literal character, so the file stopped saying what it meant. Write `chr(0xFEFF)` in source and name the constant (`BYTE_ORDER_MARK`). The same hazard exists for any invisible character.

## A signature in the stage that reads scripts needs a time budget of its own
*Found 2026-10-28, `dna.mjs`.* A page with hundreds of scripts, or a hover probe that never settles, held the whole run until the 300 s kill and wrote nothing. Each stage has its own budget (scroll 25 s, scripts 60 s, a probe 10 s) and what it did not finish is a `limits` entry, not silence. A probe that failed is `null` plus `hover_probe_skipped`, never `{sampled: 0}`, which would read as "nothing changes on hover".


## A ComfyUI image input is a tensor link, not an uploaded filename
*Found 2026-10-30, verifying Wan first/last-frame video.* The upload API returns a filename,
but start_image/end_image on the conditioning node expect IMAGE tensors. Each filename must
pass through its own LoadImage node. Passing an uploaded name directly raises `'str' object
has no attribute 'movedim'`. A second filename on the request is not sufficient to implement
first/last-frame generation; check that both graph links reach actual LoadImage outputs.


## Two endpoint photos can have the same basename
*Found 2026-10-30, video uploads.* ComfyUI uploads use overwrite=true. A starting image and an
ending image from different folders can both be named image.png; reusing their basename makes
both workflow inputs point at the last upload. Video uploads get a fresh UUID plus a bounded
filename suffix, and removing the end picture clears the file input so the same file can be
selected again. Test with two different images carrying the same filename.


## 2026-10-30 — Interpolation needs endpoint lookahead and decoded verification

FFmpeg's minterpolate buffers future frames. Merely requesting 30 fps can shorten
an export or tempt padding the result with duplicated frames. Map the source's
first/last frames to the target's first/last timestamps, supply two guard frames
for lookahead, cap the emitted frame count, and measure the decoded MP4. A synthetic
moving source verified both 6 seconds / 180 distinct frames and 15 seconds / 450
distinct frames at actual 1920x1080 and 30 fps. Do not call this native Full HD or
infer distinct images from container metadata alone.


## 2026-10-30 — A long page must own scrolling inside the desktop shell

Shell's main pane uses overflow-hidden. Videos initially had an intrinsic-height
grid without its own scroll container, so the duration and Generate controls could
be clipped below the window; a wheel action had no effect. Give the page min-h-0,
flex-1 and overflow-y-auto, and check the real installed app at the owner's zoom.
A browser canvas large enough to show the whole form does not expose this problem.


## 2026-10-31 — Video saving needs the same native path as image saving

The Videos page had repeated the blob-download-link approach already documented as broken
in imageSave.ts for the desktop WebView. Reuse pickSavePath and an authenticated backend
copy route, and verify the resulting file on disk. A working browser download is insufficient.
Native file inputs also lose their obvious button appearance under the app's CSS reset;
use explicitly styled buttons and icons to open hidden inputs, with filenames and previews.


## 2026-10-31 — Browser frame counts are not generated frame counts

An eight-second 30 fps published clip contains 240 frames. Exporting 300 WebP samples
for scroll inspection necessarily repeats samples; diagnose repetitions in the original
decoded MP4 before resampling. Preloading 300 decoded Full HD pictures also costs
roughly 2.5 GB of pixel memory: cache compressed blobs and bound the decoded cache.


## 2026-10-31 — High-resolution BF16 image edits exceed the default image deadline

The live 2048-resolution Qwen 2.1 BF16 edit measured about 17 seconds per step.
Fifty steps plus model loading can exceed the default 900-second image timeout.
ImageStudio captures its deadline once in _wait: changing settings mid-job does not
extend that deadline. Set the longer timeout in the isolated QA backend before
submitting the edit; record any cancelled attempt and preserve the completed origin.
Do not change the owner settings or reduce sampling silently to make a test pass.


## 2026-10-31 — A valid Full HD file can still fail visual acceptance

Two UI-driven video tests produced exactly 240 distinct Full HD frames in eight seconds,
yet failed: portrait center-cropping removed the subject's head/feet, and a 720p FLF
model run at 512x288 deformed geometry with colored light shapes. Native ComfyUI output
confirmed the latter artifacts preceded FFmpeg. Inspect native and finished samples;
format, hashes and mean-luma screening alone do not certify quality. Preserve input
aspect ratio before Wan conditioning as well as during final scaling. Use the model's
intended native resolution and the official decoding path before blaming quantization
or changing guidance values.


## 2026-10-31 — CUDA headers in an isolated TRELLIS Conda environment

The NVIDIA CUDA 12.1 packages put cuda_runtime.h under
`targets/x86_64-linux/include`, while PyTorch's extension builder only added the
environment's top-level include directory. nvdiffrast therefore failed with
`fatal error: cuda_runtime.h: No such file or directory` despite nvcc being installed.
Set CPATH to that target include directory and LIBRARY_PATH to the runtime libraries
and CUDA driver stubs, both at install time and for worker-time compilation.
Keep NumPy below 2 for the chosen Kaolin/PyTorch combination; recent plyfile versions
require NumPy 2, so pin plyfile below 1.1.3 before installing utils3d.


## 2026-10-31 — Send the TRELLIS bootstrap through WSL stdin

A multiline Python program passed as an argument through `wsl -- bash -c` returned
without executing the worker on this Windows machine. Use `wsl --exec bash -s` and
send the fixed bootstrap over stdin. Encode the worker source as base64; pass the
reference and parameters as a JSON heredoc with a fixed delimiter. This avoids
rewriting Python source through the Windows/default-shell quoting layers. Probe
runtime files through stdin as well, and include the raw worker source explicitly
in PyInstaller data: collect-data skips Python source files.


## 2026-10-31 — Test GLB textures under the packaged WebView policy

The browser preview loaded a textured GLB correctly, but the installed WebView
showed a white silhouette. Native WebView2 diagnostics reproduced a connect-src
violation for a blob URL: GLTFLoader creates a local blob for an embedded image
and ImageBitmapLoader fetches it. Allow blob: in connect-src and img-src while
keeping external resource URLs rejected by the viewer. GLTFLoader can swallow
texture errors and return an untextured mesh, so use LoadingManager.onError to
show a failure and avoid displaying that fallback as a completed preview. Verify
the actual installed app, not only a browser development server.

## 2026-11-01 — TRELLIS.2 full resolution and compatible public conditioning

The official 1536 cascade may silently lower its resolution when its default
49,152-token limit is reached. Setting the pipeline name alone does not prove a
1536³ result. The worker allows the full 96³ latent grid and checks the mesh's
actual voxel size before accepting it; memory failure must stay visible.

The stock pipeline points at gated DINOv3 and BRIA auxiliary models. Public timm
DINOv3 ViT-L/16 weights load strictly and produce the expected 1029/4101-token
features at image sizes 512/1024. For matching conditioning, disable timm's learned
final norm and use upstream's unweighted functional layer norm. Local U2Net
preprocessing avoids loading the gated background remover.

Installing utils3d separately can upgrade plyfile and NumPy despite a previous
numpy<2 install. Keep plyfile<1.1.3 in the base dependency request too; verified
runtime versions are NumPy 1.26.4 and plyfile 1.1.2. NVIDIA package downloads can
be slow from one host; identical files from official indexes remain verifiable
by SHA-256, and resuming verified byte ranges sped up this one-time setup.

## 2026-11-01 — TRELLIS memory and reliable high-to-low baking

CPU offloading alone does not bound decoder activation memory. LayerNorm32
casts the whole tensor to FP32; chunked normalization matches full normalization
on the GPU but does not guarantee a full 1536³ decoder fits. Test the actual
reference and report explicit resolution; samurai04 required 1024³ on 16 GB.

A glTF imported mesh duplicates vertices at seams. Direct decimation and inherited
UVs can leave tiny islands and almost empty baked maps, while welding alone can
leave non-manifold geometry that stops collapse above the requested budget.
A separate voxel-remeshed low mesh, fresh render UVs and selected-to-active
normal/PBR baking produced a valid 28k result. Verify actual GLB index counts,
embedded maps and rendered appearance; file size alone is insufficient.

Disabling a runtime preference does not clear MTP from an externally loaded
Qwen instance or saved preset. The dedicated coder reloads just its own model
on explicit generation and requires the verified --no-speculative-draft-mtp
CLI flag. The integration tests use fakes, never the owner's real model.
# Qwen scene output can end mid-statement

An HTML title, canvas and controls do not prove the generated JavaScript is complete.
The owner's Cloud Sanctuary stopped at `box(0.78` when output was exhausted, while
the app incorrectly reported success. Check document/script termination, budget
for thinking and code, continue interrupted output with a bounded retry count and
surface preview runtime failures. Preserve the source when recovering a scene.

## 2026-11-01 — Keep test temporary files outside generated web projects

Do not point TEMP/TMP at a generated site's `.cache` directory. Node inherits an
ancestor `package.json` with `type: module`, breaking CommonJS test fixtures, and
document evidence readers intentionally skip hidden/cache directories. This caused
nine unrelated suite failures while testing the Qwen hero. Use a short dedicated
normal directory outside web projects on a drive with at least the app's 10 GB
free-space reserve. The system temporary folder on a nearly full C: drive caused
different failures: Windows path-length limits in nested skill fixtures and disk
reserve checks in mocked image/model downloads.

A completed Qwen generation also needs geometry validation: the winter pagoda
returned `finish_reason: stop` but had empty roof buffers, incorrect instance data
and missing window dimensions. Preserve the original output, validate positions
and indices, inspect the rendered model, and record manual repairs separately.


## 2026-11-02 — Closed HTML can still contain broken JavaScript

The saved Qwen scene for “crea un anime 3d” closed every HTML tag but declared
`const localX` twice in the same block. Node `--check` and the browser both
reported the duplicate declaration; no scene code could run. Generation now
checks inline JavaScript with local Node when available, without executing it,
and feeds syntax errors back into a complete rewrite. Browser runtime errors
can request a repaired copy while preserving the original. A redundant Three.js
CDN script is removed from standalone previews/exports because the local core
is already embedded; the restrictive content policy remains in force.

## 2026-11-02 — Full checks need a suitable temporary drive and Git boundary

Mocked image downloads and TRELLIS preparation failed because C: was below the
10 GB free-space reserve. Moving TEMP/TMP into .shots fixed space but broke
document evidence tests, which skip hidden directories. A normal temporary folder
inside this checkout then made a non-repository test discover its parent repository.
Use a visible dedicated temporary directory on a drive with enough space. If it
is inside a checkout, set GIT_CEILING_DIRECTORIES to that temporary root for the
test process. Do not weaken disk checks or evidence filtering. The complete suite
passed with these process-local settings.

## 2026-11-02 — Verify installed layout and the NSIS bundle marker

A browser check at 1440 px missed the installed app's interface zoom. Settings
still stacked until the three-column breakpoint was lowered. Verify the actual
installed WebView at the owner's settings.

Tauri's installed executable can differ from target/release by its bundle marker:
the verified build differed only at NSS versus UNK. Do not mistake that expected
patch for an old installation or accept arbitrary hash mismatches. Compare actual
differences and the separately frozen core, then launch the installed app.

## 2026-11-02 — Backend preview tests must not require the frontend build

three_runtime.js is generated by the desktop build and intentionally ignored.
The independent backend CI job does not install npm packages or build that file.
Qwen standalone-preview tests must supply a tiny local runtime fixture instead
of relying on a developer's already-built package data. This keeps the preview
security/HTML contracts testable in a clean checkout without network or GPU work.

## 2026-11-02 — A listed WSL distribution can have a missing disk

TRELLIS setup failed before starting because runtime.json selected a distribution
whose ext4.vhdx no longer existed. Both CodexRancherValidation and agentops were
still listed by WSL, but launching either returned ERROR_PATH_NOT_FOUND while
mounting its disk. A distribution name in wsl --list is not evidence that its
runtime or weights remain installed. Check the actual launch error before
redownloading individual weights. Keep the Windows 3D gallery and back up
runtime.json; create a separate dedicated distribution when the old disk is
missing, rather than unregistering unrelated distributions or deleting gallery
data. The replacement distribution for this recovery is WillItRun on D:.
Recovery verified every pinned weight, rebuilt the compiled GPU dependencies,
and restored the Blender exporter. A real generation of the existing clothed
robot reference at 1024, 24 steps and 4096 textures completed in 476 seconds
(76,465,852-byte GLB). Its Web copy completed in 73.6 seconds: 28,000 triangles,
2048 textures, normal map and Draco/WebP, 3,207,352 bytes. This recovery did not
retest 1536 resolution or the desktop viewer.

## 2026-11-03 — Direct inference calls need their own no-grad scope

The Hi3D comparison trial called TRELLIS.2's conditioning, sparse-structure,
shape sampling and shape decoder directly for a geometry-only 512 baseline.
The normal pipeline's `run()` disables gradients, but that decorator does not
cover methods called independently. The initial trial retained the sampling
graph and exhausted GPU memory even at 512. Explicitly disabling gradients in
the isolated worker completed that geometry pass. Do not report a prototype's
autograd mistake as evidence that the requested resolution cannot fit.

## 2026-11-03 — Raw TRELLIS decoder meshes are not finished exports

On the owner's cloud-and-swing image the 512 geometry decoder produced roughly
31.9 million raw triangles. Decimation alone left heavily duplicated/degenerate
geometry: counting triangles or checking that GLB parses did not catch that.
Apply the established O-Voxel narrow-band remeshing before preparing comparison
meshes, then inspect connected components, bounds, and actual clay renders.
The official exporter converts raw Z-up coordinates to glTF Y-up as
`(x, y, z) -> (x, z, -y)`; a geometry-only trial must retain that conversion before
passing a GLB to a refiner. Keep the raw result and failed attempts as private
diagnostics, not successful gallery assets.

## 2026-11-03 — Web compression can erase layered portrait details

The hero-page trial's TheFuture model lost visible iris layers after per-mesh
Draco position quantization, even at 16 bits. Triangle counts and a successful
GLB load did not expose the defect. Its layered surfaces need the original
geometry; lossless WebP textures still reduce transfer size. Compare eyes,
decals and nearly coplanar layers in actual renders before accepting compression.
Keep the unmodified input and record which optimization was rejected. A similar
portrait that looks fine from one angle must also be checked in its final camera.

## 2026-11-03 — Lock atomic job records while polling on Windows

An atomic replace of a JSON job record can fail on Windows while another thread
has the destination open for reading. Flow extraction exposed this race under a
fast polling test. Serialize reads and replacements with the same reentrant lock,
and clean staging output before publishing a terminal failure. Tests must observe
both the terminal state and the promised artifact lifecycle.
# 2026-11-03 — Dense UV charts and untextured Hi3D previews

The photo-to-3D worker reached xatlas after about three minutes, then spent over
twenty minutes in CPU chart computation on a 989k-face model, occupying 18.4 GiB
RAM plus swap. The upstream 90-degree CuMesh clusters were too large for this
input. Use 30-degree clusters before xatlas, retaining the one-million triangle
target and requested texture size. Report UV and baking stages separately.

The Hi3D GLB in the owner's screenshot had POSITION only, no materials, UVs or
colors. High lighting intensities without tone mapping turned it into a white
silhouette. Use tone mapping and moderate lighting in every preview. Hi3D can
transfer approximate vertex colors from its source by nearest normalized source
vertices; label this approximation explicitly, never as generated PBR textures.
Retain the geometry-only original and do not offer PBR Web baking for vertex-only
color copies. Verify both real files in the viewer.


## 2026-11-07 - Media setup interrupted before pip and Windows test sockets

uv may create an isolated interpreter before pip seeding fails. An interpreter
file alone does not prove the environment is ready. Resume by checking import
pip and installing the seed into that same environment, without deleting it.
Similarly, retry a pinned Git fetch when an initialized checkout has no HEAD.

Here WSL returned E_ACCESSDENIED and shell DNS resolution failed for PyPI/HF.
Both real voice setup attempts stopped before weight download. Preserve logs;
never call these models installed or inference-tested.

Python 3.13 on Windows implements socketpair with a localhost TCP connection.
The execution sandbox prevented that connection, so Starlette TestClient hung
while creating an asyncio ProactorEventLoop, before reaching any API handler.
A transient test-only sitecustomize set a two-second socket timeout to obtain
bounded failure traces. It is not part of the app or committed test fixtures.
The normal project checker still reports pytest failed. Unit tests without
TestClient can run; this does not establish API integration or native UI success.

## 2026-11-07 - Setup status needs a successful probe and tests need a fake disk

A denied WSL distribution listing returned an error message where the old probe
expected distribution names. Treat a nonzero listing exit as an unknown setup;
do not display that error as a distro or imply the installed engine is absent.
Hi3D probe failures likewise expose a check error separately from readiness.

The fake media-download tests used the real drive's free space. As the owner's
disk filled, a seven-byte fake download hit the real safety reserve before its
checksum assertion. Mock disk capacity in those tests and separately verify
that low space still prevents downloading. Keep the production reserve intact.

## 2026-11-07 - Surface inner Linux pip errors and separate demo dependencies

The Windows voice log contained only run_logged's generic exit-code exception;
pip's actual resolver error remained in the inaccessible WSL setup.log. Forward
a bounded tail of that log to the outer process whenever bootstrapping fails.
Do not infer the exact latest failure from an older log. The older log does prove
that upstream dots.tts's required Gradio 6.17 cannot resolve; an embedded runtime
can explicitly omit that demo UI while preserving its other declared requirements
and constraints. Record the exception and still verify real imports and audio.

## 2026-11-07 - Regenerate translations before testing a restored UI

The generated Italian UI catalog omits unused keys. Restoring an older layout
can therefore reintroduce labels already present in it.txt but absent from it.ts.
Run build_locale.py before Vitest and the production UI build. The project
checker currently generates the catalog after Vitest, so its first run can fail
coverage for those restored labels. Regenerate and rerun; do not weaken the
translation coverage test. A concurrent UI build begun before regeneration must
also be rebuilt to include the restored translations.

## 2026-11-08 - Validate the progress panel in the complete Videos page

The pending video-progress replacement left one extra closing parenthesis in
the Cancel button handler. TypeScript rejected the whole page, so reviewing the
progress component alone was insufficient. Check the final page with typecheck
and regenerate translations for the new phase labels before the desktop build.

## 2026-11-08 - Keep packaging failures distinct from compiled executables

The 0.4.1 core and desktop executable compiled successfully in the restricted
Windows session. NSIS first could not be downloaded through the sandbox's DNS;
using an existing tools cache then failed to launch makensis with Windows error
623 (invalid system DLL relocation). Neither result is a completed installer.
The release workflow builds on a clean Windows runner, checks the tagged source
and uploads the installer and checksum only after successful packaging.

GitHub rejects `runner.temp` in a job-level `env` expression before it creates
any jobs. YAML parsing alone does not validate allowed Actions contexts. Use
`github.workspace` at job level and keep manual dispatch with an explicit existing
release tag so packaging can be retried without moving a published tag.

## 2026-11-08 - Check the remote release before repeating a local publication

The local checkout still showed the 0.4.1 changes as uncommitted even though
GitHub master and the v0.4.1 tag already contained the same source. Compare the
staged source with fetched master before creating another release; generated
maps alone may differ because new modules were not staged when they were built.
Keep a local backup snapshot before fast-forwarding the checkout.

A public release with no assets is not a completed installer publication. In
this case the clean Windows build compiled the core and desktop but NSIS's
download returned HTTP 503. Retry packaging the existing tag and verify the
uploaded installer and checksum independently of source CI and local cleanup.

## 2026-11-08 - A reference-video extension is a separate model contract

Ref2VA-VSA patches MiniMax H3; it cannot be attached to the existing Wan GGUF
graphs. Its frames follow 17n+5 at 24 fps rather than Wan's 4n+1. BasicGuider
uses the positive conditioning only, and the sampler returns joint video/audio
latents. Bind the actual upstream graph, recognize SamplerCustomAdvanced in
progress, and preserve and verify audio rather than silently discarding it during
the common Full HD finishing pass. Do not expose controls that the graph ignores.

The extension README linked Comfy-Org/MiniMax_H3_repackaged, which returned 401.
Search the publisher's actual model listing before assuming a token is required:
Comfy-Org/MiniMax-H3 contains the exact named files without an account. Pin the
verified revision and digest, and verify each download URL and byte length.

Deleting the D:\Models Fun-InP files alone would have retained the same weights
through ComfyUI's NTFS hard links. Inspect `fsutil hardlink list` before cleanup;
remove only links to the explicitly retired models and their exclusive VAE.

## 2026-11-11 - One writer per download file, and Wan 2.2 VACE is not native

Two curl processes targeting the same `.safetensors` interleave chunks appended
from their own offsets. The resulting file has a plausible length and passes a
size check but can never match the SHA-256. Start exactly one transfer per file
and verify the digest before writing a verified marker; a `--parallel` transfer
list is only safe when each URL owns a distinct output.

ComfyUI's native Wan VACE class is `WAN21_Vace` with a 16-channel Wan 2.1 latent
format. The published `wan2.2_fun_vace_*` models are 48-channel Wan 2.2 models;
there is no `WAN22_Vace` in the installed build or current master. Loading them
natively silently selects the wrong architecture. Their documented route is the
WanVideoWrapper's separate VACE module (`Wan2_2_Fun_VACE_module_A14B_*`), which is
a different runtime contract and not interchangeable with native conditioning.

LTX `LTXAssetGuide` only runs the MSR slot injection when `msr_parameters` is
connected; images with an explicit `at Ns` placement take the ordinary
`LTXVAddGuide` path instead. Always crop guide slots with `LTXVCropGuides` after
sampling, and keep the audio latent joined through `LTXVConcatAVLatent`.


## 2026-11-08 - Test the actual video's geometry, timing and decoded-frame memory

The owner's test.mp4 is coded 720x576 with SAR 64:45 and DAR 16:9, not a square-pixel
5:4 video. Scaling by coded dimensions then forcing SAR 1 squeezes the picture.
Measure SAR and use display geometry for square-pixel presets; retain source SAR
for native-scale output. Missing aspect metadata remains unknown in the recipe.

Its average rate is 11700/487 with irregular timestamps. Preserve measured average
FPS and frame order, explicitly report normalization, and regenerate continuous
timestamps when concatenating encoded windows. Millisecond container rounding can
otherwise accumulate gaps and change the final rational average rate.

RelayVSR's coarse model uses a 15-frame keyframe cadence. The Flash decoder need
not output the preceding context again: trim the matching latent keyframes and
LQ image batch before decoding. Otherwise a 61-frame context window allocates
61 full-resolution outputs although only 15 new frames are needed, wasting both
RAM and work at 4K. Keep input-context and decoded-output memory budgets separate.

A fast fake exposed division by zero when elapsed time was rounded to two decimals
before calculating processing FPS. Calculate throughput from the raw measured
interval; round only displayed/stored presentation values, and keep an unknown
rate unknown if no positive interval was observed.

External test source IDs may disappear when their owner deletes gallery entries.
Use the explicitly supplied file or an owned QA fixture, and verify source identity
and unchanged bytes. Keep videos, comparison frames and reports in ignored storage.


## 2026-11-17 - Removing a registered model folder breaks every loader in a running ComfyUI

Deleting `D:\Models\video\ref2va\diffusion_models` while a ComfyUI started with that
folder in `--extra-model-paths-config` was running made every UNETLoader fail
validation (`FileNotFoundError` from `folder_paths.get_filename_list`), even for
models in other folders. After removing or moving a model folder, restart the engine;
`engine.py` registers only folders that exist at start.

## 2026-11-17 - Keyframe video: reference conditioning is not a frame anchor

Pictures given as references (LTX MSR negative-time slots, VACE positioned frames,
H3 Ref2VA `<Picture N>`) describe what to show, not where the camera must be. For a
one-take, anchor each picture to a frame (`MiniMaxH3AddGuide`, `LTXVAddGuide`).
On LTX, inner guides at strength 1.0 freeze the camera on each picture and then jump;
0.6 flies through them. Check a one-take for hidden cuts by measuring the
frame-to-frame difference: the reference one-take peaks near 4x the median, a cut
is a single spike well above that.

H3 lengths snap *up* to 17n+5: 6 s is 158 frames (6.58 s), not 144. Timestamps in
the H3 prompt and guide frame indices must be computed from the aligned frame count.

## 2026-11-17 - The FL2V Turbo v1.2 LoRA does not fit the pruned H3 checkpoints

`minimax_h3_fl2v_turbo_8step_v1.2_768p_comfyui_bf16` (2.12 GB) carries full-rank
`adaln_proj` deltas ([96768, 2688]); the pruned FL2VA checkpoint keeps that layer at
rank 8, so ComfyUI logs `shape '[96768, 8]' is invalid` for every block and silently
skips those patches. Use the 1.96 GB comfyui LoRAs (v1.0/v1.1) with `*_pruned_*`
models; read the ComfyUI log after the first run of any new LoRA.

## 2026-11-17 - A slow ComfyUI is not a dead ComfyUI

The first end-to-end LTX job through the app was marked failed at 45% with "ComfyUI
at http://127.0.0.1:8188 could not be reached: timed out", yet ComfyUI wrote the MP4
75 seconds later. The PC has 32 GB of RAM; a 20 GB transformer plus a 14 GB encoder
(and, that time, a second ComfyUI still holding H3) pushed Windows into paging, and
one 15-second `/history` request went unanswered. `VideoStudio._run` now waits through
read timeouts for up to `ENGINE_SILENCE_LIMIT` (15 minutes) and still fails at once on
a refused connection. Run one ComfyUI at a time for video, and free an idle one with
`POST /free {"unload_models": true, "free_memory": true}` before a test.

## 2026-11-17 - A busy ComfyUI is not a dead ComfyUI

With 20 GB video models on 32 GB of RAM, ComfyUI can stop answering HTTP for minutes
while it stages weights from disk (seen: 3.5 minutes during LTX's second stage with
1.8 GB free) and still finish the prompt. One 15-second history poll that timed out
failed the job and threw the finished video away. Treat a read timeout as a busy
engine and keep polling within a bounded silence (15 minutes for video); treat a
refused connection as a stopped engine and fail at once.

## 2026-11-17 - FPV keyframes must frame the next destination; Qwen edits need CFG > 1

Twenty scroll-hero videos were made through the app (outside the repository, in
`D:\render-work\scroll-heroes`). Two findings:

**One-take keyframes.** Four keyframes of unrelated places (dining room, kitchen
door, stove, plate) do not make a one-take. LTX-2.5 bridged them with split-screen
collages and picture-in-picture insets; H3 FL2VA bridged them with hard cuts
(histogram jump > 0.5 between two frames). Both became continuous once every
keyframe showed the next destination in its centre distance (the porthole visible
from the dining room, the flame through the porthole, the plate on the pass), the
way the owner's drone reference frames the tower through the window. A big change
of height between two keyframes (stadium stands to track level) still broke LTX.
The frame-difference check does not see collages: look at the frames.

**Qwen-Image edits.** `ImageStudio.graph_for` applies the model's `sampling` over
the template defaults, so `qwen_image_edit` (CFG 2.5) ran at Qwen-Image 2.1 UC's
txt2img CFG 1. At CFG 1 the edit ignored the instruction and filled flat
backgrounds with coloured noise; at CFG 2.5 the same edits were correct (about
85 s instead of 30 s at 1344 x 768). The Images page does the same: choosing the
model sets its CFG, and the template default only fills an empty field.

Fixed on 2026-11-18: a model can carry `kind_sampling` in `models.json`
(`{"edit": {"cfg": 2.5}}` on the three Qwen-Image 2.1 UC builds), applied over
`sampling` for that kind of workflow by `ModelProfile.sampling_for` in `graph_for`
and by `lib/imageSampling.ts` on the Images page. Switching between generating and
editing moves only the values that differ, so the person's own steps stay.

## 2026-11-18 - One-take keyframes must show the same place, and a Qwen edit does not move the camera

Six more videos (Golden Estates, `D:\render-work\golden-estates`) showed the next step of
the FPV lesson. Keyframes that frame the next destination still dissolved in LTX-2.5
when they were separate text-to-image pictures of "the same" villa or farmhouse: two
generations draw two different buildings, and LTX cross-fades between them instead of
flying. The fix was to derive each picture from the previous one, so the building is
literally the same: an edit for a small change of view (the villa seen from further back
and higher), and for a big step forward a crop of the previous picture around the
destination, enlarged and restored with a Qwen edit (the farmhouse door). Asked to "move
the camera forward" by twenty metres, a Qwen edit kept the framing and only roughened
the sky. With derived keyframes the peak frame-to-frame change fell from 7-9x to 2.8x
and the dissolves disappeared. Give a doorway entry more time between keyframes (here
4 s of 8).

## 2026-11-18 - MiniMax can hold a keyframe and jump; a restore edit can invent sky

Six 12-second one-takes (Home Journeys, `D:\render-work\home-journeys`: plot, time-lapse
build, dive to the door, interior, pool, turn and reveal) used eight MiniMax H3 Turbo
keyframes, all the exterior ones derived from one master aerial picture. Two lessons:

- With seed 42, two of the six froze on the master picture and then jumped to the next
  keyframe (a 1.7x crop of it) instead of diving: the per-frame change read near zero,
  one spike of 8-10x the median, near zero again. The single "largest peak" number does
  not tell this from fast motion; the values around the peak do (fast motion is a
  cluster of high values). The same keyframes and prompt with seed 7 gave a continuous
  dive (peak 3.9x and 4.5x). Retake with another seed before changing the pictures.
- The Qwen edit that restores an enlarged crop painted a strip of sky over treetops at
  the top edge, twice, even when the prompt said not to add sky; in the video the hills
  vanished in a flash. The plain enlarged crop, lightly sharpened with ffmpeg `unsharp`,
  fixed it: the geometry is exact and at 1.7x the softness does not show in motion.

## 2026-11-18 - Stage new files before the release checks: the map only sees what git has

`check.py --all` passed locally before the v0.4.4 release commit, then CI and the
installer build failed: `docs/map/INDEX.md` was 8,045 characters, over its 8,000 limit.
The map lists only the files git knows (`git ls-files --cached`), and the new
`RELEASE_NOTES_0.4.4.md` was still untracked when the checks ran, so locally its row was
not in the index. Two fixes: `git add` new files before running the checks that gate a
release, and the index now gives all release notes one row (`RELEASE_NOTES_<version>.md`
with the list of versions) instead of one row a version, which would have outgrown the
limit again at every release.

## 2026-11-26 - Fetch before choosing the next version

The next version was chosen as 0.4.6 from the local clone, whose last release was 0.4.5. GitHub already had the
tag and release v0.4.6 (published four days earlier from another session), and `git status` said nothing about it
until `git fetch`: the branch was "ahead 2, behind 1" only after fetching. Before tagging, run `git fetch origin`,
`git ls-remote --tags origin` and `gh release list`, then pick the next free number. When the remote holds the same
work as an uncommitted local copy, replay the local commits with `git rebase -X theirs origin/master`: the identical
changes drop out as already upstream and the release commit of the wrong number is dropped whole.

## 2026-11-27 - A video guided by a layout copies the first picture you give it

With Layout to Render, a Look Still that is photographic but not aligned with the layout is copied into the first frames
and the clip then morphs to the layout (edge recall 0.73 against 0.96). A free Qwen edit of the rendered frame moved the
camera and invented objects (a pool, a pergola, an arch). What worked: img2img at denoise 0.45 from the layout's own
rendered frame, then check the contours of the layout drawn over the picture before using it. A realistic result needs
a realistic Look Still; the 3D layout itself can stay crude, and polishing it (a million instanced leaves) cost hours
without changing that.

## 2026-11-27 - Do not trust a graph written from a model card; and say when the plan changes

Two avoidable costs in one session. The graph for a gated model was written from its model card because the official
workflow was not readable; it was wrong (the Look Still goes at RoPE position -1) and only the real file showed it.
Read the official workflow first when access can be had, or label the graph as unverified. And a change of method
(from short keyframe clips to a Blender layout) was started without telling the owner why: a continuous camera move
with an orbit or a fly-through cannot come from chained 2 to 4 second clips, which also drift between clips. Say so
before building anything that takes hours.

## 2026-11-27 - Shell heredocs mangle Windows paths and apostrophes here

Python written inside a bash heredoc turned `\r`, `\b`, `\a` in a Windows path into control characters (a script that
parsed no more), and a block with an apostrophe in text ended the heredoc early. Write the file with the editor tools,
or use forward slashes.

## 2026-12-01 - An externally started ComfyUI hides Will It Run's video model folders

When ComfyUI is started outside Will It Run (e.g. Comfy Desktop 2 or another local app, or left orphaned on port 8188),
it does not receive Will It Run's launch-only `--extra-model-paths-config video-model-paths.yaml` argument. Every video
model and RelayVSR scale then reports `weights_ready=True` on disk yet `visible=False` and `ready=False`, and the old
Restart button failed because `engine.stop()` refused any process not owned by Will It Run. Two fixes prevent the trap:
register the shared `D:\Models\video\{minimaxh3,ltx25,relayvsr}` folders in ComfyUI's own `extra_model_paths.yaml`
(ComfyUI's `folder_paths.add_model_folder_path` deduplicates identical paths), and provide `POST /api/images/engine/restart`
(`ComfyEngine.restart`) which safely restarts an idle local `main.py` ComfyUI process (including its Windows `.venv`
launcher parent) while still refusing busy queues or non-loopback hosts.

## OpenTelemetry 1.46.0 breaks FastAPI request logging

*Found 2026-12-05 in GitHub Actions run 47388225447.* A fresh install paired
FastAPI 0.165.1 with the OpenTelemetry API brought in by the Claude SDK.
FastAPI called `get_logger` with positional arguments that OpenTelemetry 1.46.0
made keyword-only, so HTTP requests failed even though lint and import checks
passed. Exclude 1.46.0 in the runtime dependencies so clean CI installs and
packaged builds both avoid the incompatible release.

## 2026-12-06 - Strata `stage buffer: resource already mapped` under Windows RAM/commit pressure

*Found 2026-12-06 in `backend/src/agentfit/strata.py` and `strata_worker.py` with `strata-q4-lite` 0.1.75.1 (`ecd2427a19c2+cuda12.9`) on RTX 4080 SUPER / 32 GB RAM.*
During startup, `strata-q4-lite.exe` calls `cudaMallocHost(&stage_buf, 64 MiB)` immediately after mapping elastic expert slabs and pinning ~2.7 GiB of host RAM for the RAM tier (alongside the 10.7 GiB PLE table). When free system RAM / Windows commit dropped near ~18 GiB / ~13.7 GiB (reproduced deterministically with a 5 GiB host allocation), `cudaMallocHost` failed intermittently with `cudaErrorAlreadyMapped` (`elastic experts: stage buffer: resource already mapped`). Because `StrataChat` spawned a brand-new `strata-q4-lite.exe` on every tool round, a single multi-tool Blender chat reloaded ~22 GiB multiple times and repeatedly hit the startup error.

Fix and rule: keep one persistent resident `strata_worker.py --serve` + `strata-q4-lite.exe --serve` process across turns and tool rounds (reusing KV prefixes and cancelling via `STOP`), pass `--ram-reserve-mib` (20% of host RAM, keeping the PLE table in RAM at full speed) with a progressive startup recovery ladder (`40%` reserve, then `--ram-budget-mib 128`), and assign both worker and engine to Windows Job Objects (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`) so a hard exit of `willitrun-core.exe` leaves no orphaned GPU process.

## 2026-12-06 - MCP 2.x swallows non-ToolError messages and follow-up history ordering can mislead models

*Found 2026-12-06 while testing Blender MCP (`blender_mcp.py`) and multi-turn edits (`chat.py`).*
First, `mcp.server.mcpserver.MCPServer` converts any exception other than `mcp.server.mcpserver.exceptions.ToolError` into a generic `"Error executing tool <name>"`, hiding Blender Python syntax and runtime errors from the model. Wrap `BlenderError` as `MCPToolError` inside MCP tool handlers so the real diagnostic returns to the model.
Second, appending `## The conversation so far` after the new user message with only `"The message above this section is the new one"` caused Qwen4 on turn 2 to re-answer turn 1's completed prompt instead of calling `blender_execute` to modify the scene. Restating the new request at the bottom under `## Current request (new — answer and act on this now, not the completed turns above)` keeps earlier tests intact while making follow-up edits invoke tools reliably.

## 2026-12-06 - Strata `--kv q4_0` crashes on elastic KV decode growth, and inline `exec(compile(code))` floods Blender tracebacks

*Found 2026-12-06 during a real Jamaica biplane chat run in Will It Run 0.4.15.*
Two independent bugs combined to fail a long multi-round Blender turn:
1. `blender_mcp.py` embedded the model's entire script as a string literal on line 1 of `job.py` (`exec(compile({code!r}, ...))`). On any runtime error, Python 3.13 printed the entire 3+ KB script plus 3+ KB of `^^^^` carets before the exception line, so truncation hid the actual error from Qwen4 and caused 6 blind retries that grew the prompt past 20,800 tokens. Writing the user script to a separate `blender_script.py` file and executing it by path keeps tracebacks under ~250 characters with the exact failing line and exception.
2. In `strata-q4-lite.exe` 0.1.75.1, `--kv q4_0` deterministically crashes with `ERR forward: logits D2H: an illegal memory access was encountered` at decode token 1,005 above 20,840 prompt tokens (both at 512K and 131K context) when the elastic KV cache grows during decode. Switching `strata_worker.py` to `--kv int8` (Strata's own Qwen4 default) passed 16K, 20.8K, and 24.8K prompts + 1,500 decode tokens each across 12 elastic KV growth crossings at ~130 tok/s with zero errors. In addition, `strata_worker.py` now tears down the resident engine immediately on any fatal CUDA `ERR` so retries never hit `Broken pipe` on a poisoned process.




## 2026-12-07 - Keep Git transport and NTFS privileges outside unit test assumptions

The Git workspace tests use a fresh bundle of the local test repository for clone
and pull. This still exercises Git's checkout and fast-forward behavior. The test
asserts the original GitHub command before adapting it to bundle transport, which
does not support shallow cloning. Git's spawned MSYS shell is restricted in some
Windows test environments.

The download tests simulate file-link creation at the Windows API boundary.
They assert the exact hard-link and directory-junction targets, simulate rejected
cross-volume symlinks, and verify that the downloaded file remains readable through
the LM Studio layout. This keeps the tests independent of the runner's filesystem
privileges and preserves the application's normal choice of link type.

## 2026-12-08 - qwen4_fast streams cannot be cancelled at the server

*Found 2026-12-08 while wiring `qwen4_fast.py` into Chat on Windows 11, RTX 4080
SUPER 16 GB, 32 GB RAM.*
The qwen4_fast `tools/serve.py` holds the engine process and reads its native
`GEN` output until `DONE`; it has no cancel route. Closing the HTTP response on
Stop only stops the SSE writes, while the server keeps draining the generation
so the next command stays in sync. The app therefore treats a broken stream as
a reason to kill the server process tree and reload on the next turn. The cost
is a cold start (the 15 GB trunk plus 11.5 GB PLE table) after Stop, not a
stuck GPU.

Two installation notes for the same engine: the Hugging Face `snapshot_download`
with Xet stalled at 8/10 on this network; resuming the two large files directly
with `curl -C -` completed them. And the IQ3_XXS track needs about 15.0 GB on
the card plus 11.5 GB pinned host RAM, so Blender or another GPU application
must be closed before starting it on a 16 GB card.

The same Windows/sm_89 build crashed in prefill for every batch above 16
tokens. `compute-sanitizer --tool memcheck` named `k_moe_gu_silu_q8_pf<22>`:
threads 17..63 read past `x_q8`/`sorted_tok` on a partial 64-token tile, and
the full 64-token tile failed too. `CUDA_LAUNCH_BLOCKING=1` only moved the same
illegal access to the next copy, so the asynchronous error was not a copy bug.
The safe configuration is `pf_chunk = 16` plus `d_out_ids` allocated for
`max(pf_chunk, max_verify_T)`; decode stays 187–396 tok/s, prefill drops to
~850–1,010 tok/s. Do not restore `pf_chunk=512` or a 64/16 tile loop without
an upstream kernel fix: both were reproduced as corrupting reads.



## 2026-12-08 - Strata's KV cache is outside the model gateway's VRAM fit

Strata allocates its own KV cache from the context it is given, so the gateway's "load, measure,
lower the context" loop never runs for it. On a 16 GB RTX 4080 SUPER a chat opened at 512K: the
Strata worker died immediately, the driver watchdog fired (`LiveKernelEvent` 141) and Windows
rebooted with bugcheck 9F. The run was later marked "Interrupted when Will It Run closed."

Rule: any local engine that allocates memory itself gets a hardware-derived ceiling before its
context is passed (`strata.safe_context()`); a chat defaults to 128K, not to the largest window a
model supports. Also, LM Studio indexes `models/iq3_xxs/Qwen4-35B-A3B-ngram-IQ4_NL.gguf` as
`iq3_xxs`, but it is a second split that only the native engine can open. Hide it from the Chat
model list (`qwen4_fast.is_native_weights`) instead of letting the load fail with "illegal split
file idx".


## 2026-12-08 - An old native binary and two resident engines produced another reboot

The second reboot was at 17:38 with a Qwen4 Fast turn at 16K, not Strata. The engine log showed
`pf_chunk=512`: the `qwen4-fast-sm89-prefill.patch` was in the source but the executable had not
been rebuilt, so a long prefill hit the known illegal CUDA access. The lesson is to check the
engine's own startup line (`pf_chunk=...`, `max_seq=...`) before trusting a source patch, and to
rebuild the binary after applying it.

The model gateway also had two branches (`strata`, `qwen4_fast`) that returned a lease without
calling `_swap`, so they could allocate their own VRAM while an LM Studio model or the other
native engine was still loaded. `_stop_native()` and `_free_card_for_native()` now run before
either one is used. Do not remove them: these engines allocate outside the measured VRAM fit.

Qwen4 Fast at 128K works on the 16 GB card only with the patched prefill and 0.71 GB of experts
in pinned RAM (15.79/15.99 GiB). Check the engine log after any future rebuild; at `pf_chunk=512`
the same request crashes the driver again.
