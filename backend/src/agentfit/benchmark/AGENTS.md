# Benchmark (`backend/src/agentfit/benchmark`)

The Benchmark suite: Blender 5.3 modelling, tool agents, vision and design/code tasks, with
the older local speed measurement in `engine.py`. Read `docs/BENCHMARK.md` and
`docs/map/benchmark.md` before changing it. The page is
`desktop/src/pages/BenchmarkSuite.tsx` and `desktop/src/pages/benchmark/`.

## Rules

- **No model judges.** Code checks what it can prove; beauty and whether a render is *good*
  belong to the person's 1–5 stars in `bench_result.manual_vote`. A skipped task (missing
  vision, tools, Blender, browser, Node, FFmpeg or asset) never counts as a failure.
- **The Arena is untouched.** Do not change Arena tasks, runs, routes or reports from here.
  The two features share the model gateway and the clone browser engine, nothing else.
- **The real PC stays untouched.** Agent DNS/API/SQL tasks edit fixture files and a fixture
  database on 127.0.0.1 only. Blender scripts run from an empty factory scene behind an audit
  hook; say plainly that it is a guard, not a sandbox.
- **Blender is 5.3.** `save_settings` validates the executable's version, and the runner
  refuses a different minor version. Renders are perspective, wireframe and top, and the
  `.blend` is saved before helper cameras/lights are added. Without Live watch Blender runs
  with `--background` and no window; with Live watch it opens a visible window and the driver
  quits Blender after writing the result (the audit hook still covers only the model script).
- **One result, one commit.** `_save_result` writes each test as soon as it ends, after which
  the session `done` count is updated. Pause/stop resume only what is missing; technical
  `error` results are cleared and retried on resume.
- **Prompts and checks are versioned.** Changing a task prompt, a fixture's expected value or
  a check means bumping `SUITE_VERSION` in `tasks.py` (and the task count pinned in
  `tests/test_benchmark_suite.py` when adding/removing a task).
- **Tool timeouts are hard.** Every model call, tool call and process has a deadline; the
  runner registers the Blender process and browser host with `_Control` so Stop kills the
  tree. Do not add a path that runs a model process without a deadline.
- **Checks stay in the parent.** For Python/JavaScript tasks the model's code runs in a child
  process with its inputs and returns values; the expected answers live here. Never trust a
  pass marker printed by the child; compare the values. Tool calls are checked against the
  schemas `tools_for` offered to the task.

## Tests

`tests/test_benchmark_suite.py` (no GPU/browser: catalogue, readers, fixtures, code task,
vision checks, scoring with votes, agent loop and judge) and `tests/test_benchmark_api.py`
(HTTP, a short fake-runtime session, renames, votes, files, deletion). Real Blender, Chrome
and FFmpeg paths are verified manually; tests must not depend on them.
