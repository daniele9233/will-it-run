import { Fragment, useState, type ReactNode } from "react";

import { t } from "../lib/i18n";
import { cx } from "./ui";

function CodeBlock({ code, language }: { code: string; language: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <figure className="my-1 min-w-0 overflow-hidden rounded-lg border border-line bg-panel">
      <figcaption className="flex items-center justify-between border-b border-line px-3 py-1 text-xs text-ink-3">
        <span>{language || t("Code")}</span>
        <button type="button" className="rounded px-2 py-1 hover:bg-raised" onClick={() => {
          void navigator.clipboard.writeText(code).then(() => setCopied(true)).catch(() => setCopied(false));
        }}>{copied ? t("Copied") : t("Copy code")}</button>
      </figcaption>
      <pre className="selectable overflow-x-auto px-3 py-2 font-mono text-xs leading-relaxed text-ink"><code>{code}</code></pre>
    </figure>
  );
}

/** Headings, lists, tables, **bold** and `code`: enough for the briefs and reviews the agents write. */
export function Markdown({ text }: { text: string }) {
  const inline = (line: string, key: string): ReactNode[] =>
    line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
      if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={`${key}-${i}`} className="font-semibold text-ink">{part.slice(2, -2)}</strong>;
      if (/^`[^`]+`$/.test(part)) return <code key={`${key}-${i}`} className="rounded bg-raised px-1 font-mono text-[0.92em] text-ink">{part.slice(1, -1)}</code>;
      return <Fragment key={`${key}-${i}`}>{part}</Fragment>;
    });
  const blocks: ReactNode[] = [];
  const lines = text.split("\n");
  for (let i = 0; i < lines.length; i++) {
    const line = (lines[i] ?? "").trimEnd();
    const fence = /^\s*(`{3,}|~{3,})\s*([^\s`~]*)/.exec(line);
    if (fence) {
      const start = i;
      const delimiter = fence[1] ?? "```";
      const code: string[] = [];
      while (++i < lines.length) {
        const next = lines[i] ?? "";
        const closing = next.trim();
        if (closing.length >= delimiter.length && [...closing].every((character) => character === delimiter[0])) break;
        code.push(next);
      }
      blocks.push(<CodeBlock key={start} code={code.join("\n")} language={fence[2] ?? ""} />);
      continue;
    }
    if (line.trim().startsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && (lines[i] ?? "").trim().startsWith("|")) {
        const cells = (lines[i] ?? "").trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        if (!cells.every((c) => /^:?-{2,}:?$/.test(c))) rows.push(cells);
        i++;
      }
      i--;
      const [head, ...body] = rows;
      blocks.push(
        <div key={`t${i}`} className="my-1 overflow-x-auto rounded-md border border-line">
          <table className="w-full border-collapse text-left text-[11.5px]">
            {head && (
              <thead className="bg-raised text-ink-2">
                <tr>{head.map((c, j) => <th key={j} className="px-2 py-1 font-medium whitespace-nowrap">{inline(c, `th${i}${j}`)}</th>)}</tr>
              </thead>
            )}
            <tbody>
              {body.map((r, k) => (
                <tr key={k} className="border-t border-line align-top">
                  {r.map((c, j) => <td key={j} className="px-2 py-1 text-ink-2">{inline(c, `td${i}${k}${j}`)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
      continue;
    }
    if (!line.trim()) {
      blocks.push(<div key={i} className="h-1.5" />);
      continue;
    }
    const heading = /^(#{1,4})\s+(.*)$/.exec(line);
    if (heading) {
      const level = heading[1]?.length ?? 2;
      blocks.push(<div key={i} className={cx("font-semibold text-ink", level <= 1 ? "mt-1 text-[17px]" : level === 2 ? "mt-3 text-[14.5px]" : "mt-2 text-[13px]")}>{inline(heading[2] ?? "", `h${i}`)}</div>);
      continue;
    }
    const bullet = /^(\s*)(?:[-*•]|\d+[.)])\s+(.*)$/.exec(line);
    if (bullet) {
      blocks.push(
        <div key={i} className="grid grid-cols-[12px_1fr] gap-1" style={{ paddingLeft: Math.min(24, (bullet[1]?.length ?? 0) * 6) }}>
          <span className="text-ink-3">·</span>
          <span>{inline(bullet[2] ?? "", `b${i}`)}</span>
        </div>,
      );
      continue;
    }
    blocks.push(<div key={i}>{inline(line, `p${i}`)}</div>);
  }
  return <div className="selectable grid gap-1 font-sans text-[13px] leading-relaxed text-ink-2">{blocks}</div>;
}
