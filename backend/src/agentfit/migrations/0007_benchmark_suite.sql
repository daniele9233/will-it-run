-- The Benchmark suite: long sessions that test models on 3D work, agents, vision and design.
-- Every finished test is one row in bench_result, so a session keeps what it did even when it
-- is paused, stopped or the app closes. A task belongs to a session and stores its own spec
-- (fixtures, expected values, asset paths), so old sessions stay readable.

CREATE TABLE IF NOT EXISTS bench_session (
    id               TEXT PRIMARY KEY,
    title            TEXT NOT NULL DEFAULT '',
    status           TEXT NOT NULL DEFAULT 'queued',
    created_at       TEXT NOT NULL,
    started_at       TEXT,
    finished_at      TEXT,
    settings_json    TEXT NOT NULL DEFAULT '{}',
    environment_json TEXT NOT NULL DEFAULT '{}',
    total            INTEGER NOT NULL DEFAULT 0,
    done             INTEGER NOT NULL DEFAULT 0,
    note             TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS bench_model (
    session_id     TEXT NOT NULL,
    model_key      TEXT NOT NULL,
    label          TEXT NOT NULL DEFAULT '',
    cloud          INTEGER NOT NULL DEFAULT 0,
    vision         INTEGER NOT NULL DEFAULT 0,
    tool_use       INTEGER NOT NULL DEFAULT 0,
    status         TEXT NOT NULL DEFAULT 'pending',
    error          TEXT,
    context_granted INTEGER,
    load_seconds   REAL,
    started_at     TEXT,
    finished_at    TEXT,
    info_json      TEXT NOT NULL DEFAULT '{}',
    position       INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (session_id, model_key)
);

CREATE TABLE IF NOT EXISTS bench_task (
    session_id TEXT NOT NULL,
    task_key   TEXT NOT NULL,
    position   INTEGER NOT NULL DEFAULT 0,
    area       TEXT NOT NULL,
    kind       TEXT NOT NULL,
    title      TEXT NOT NULL,
    prompt     TEXT NOT NULL,
    spec_json  TEXT NOT NULL DEFAULT '{}',
    timeout_s  INTEGER NOT NULL DEFAULT 180,
    PRIMARY KEY (session_id, task_key)
);

CREATE TABLE IF NOT EXISTS bench_result (
    session_id     TEXT NOT NULL,
    model_key      TEXT NOT NULL,
    task_key       TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'pending',
    score          REAL,
    auto_score     REAL,
    manual_vote    INTEGER,
    manual_note    TEXT NOT NULL DEFAULT '',
    verdict_json   TEXT NOT NULL DEFAULT '{}',
    answer         TEXT NOT NULL DEFAULT '',
    artifacts_json TEXT NOT NULL DEFAULT '{}',
    log_json       TEXT NOT NULL DEFAULT '{}',
    duration_s     REAL,
    error          TEXT,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL,
    PRIMARY KEY (session_id, model_key, task_key)
);

CREATE INDEX IF NOT EXISTS idx_bench_result_session ON bench_result(session_id);
CREATE INDEX IF NOT EXISTS idx_bench_task_session ON bench_task(session_id);
