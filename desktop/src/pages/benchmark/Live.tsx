import { Badge, Note, ProgressBar } from "../../components/ui";
import {
  type AgentStep,
  type BenchReport,
  MODEL_STATUS_LABEL,
  type ResultStatus,
  RESULT_STATUS_LABEL,
  RESULT_STATUS_TONE,
  SESSION_STATUS_LABEL,
  SESSION_STATUS_TONE,
  taskTitle,
} from "../../lib/benchmark";
import { t } from "../../lib/i18n";
import { BenchImage } from "./Media";

export interface LiveStep extends AgentStep {
  session_id?: string;
  model?: string;
  task?: string;
  phase?: string;
  title?: string;
  status?: string;
  text?: string;
}

export function LiveView({
  report,
  steps,
  deltas,
}: {
  report: BenchReport;
  steps: LiveStep[];
  deltas: Record<string, string>;
}) {
  const total = report.session.total;
  const done = report.session.done;
  const session = report.session;
  const modelLabel = (key: string) => report.models.find((model) => model.key === key)?.label ?? key;
  const recent = [...steps].reverse().slice(0, 40);
  const latestByModel = new Map<string, LiveStep>();
  for (const step of steps) {
    if (step.model) latestByModel.set(step.model, step);
  }
  return (
    <div className="min-h-0 flex-1 overflow-y-auto px-7 py-6">
      <div className="grid max-w-[1180px] gap-5">
        <section className="rounded-lg border border-line bg-surface p-4">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm">
              <Badge tone={SESSION_STATUS_TONE[session.status] ?? "off"}>{t(SESSION_STATUS_LABEL[session.status] ?? session.status)}</Badge>
              <span className="text-ink-2">{t("{done} of {total} tests have a result", { done, total })}</span>
            </div>
            <span className="text-xs text-ink-3">{session.note || ""}</span>
          </div>
          <ProgressBar value={total > 0 ? done / total : 0} />
          {Boolean(session.settings.live) && (
            <div className="mt-3">
              <Note tone="accent">{t("Live watch is on: the browser and Blender windows open on this PC while their tests run.")}</Note>
            </div>
          )}
          {session.status === "pausing" && (
            <div className="mt-3">
              <Note tone="warn">{t("Pausing: the current test stops and is rerun on resume. Tests already done are kept.")}</Note>
            </div>
          )}
        </section>
        <section className="grid gap-3" style={{ gridTemplateColumns: `repeat(${Math.max(1, report.models.length)}, minmax(260px, 1fr))` }}>
          {report.models.map((model) => {
            const latest = latestByModel.get(model.key);
            return (
              <div key={model.key} className="grid gap-2 rounded-lg border border-line bg-surface p-4">
                <div className="flex items-start justify-between gap-2">
                  <span className="truncate text-sm font-semibold">{model.label}</span>
                  <Badge tone={model.status === "running" ? "accent" : model.status === "failed" ? "bad" : model.status === "done" ? "ok" : "off"}>
                    {t(MODEL_STATUS_LABEL[model.status] ?? model.status)}
                  </Badge>
                </div>
                <div className="text-xs text-ink-3">
                  {model.summary.results} / {report.tasks.length} {t("tests with a result")}
                </div>
                {latest?.task && (
                  <div className="text-xs text-ink-2">
                    {latest.phase === "final" ? t("Finishing: {task}", { task: taskTitle(report, latest.task) }) : t("Working on: {task}", { task: taskTitle(report, latest.task) })}
                  </div>
                )}
                {model.error && <p className="text-xs text-bad">{model.error}</p>}
                <div className="max-h-32 overflow-y-auto rounded-md bg-bg p-2 font-mono text-2xs whitespace-pre-wrap text-ink-2">
                  {(deltas[model.key] ?? "").slice(-1200) || (latest ? "" : t("Waiting for the first step…"))}
                </div>
              </div>
            );
          })}
        </section>
        <section className="grid gap-2">
          <h2 className="text-sm font-semibold">{t("Live steps")}</h2>
          {recent.length === 0 && <Note>{t("Steps appear here as the model calls its tools. The complete replay is kept with each result.")}</Note>}
          {recent.map((step, index) => (
            <div key={`${step.round ?? "x"}-${index}`} className="grid gap-1.5 rounded-lg border border-line bg-surface p-3">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="font-medium">{step.model ? modelLabel(step.model) : ""}</span>
                <span className="text-ink-3">· {step.task ? taskTitle(report, step.task) : ""}</span>
                {step.status && (
                  <Badge tone={RESULT_STATUS_TONE[(step.status as ResultStatus) ?? "pending"] ?? "off"}>
                    {t(RESULT_STATUS_LABEL[step.status] ?? step.status)}
                  </Badge>
                )}
                {step.tool && <span className="font-mono text-2xs text-ink-2">{step.tool}</span>}
                {step.round !== undefined && <span className="font-mono text-2xs text-ink-3">#{step.round}</span>}
              </div>
              {step.title && <p className="text-2xs text-ink-3">{step.title}</p>}
              {step.arguments !== undefined && (
                <pre className="max-h-24 overflow-auto whitespace-pre-wrap rounded-sm bg-bg p-1.5 font-mono text-2xs text-ink-2">
                  {JSON.stringify(step.arguments, null, 1)}
                </pre>
              )}
              {(step.result || step.text) && (
                <pre className="max-h-36 overflow-auto whitespace-pre-wrap rounded-sm bg-bg p-1.5 font-mono text-2xs text-ink-2">
                  {(step.result || step.text || "").slice(0, 1600)}
                </pre>
              )}
              {step.screenshot && step.task && step.model && (
                <BenchImage
                  sessionId={report.session.id}
                  path={step.screenshot}
                  alt={t("Live screenshot")}
                  className="max-h-56 w-auto rounded-md border border-line"
                />
              )}
              {step.status === "skipped" && <p className="text-2xs text-ink-3">{t("Skipped, not counted.")}</p>}
            </div>
          ))}
        </section>
      </div>
    </div>
  );
}
