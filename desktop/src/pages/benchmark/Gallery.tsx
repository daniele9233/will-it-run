import { useMemo, useState } from "react";

import { Collapsible, Note, Select, cx } from "../../components/ui";
import { api } from "../../lib/api";
import {
  AREA_LABEL,
  AREA_ORDER,
  type BenchReport,
  type BenchResult,
  type TaskRow,
  label,
  percent,
  RESULT_STATUS_LABEL,
  RESULT_STATUS_TONE,
} from "../../lib/benchmark";
import { errorMessage } from "../../lib/hooks";
import { t } from "../../lib/i18n";
import { useApp } from "../../lib/store";
import { ArtifactBody, ScoreBadge, VoteStars } from "./Artifacts";
import { Lightbox } from "./Media";

function Expected({ task }: { task: TaskRow }) {
  const expected = task.spec.expected;
  if (expected === undefined || expected === null || expected === "") return null;
  return (
    <div className="rounded-md bg-bg p-2 text-2xs">
      <span className="font-medium text-ink-3">{t("Expected")}: </span>
      <span className="font-mono text-ink-2">{typeof expected === "string" ? expected : JSON.stringify(expected)}</span>
    </div>
  );
}

export function Gallery({ report, onReport }: { report: BenchReport; onReport: (report: BenchReport) => void }) {
  const toast = useApp((s) => s.toast);
  const tasks = report.tasks;
  const firstWithResult = useMemo(() => {
    const keys = Object.keys(report.results);
    const any = keys.flatMap((model) => Object.keys(report.results[model] ?? {}));
    return tasks.find((task) => any.includes(task.key))?.key ?? tasks[0]?.key ?? "";
  }, [report.results, tasks]);
  const [selected, setSelected] = useState<string>(firstWithResult);
  const [saving, setSaving] = useState<string | null>(null);
  const [lightbox, setLightbox] = useState<{ path: string; alt: string } | null>(null);
  const currentKey = tasks.some((task) => task.key === selected) ? selected : firstWithResult;
  const task = tasks.find((item) => item.key === currentKey);
  const sessionId = report.session.id;

  const vote = async (modelKey: string, taskKey: string, value: number | null) => {
    const key = `${modelKey}::${taskKey}`;
    setSaving(key);
    try {
      const reply = await api.patch<{ ok: boolean; report: BenchReport }>(`/api/benchmark/sessions/${sessionId}/vote`, {
        model: modelKey,
        task: taskKey,
        vote: value,
      });
      onReport(reply.report);
    } catch (err) {
      toast({ tone: "bad", title: t("The vote was not saved"), body: errorMessage(err) });
    } finally {
      setSaving(null);
    }
  };

  if (!task) return <div className="p-6"><Note>{t("This session has no tasks.")}</Note></div>;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-7 py-3">
        <div className="w-[min(420px,100%)]">
          <Select value={task.key} onChange={(event) => setSelected(event.target.value)} aria-label={t("Test")}>
            {AREA_ORDER.map((area) => {
              const group = tasks.filter((item) => item.area === area);
              if (!group.length) return null;
              return (
                <optgroup key={area} label={label(AREA_LABEL, area)}>
                  {group.map((item) => (
                    <option key={item.key} value={item.key}>
                      {item.title}
                    </option>
                  ))}
                </optgroup>
              );
            })}
          </Select>
        </div>
        <span className="text-xs text-ink-3">{label(AREA_LABEL, task.area)}</span>
        <span className="text-xs text-ink-3">
          {t("About {m} minutes' budget per model", { m: Math.max(1, Math.round(task.timeout_s / 60)) })}
        </span>
      </div>
      <div className="border-b border-line px-7 py-3">
        <Collapsible title={t("What this test asks")}>
          <p className="mb-2 whitespace-pre-wrap text-xs text-ink-2">{task.prompt}</p>
          <Expected task={task} />
        </Collapsible>
        <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-ink-3">
          <span>{t("Vote 1 to 5 stars what you see: the result's score is the mean of the automatic checks and your vote, when both exist.")}</span>
        </div>
      </div>
      <div className="min-h-0 flex-1 overflow-auto px-7 py-5">
        <div className="grid items-start gap-4" style={{ gridTemplateColumns: `repeat(${Math.max(1, report.models.length)}, minmax(320px, 1fr))` }}>
          {report.models.map((model) => {
            const result: BenchResult | undefined = report.results[model.key]?.[task.key];
            const savingThis = saving === `${model.key}::${task.key}`;
            return (
              <section key={model.key} className="grid min-w-0 gap-3 rounded-lg border border-line bg-surface p-4">
                <header className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h3 className="truncate text-sm font-semibold" title={model.label}>
                      {model.label}
                    </h3>
                    <p className="text-2xs text-ink-3">{model.cloud ? t("Cloud") : t("Local")}</p>
                  </div>
                  {result && <ScoreBadge result={result} />}
                </header>
                {!result && <p className="text-xs text-ink-3">{t("Not run yet.")}</p>}
                {result && (
                  <>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-2xs text-ink-3">
                        {t("Automatic {value}", { value: percent(result.auto_score) })}
                        {result.effective !== null && result.manual_vote !== null
                          ? ` · ${t("with your vote")}: ${percent(result.effective)}`
                          : ""}
                      </span>
                      {result.status !== "skipped" && result.status !== "error" && (
                        <VoteStars value={result.manual_vote} disabled={savingThis} onChange={(value) => void vote(model.key, task.key, value)} />
                      )}
                    </div>
                    {task.kind.startsWith("vision") && result.answer && (
                      <div className="rounded-md border border-line bg-bg p-2.5">
                        <div className="mb-1 text-2xs font-medium text-ink-3">{t("Model answer")}</div>
                        <p className="whitespace-pre-wrap text-sm text-ink">{result.answer}</p>
                      </div>
                    )}
                    <ArtifactBody
                      sessionId={sessionId}
                      task={task}
                      result={result}
                      onEnlarge={(path, alt) => setLightbox({ path, alt })}
                    />
                    {result.error && <Note tone="bad">{result.error}</Note>}
                    {result.status === "manual" && (
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-2xs text-ink-3">{t(RESULT_STATUS_LABEL[result.status] ?? result.status)}</span>
                      </div>
                    )}
                  </>
                )}
              </section>
            );
          })}
        </div>
      </div>
      <Lightbox
        sessionId={sessionId}
        path={lightbox?.path ?? null}
        alt={lightbox?.alt ?? ""}
        onClose={() => setLightbox(null)}
      />
    </div>
  );
}

export function TaskStatusDot({ status }: { status: string | undefined }) {
  const tone = status ? RESULT_STATUS_TONE[status] ?? "off" : "off";
  return <span className={cx("inline-block h-2 w-2 rounded-full", tone === "ok" ? "bg-ok" : tone === "bad" ? "bg-bad" : tone === "warn" ? "bg-warn" : tone === "accent" ? "bg-accent" : "bg-off")} aria-hidden />;
}
