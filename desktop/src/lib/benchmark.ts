// The Benchmark suite: the shapes the core returns, the names the screen gives them, and the
// arithmetic the charts need. Everything here is plain functions, so the pages stay layout and
// wiring and the tests stay about numbers.

import type { Tone } from "./format";
import { t } from "./i18n";

export type Area = "blender" | "agent" | "vision" | "design";
export type SessionStatus = "queued" | "running" | "pausing" | "paused" | "stopping" | "stopped" | "done" | "failed";
export type ResultStatus = "passed" | "partial" | "failed" | "manual" | "skipped" | "error" | "pending";

export const AREA_ORDER: Area[] = ["blender", "agent", "vision", "design"];

export const AREA_LABEL: Record<string, string> = {
  blender: t("Blender 3D"),
  agent: t("Agents & tools"),
  vision: t("Vision"),
  design: t("Design & code"),
};

export const SESSION_STATUS_LABEL: Record<string, string> = {
  queued: t("Queued"),
  running: t("Running"),
  pausing: t("Pausing"),
  paused: t("Paused"),
  stopping: t("Stopping"),
  stopped: t("Stopped"),
  done: t("Done"),
  failed: t("Failed"),
};

export const RESULT_STATUS_LABEL: Record<string, string> = {
  pending: t("Not run yet"),
  passed: t("Passed"),
  partial: t("Partly done"),
  failed: t("Failed"),
  manual: t("Needs your review"),
  skipped: t("Skipped"),
  error: t("Run error"),
};

export const RESULT_STATUS_TONE: Record<string, Tone> = {
  pending: "off",
  passed: "ok",
  partial: "warn",
  failed: "bad",
  manual: "accent",
  skipped: "off",
  error: "limited",
};

export const SESSION_STATUS_TONE: Record<string, Tone> = {
  queued: "off",
  running: "accent",
  pausing: "warn",
  paused: "warn",
  stopping: "warn",
  stopped: "off",
  done: "ok",
  failed: "bad",
};

export const MODEL_STATUS_LABEL: Record<string, string> = {
  pending: t("Waiting"),
  running: t("Running"),
  done: t("Done"),
  failed: t("Failed"),
  paused: t("Paused"),
  stopped: t("Stopped"),
};

export const JOB_STATE_LABEL: Record<string, string> = {
  running: t("Running"),
  done: t("Done"),
  failed: t("Failed"),
  cancelled: t("Cancelled"),
};

const METHOD_LABEL: Record<string, string> = {
  blender: t("Blender"),
  "tool agent": t("Tool agent"),
  vision: t("Vision"),
  "headless browser": t("Headless browser"),
  "Chromium via Playwright": t("Chromium via Playwright"),
  "python tests in a separate process": t("Python tests in a separate process"),
  "Node tests in a separate process": t("Node tests in a separate process"),
  "not run": t("Not run"),
};

export function methodLabel(method: string | undefined): string {
  if (!method) return "";
  if (method.startsWith("Blender ")) return method;
  return METHOD_LABEL[method] ?? method;
}

export function label(map: Record<string, string>, id: string): string {
  return map[id] ?? id;
}

export interface TaskInfo {
  key: string;
  area: Area;
  kind: string;
  title: string;
  hint: string;
  timeout_s: number;
  needs: string[];
  default: boolean;
}

export interface TaskRow {
  task_key?: string;
  key: string;
  area: Area;
  kind: string;
  title: string;
  prompt: string;
  spec: Record<string, unknown>;
  timeout_s: number;
}

export interface ToolState {
  ready?: boolean;
  ok?: boolean;
  path?: string | null;
  version?: string | null;
  detail?: string | null;
  installed?: boolean;
  node?: { path: string | null; version: string | null; ok: boolean } | null;
  browser?: { name: string; executable: string } | null;
  job?: { state?: string; label?: string; lines?: string[]; error?: string | null } | null;
}

export interface BenchTools {
  blender: ToolState;
  browser: ToolState;
  ffmpeg: string | null;
  node: string | null;
  python: string | null;
}

export interface BlenderSettings {
  blender_path: string;
  blender_found: string | null;
  blender_version: string | null;
  blender_ok: boolean;
  blender_expected: string;
  blender_source: string;
  blender_configured?: string;
  blender_error?: string;
}

export interface Overview {
  suite: { id: string; version: string };
  areas: Area[];
  tasks: TaskInfo[];
  tools: BenchTools;
  settings: BlenderSettings;
  browser: ToolState;
  busy: string | null;
  other_busy: string | null;
  defaults: { seed: number; temperature: number; max_tokens: number; context: number; timeout_scale: number; live: boolean };
  limits: { models: number; custom_tasks: number; custom_bytes: number };
}

export interface LocalModelChoice {
  key: string;
  label: string;
  params: string | null;
  quant: string | null;
  size_bytes: number | null;
  vision: boolean;
  tool_use: boolean;
  reasoning: boolean;
  max_context: number | null;
  loaded: boolean;
}

export interface CloudModelChoice {
  key: string;
  label: string;
  vision: boolean;
  provider: string;
  context: number | null;
}

export interface ModelsResponse {
  local: LocalModelChoice[];
  cloud: CloudModelChoice[];
  loaded: { instance_id: string; model_key: string; type: string }[];
}

export interface VerdictCheck {
  name: string;
  ok: boolean;
  detail?: string;
}

export interface AgentStep {
  round?: number;
  phase?: string;
  tool?: string;
  arguments?: unknown;
  result?: string;
  error?: string;
  screenshot?: string;
  text?: string;
}

export interface InputAsset {
  name?: string;
  path?: string;
  kind?: string;
  second?: number;
}

export interface Box {
  label: string;
  box: number[];
}

export interface BenchArtifacts {
  script?: string;
  renders?: { name: string; path: string }[];
  blend?: string | null;
  render_notes?: string[];
  stats?: Record<string, unknown> | null;
  stdout?: string;
  stderr?: string;
  steps?: AgentStep[];
  final?: string;
  prompt?: string;
  log_file?: string | null;
  inputs?: InputAsset[];
  boxes?: Box[];
  parsed?: unknown;
  html?: string;
  screenshots?: { desktop?: string; mobile?: string };
  console?: { type: string; text: string }[];
  external?: string[];
  widget?: Record<string, unknown> | null;
  dom?: Record<string, unknown> | null;
  code?: string;
  tests?: { name: string; ok: boolean; error?: string }[];
  error?: string;
}

export interface Verdict {
  status: ResultStatus;
  score?: number | null;
  method?: string;
  reason?: string;
  checks?: VerdictCheck[];
  detail?: string;
  expected?: unknown;
  extracted?: unknown;
  boxes?: Box[];
  stats?: Record<string, unknown>;
  iou?: number;
}

export interface BenchResult {
  status: ResultStatus;
  auto_score: number | null;
  manual_vote: number | null;
  manual_note?: string;
  effective: number | null;
  verdict: Verdict;
  answer: string;
  artifacts: BenchArtifacts;
  log: Record<string, unknown>;
  duration_s: number | null;
  error: string | null;
}

export interface BenchModel {
  key: string;
  label: string;
  cloud: boolean;
  vision: boolean;
  tool_use: boolean;
  status: string;
  error: string | null;
  context_granted: number | null;
  load_seconds: number | null;
  summary: {
    overall: number | null;
    automatic: number | null;
    visual: number | null;
    areas: Record<string, number | null>;
    counts: Record<string, number>;
    results: number;
    duration_s: number | null;
    tps: number | null;
  };
}

export interface RankingRow {
  model: string;
  label: string;
  overall: number | null;
  automatic: number | null;
  visual: number | null;
  areas: Record<string, number | null>;
  status: string;
  results: number;
  duration_s: number | null;
  tps: number | null;
  counts: Record<string, number>;
  rank: number | null;
}

export interface SessionMeta {
  id: string;
  title: string;
  status: SessionStatus;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  total: number;
  done: number;
  note: string;
  settings: Record<string, unknown>;
  environment: Record<string, unknown>;
  active?: boolean;
}

export interface BenchReport {
  session: SessionMeta;
  tasks: TaskRow[];
  models: BenchModel[];
  ranking: RankingRow[];
  results: Record<string, Record<string, BenchResult>>;
  axes: Area[];
  busy: string | null;
  browser?: ToolState;
}

export interface SessionSummary {
  id: string;
  title: string;
  status: SessionStatus;
  created_at: string;
  total: number;
  done: number;
  note: string;
  task_count: number;
  areas: string[];
  models: { key: string; label: string; status: string; cloud: boolean; done: number }[];
}

export interface SessionList {
  sessions: SessionSummary[];
  busy: string | null;
  other_busy: string | null;
}

export interface CustomTaskInput {
  title: string;
  prompt: string;
  expected: string;
  filename: string;
  mime: string;
  data_b64: string;
}

export interface RunRequest {
  models: string[];
  tasks: string[];
  custom_tasks: CustomTaskInput[];
  seed: number;
  temperature: number;
  max_tokens: number;
  context: number;
  timeout_scale: number;
  live: boolean;
  title: string;
  confirm_unload: boolean;
  confirm_cloud: boolean;
}

/** A result's score: the mean of the code's checks (0-1) and the person's vote (1-5, made 0-1)
 * when both exist; whichever exists otherwise; nothing when neither does. */
export function resultScore(result: Pick<BenchResult, "auto_score" | "manual_vote">): number | null {
  const auto = result.auto_score;
  const vote = result.manual_vote;
  if (auto !== null && auto !== undefined && vote) return (auto + vote / 5) / 2;
  if (auto !== null && auto !== undefined) return auto;
  if (vote) return vote / 5;
  return null;
}

/** 0..1 as a whole percentage, or a dash when there is no score. */
export function percent(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${Math.round(value * 100)}%`;
}

/** The URL of a file stored with a session (fetched with the bearer token by mediaBlob). */
export function fileUrl(sessionId: string, path: string): string {
  const clean = path.replace(/\\/g, "/").replace(/^\/+/, "");
  return `/api/benchmark/sessions/${encodeURIComponent(sessionId)}/files/${clean.split("/").map(encodeURIComponent).join("/")}`;
}

/** A point on a radar spoke. ``percent`` is 0..100. */
export function radarPoint(index: number, count: number, percentValue: number, cx: number, cy: number, radius: number): [number, number] {
  const angle = (Math.PI * 2 * index) / Math.max(1, count) - Math.PI / 2;
  const r = (radius * Math.max(0, Math.min(100, percentValue))) / 100;
  return [cx + Math.cos(angle) * r, cy + Math.sin(angle) * r];
}

export const MODEL_COLORS = ["var(--accent)", "var(--ok)", "var(--warn)", "var(--limited)", "var(--bad)", "var(--ink-2)"];

export function modelColor(index: number): string {
  return MODEL_COLORS[index % MODEL_COLORS.length] ?? "var(--accent)";
}

export function taskTitle(report: BenchReport, taskKey: string): string {
  return report.tasks.find((task) => task.key === taskKey)?.title ?? taskKey;
}

/** Whether Resume can still do something: an interrupted session, or a finished one
 * with missing tests, a model that failed to load, or a technical (`error`) result. */
export function canResumeReport(report: {
  session: Pick<SessionMeta, "status" | "done" | "total">;
  models: Pick<BenchModel, "status">[];
  results: Record<string, Record<string, Pick<BenchResult, "status">>>;
}): boolean {
  const status = report.session.status;
  if (!["paused", "stopped", "failed", "done"].includes(status)) return false;
  if (report.session.done < report.session.total) return true;
  if (report.models.some((model) => model.status === "failed")) return true;
  return Object.values(report.results).some((byTask) =>
    Object.values(byTask).some((result) => result.status === "error"),
  );
}

export function areaTasks(tasks: TaskRow[]): Record<string, TaskRow[]> {
  const out: Record<string, TaskRow[]> = {};
  for (const task of tasks) {
    (out[task.area] ??= []).push(task);
  }
  return out;
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return "—";
  if (seconds < 60) return `${seconds.toFixed(seconds < 10 ? 1 : 0)} s`;
  const minutes = Math.floor(seconds / 60);
  const rest = Math.round(seconds % 60);
  if (minutes < 60) return `${minutes} m ${rest} s`;
  return `${Math.floor(minutes / 60)} h ${minutes % 60} m`;
}
