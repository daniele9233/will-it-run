/** How a tool call is shown: a short title, one detail line, and the body behind it.
 *
 * The chat used to print the raw `write_file` arguments, so asking a local model for a
 * 1000-line program put "Write Files", the path and 1000 lines of Python with its imports
 * on screen. This module turns that into a single line ("Write file · sistema.py · 1,000
 * lines") and, when opened, into a diff, the way a coding agent shows its work.
 */

export type DiffKind = "add" | "del" | "same";

export interface DiffLine {
  kind: DiffKind;
  text: string;
}

export interface ToolFact {
  key: string;
  value: string;
}

// The biggest arguments: a file's text and the old/new parts of an edit. Shown as a diff,
// never as JSON, and never open by default.
export const LONG_ARGS = new Set(["content", "code", "old", "new", "text"]);
const WRITING = new Set(["write_file", "edit_file"]);
const SCRIPTING = new Set(["run_python", "blender_execute"]);

const TITLES: Record<string, string> = {
  write_file: "Write file",
  edit_file: "Edit file",
  read_file: "Read file",
  list_dir: "List folder",
  delete_file: "Delete file",
  run_python: "Run Python",
  run_tests: "Run tests",
  powershell: "Run command",
  git: "Git",
  blender_scene_info: "Read the Blender scene",
  blender_execute: "Run Blender script",
  list_windows: "List windows",
  active_window: "Read active window",
  read_clipboard: "Read clipboard",
  screenshot: "Take a screenshot",
  open_application: "Open application",
  type_text: "Type text",
  click: "Click",
  recall: "Search the memory",
  remember: "Save to the memory",
  read_file_chunk: "Read file",
};

export function toolTitle(tool: string): string {
  return TITLES[tool] ?? tool.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
}

function scalar(value: unknown): string | null {
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return null;
}

/** The first line of a script that says what it does, skipping imports and blanks. */
function scriptPurpose(code: string): string | null {
  for (const raw of code.split("\n")) {
    const line = raw.trim();
    if (!line || line.startsWith("#") || line.startsWith("import ") || line.startsWith("from ")) continue;
    return line;
  }
  return null;
}

/** The one line under the title: path, command or the opening of a script. */
export function toolDetail(tool: string, args: Record<string, unknown>, limit = 140): string {
  let raw: string;
  if (SCRIPTING.has(tool) && typeof args.code === "string") raw = scriptPurpose(args.code) ?? "";
  else if (typeof args.path === "string") raw = args.path;
  else if (typeof args.command === "string") raw = args.command;
  else if (typeof args.args === "string") raw = `git ${args.args}`;
  else if (typeof args.name === "string") raw = args.name;
  else if (typeof args.query === "string") raw = args.query;
  else {
    // Never the opening line of a script here: the card says "Run Python", not "import os".
    const found = Object.entries(args).find(([key, value]) => !LONG_ARGS.has(key) && scalar(value) !== null);
    raw = found ? scalar(found[1]) ?? "" : "";
  }
  const text = raw.replace(/\s+/g, " ").trim();
  return text.length > limit ? `${text.slice(0, limit - 1)}…` : text;
}

/** Lines a write or an edit would put in the file, for the "1,000 lines" detail. */
export function toolLineCount(tool: string, args: Record<string, unknown>): number | null {
  if (SCRIPTING.has(tool) && typeof args.code === "string" && args.code) return args.code.split("\n").length;
  if (!WRITING.has(tool)) return null;
  const text = typeof args.content === "string" ? args.content : typeof args.new === "string" ? args.new : "";
  if (!text) return null;
  return text.split("\n").length;
}

/** Arguments that are readable as they are: everything except the file text and the diff parts. */
export function toolFacts(args: Record<string, unknown>): ToolFact[] {
  const facts: ToolFact[] = [];
  for (const [key, value] of Object.entries(args)) {
    if (LONG_ARGS.has(key)) continue;
    const text = scalar(value);
    if (text !== null) facts.push({ key, value: text.length > 240 ? `${text.slice(0, 239)}…` : text });
  }
  return facts;
}

export function toolScript(tool: string, args: Record<string, unknown>): string | null {
  if (tool === "write_file" && typeof args.content === "string") return args.content;
  if ((tool === "run_python" || tool === "blender_execute") && typeof args.code === "string") return args.code;
  return null;
}

export function toolOutput(events: { payload: Record<string, unknown> }[]): string | null {
  const last = events[events.length - 1];
  return typeof last?.payload.output === "string" ? last.payload.output : null;
}

/** A new file: every line is an addition. */
export function createdLines(content: string, cap = 500): DiffLine[] {
  const lines = content.split("\n");
  const shown = lines.slice(0, cap).map((text) => ({ kind: "add" as const, text }));
  if (lines.length > cap) shown.push({ kind: "add", text: `… ${lines.length - cap} more lines` });
  return shown;
}

/**
 * A line diff of an edit, with the longest common subsequence as the unchanged part.
 * Past the cap the two sides are shown whole: a diff that big is not read line by line.
 */
export function editLines(before: string, after: string, cap = 400): DiffLine[] {
  const a = before.split("\n");
  const b = after.split("\n");
  if (a.length > cap || b.length > cap || a.length * b.length > 200_000) {
    return [
      ...a.slice(0, cap).map((text) => ({ kind: "del" as const, text })),
      ...b.slice(0, cap).map((text) => ({ kind: "add" as const, text })),
    ];
  }
  const lcs: number[][] = Array.from({ length: a.length + 1 }, () => Array<number>(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      lcs[i]![j] = a[i] === b[j] ? (lcs[i + 1]![j + 1] ?? 0) + 1 : Math.max(lcs[i + 1]![j] ?? 0, lcs[i]![j + 1] ?? 0);
    }
  }
  const out: DiffLine[] = [];
  let i = 0;
  let j = 0;
  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) {
      out.push({ kind: "same", text: a[i] ?? "" });
      i++;
      j++;
    } else if ((lcs[i + 1]![j] ?? 0) >= (lcs[i]![j + 1] ?? 0)) {
      out.push({ kind: "del", text: a[i] ?? "" });
      i++;
    } else {
      out.push({ kind: "add", text: b[j] ?? "" });
      j++;
    }
  }
  while (i < a.length) out.push({ kind: "del", text: a[i++] ?? "" });
  while (j < b.length) out.push({ kind: "add", text: b[j++] ?? "" });
  return out;
}

/** The diff an edit tool call describes, or null when it is not one. */
export function editDiff(tool: string, args: Record<string, unknown>): DiffLine[] | null {
  if (tool === "write_file" && typeof args.content === "string") return createdLines(args.content);
  if (tool === "edit_file" && typeof args.old === "string" && typeof args.new === "string") return editLines(args.old, args.new);
  return null;
}
