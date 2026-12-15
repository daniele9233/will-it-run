import { Pause, Play, SkipBack, SkipForward, Star } from "lucide-react";
import { useEffect, useState } from "react";

import { Badge, Button, Collapsible, Note, cx } from "../../components/ui";
import {
  type AgentStep,
  type BenchArtifacts,
  type BenchResult,
  type Box,
  type InputAsset,
  type TaskRow,
  type Verdict,
  RESULT_STATUS_LABEL,
  RESULT_STATUS_TONE,
  fileUrl,
  methodLabel,
} from "../../lib/benchmark";
import { t } from "../../lib/i18n";
import { BenchImage, downloadSessionFile, useBlob } from "./Media";

const REASON_LABEL: Record<string, string> = {
  model_cannot_see: t("This model cannot see pictures."),
  model_has_no_tools: t("This model is not marked as supporting tool calls."),
  blender_missing: t("Blender was not found. Set it in the Benchmark settings."),
  browser_missing: t("The browser engine is not ready: prepare it from the Clone a site page, or press Prepare browser in the settings."),
  node_missing: t("Node.js was not found."),
  ffmpeg_not_found: t("FFmpeg is needed to sample the frames of a video."),
  asset_missing: t("The test asset could not be made."),
  timeout: t("The time limit was reached."),
  blender_timeout: t("The Blender script did not finish in time."),
  blender_script_error: t("The Blender script raised an error."),
  checks_failed: t("No check passed."),
  passed: t("All checks passed."),
  partial: t("Some checks passed."),
  needs_review: t("A person has to judge this result."),
  no_html: t("The reply held no HTML."),
  no_code: t("The reply held no code."),
  tests_not_run: t("The tests did not run."),
  code_timeout: t("The tests did not finish in time."),
  browser_failed: t("The browser could not open the result."),
  video_frames_missing: t("No frames could be read from the video."),
  agent_did_not_finish: t("The agent did not finish within its step budget."),
  error: t("The run itself failed."),
};

export function reasonText(reason: string | undefined): string {
  if (!reason) return "";
  return REASON_LABEL[reason] ?? reason.replaceAll("_", " ");
}

function pretty(value: unknown): string {
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

export function ScoreBadge({ result }: { result: BenchResult }) {
  const tone = RESULT_STATUS_TONE[result.status] ?? "off";
  return <Badge tone={tone}>{t(RESULT_STATUS_LABEL[result.status] ?? result.status)}</Badge>;
}

export function VoteStars({
  value,
  onChange,
  disabled = false,
}: {
  value: number | null;
  onChange: (vote: number | null) => void;
  disabled?: boolean;
}) {
  return (
    <div className="flex items-center gap-1" role="group" aria-label={t("Your visual vote")}>
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          disabled={disabled}
          aria-label={value === n ? t("Remove the {n}-star vote", { n }) : t("Give {n} stars", { n })}
          title={t("Give {n} stars", { n })}
          onClick={() => onChange(value === n ? null : n)}
          className="inline-flex h-6 w-6 items-center justify-center rounded-sm hover:bg-raised disabled:opacity-40"
        >
          <Star size={14} className={value !== null && n <= value ? "fill-warn text-warn" : "text-line-strong"} aria-hidden />
        </button>
      ))}
      {value !== null && (
        <button type="button" disabled={disabled} onClick={() => onChange(null)} className="ml-1 text-2xs text-ink-3 hover:text-ink disabled:opacity-40">
          {t("Clear")}
        </button>
      )}
    </div>
  );
}

function VerdictDetails({ verdict }: { verdict: Verdict }) {
  const checks = verdict.checks ?? [];
  return (
    <div className="grid gap-1.5 text-xs">
      {verdict.reason && <p className="text-ink-2">{reasonText(verdict.reason)}</p>}
      {verdict.method && <p className="text-2xs text-ink-3">{t("Checked by: {method}", { method: methodLabel(verdict.method) })}</p>}
      {checks.length > 0 && (
        <ul className="grid gap-1">
          {checks.map((item) => (
            <li key={item.name} className="flex items-start gap-1.5">
              <span className={item.ok ? "text-ok" : "text-bad"} aria-hidden>
                {item.ok ? "✓" : "✗"}
              </span>
              <span className="min-w-0 break-words text-ink-2">
                <span className="font-mono text-2xs">{item.name}</span>
                {item.detail ? <span className="text-ink-3"> · {item.detail}</span> : null}
              </span>
            </li>
          ))}
        </ul>
      )}
      {verdict.detail && <p className="max-h-40 overflow-y-auto rounded-md bg-bg p-2 font-mono text-2xs text-ink-3">{verdict.detail}</p>}
    </div>
  );
}

/** An image with boxes drawn over it. Coordinates are in pixels of the original picture. */
function ImageWithBoxes({
  sessionId,
  path,
  alt,
  boxes,
  onEnlarge,
}: {
  sessionId: string;
  path: string;
  alt: string;
  boxes: Box[];
  onEnlarge?: () => void;
}) {
  const url = useBlob(fileUrl(sessionId, path));
  const [size, setSize] = useState<{ width: number; height: number } | null>(null);
  if (!url) {
    return <div className="grid min-h-32 place-content-center rounded-md border border-line bg-bg text-xs text-ink-3">{t("Loading image…")}</div>;
  }
  return (
    <div className="relative inline-block max-w-full">
      <img
        src={url}
        alt={alt}
        className="h-auto max-w-full cursor-zoom-in rounded-md border border-line"
        onLoad={(event) => setSize({ width: event.currentTarget.naturalWidth, height: event.currentTarget.naturalHeight })}
        onClick={onEnlarge}
      />
      {size &&
        boxes.map((item, index) => {
          const [x = 0, y = 0, width = 0, height = 0] = item.box;
          if (!size.width || !size.height) return null;
          return (
            <div
              key={`${item.label}-${index}`}
              className={cx(
                "pointer-events-none absolute border-2",
                item.label === "expected" ? "border-ok" : "border-accent",
              )}
              style={{
                left: `${(x / size.width) * 100}%`,
                top: `${(y / size.height) * 100}%`,
                width: `${(width / size.width) * 100}%`,
                height: `${(height / size.height) * 100}%`,
              }}
            >
              <span
                className={cx(
                  "absolute -top-5 left-0 rounded-sm px-1 text-2xs text-bg",
                  item.label === "expected" ? "bg-ok" : "bg-accent",
                )}
              >
                {item.label === "expected" ? t("Expected") : t("Model")}
              </span>
            </div>
          );
        })}
    </div>
  );
}

function inputAssets(task: TaskRow, artifacts: BenchArtifacts): InputAsset[] {
  if (artifacts.inputs && artifacts.inputs.length) return artifacts.inputs;
  const fromSpec = task.spec.inputs;
  return Array.isArray(fromSpec) ? (fromSpec as InputAsset[]) : [];
}

function BlenderArtifacts({ sessionId, artifacts, onEnlarge }: { sessionId: string; artifacts: BenchArtifacts; onEnlarge: (path: string, alt: string) => void }) {
  const renders = artifacts.renders ?? [];
  const stats = artifacts.stats ?? {};
  return (
    <div className="grid gap-3">
      {renders.length > 0 && (
        <div className="grid grid-cols-3 gap-2">
          {renders.map((render) => (
            <figure key={render.name} className="grid gap-1">
              <BenchImage sessionId={sessionId} path={render.path} alt={render.name} className="h-auto w-full rounded-md border border-line bg-bg" onClick={() => onEnlarge(render.path, render.name)} />
              <figcaption className="text-2xs text-ink-3">{render.name}</figcaption>
            </figure>
          ))}
        </div>
      )}
      {(artifacts.render_notes ?? []).length > 0 && (
        <ul className="grid gap-0.5 text-2xs text-ink-3">
          {(artifacts.render_notes ?? []).map((line) => (
            <li key={line}>· {line}</li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap gap-1.5 text-2xs text-ink-3">
        {stats.objects !== undefined && <span>{t("{n} objects", { n: Number(stats.objects) })}</span>}
        {stats.vertices !== undefined && <span>· {t("{n} vertices", { n: Number(stats.vertices) })}</span>}
        {stats.materials !== undefined && <span>· {t("{n} materials", { n: Number(stats.materials) })}</span>}
      </div>
      {artifacts.blend && (
        <div>
          <Button
            size="sm"
            onClick={() => void downloadSessionFile(sessionId, artifacts.blend ?? "", "scene.blend").catch(() => undefined)}
          >
            {t("Save the .blend")}
          </Button>
        </div>
      )}
      {artifacts.script && (
        <Collapsible title={t("The script the model wrote")}>
          <pre className="max-h-72 overflow-auto whitespace-pre-wrap rounded-md bg-bg p-2 font-mono text-2xs text-ink-2">{artifacts.script}</pre>
        </Collapsible>
      )}
    </div>
  );
}

function AgentReplay({
  sessionId,
  steps,
  onEnlarge,
}: {
  sessionId: string;
  steps: AgentStep[];
  onEnlarge: (path: string, alt: string) => void;
}) {
  const frames = steps
    .map((step, index) => ({ step, index }))
    .filter((item) => Boolean(item.step.screenshot));
  const [position, setPosition] = useState(0);
  const [playing, setPlaying] = useState(false);
  useEffect(() => {
    setPosition((current) => Math.min(current, Math.max(0, frames.length - 1)));
  }, [frames.length]);
  useEffect(() => {
    if (!playing || frames.length < 2) return;
    if (position >= frames.length - 1) {
      setPlaying(false);
      return;
    }
    const timer = window.setTimeout(() => setPosition((current) => Math.min(current + 1, frames.length - 1)), 1200);
    return () => window.clearTimeout(timer);
  }, [playing, position, frames.length]);
  if (!frames.length) return null;
  const at = Math.min(position, frames.length - 1);
  const frame = frames[at];
  if (!frame) return null;
  const step = frame.step;
  const total = frames.length;
  const label = `${t("Step {n} of {total}", { n: at + 1, total })}${step.tool ? ` - #${step.round ?? frame.index + 1} ${step.tool}` : ""}`;
  const control = "inline-flex h-7 w-7 items-center justify-center rounded-md border border-line hover:bg-raised disabled:opacity-40";
  return (
    <section className="grid gap-2 rounded-md border border-line bg-bg p-2.5">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs">
          <span className="font-semibold">{t("Replay")}</span>
          <span className="font-mono text-2xs text-ink-3">{t("Step {n} of {total}", { n: at + 1, total })}</span>
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            className={control}
            aria-label={t("Previous step")}
            title={t("Previous step")}
            disabled={at <= 0}
            onClick={() => {
              setPlaying(false);
              setPosition(Math.max(0, at - 1));
            }}
          >
            <SkipBack size={13} aria-hidden />
          </button>
          <button
            type="button"
            className={control}
            aria-label={playing ? t("Pause replay") : t("Play replay")}
            title={playing ? t("Pause replay") : t("Play replay")}
            disabled={total < 2}
            onClick={() => {
              if (!playing && at >= total - 1) setPosition(0);
              setPlaying(!playing);
            }}
          >
            {playing ? <Pause size={13} aria-hidden /> : <Play size={13} aria-hidden />}
          </button>
          <button
            type="button"
            className={control}
            aria-label={t("Next step")}
            title={t("Next step")}
            disabled={at >= total - 1}
            onClick={() => {
              setPlaying(false);
              setPosition(Math.min(total - 1, at + 1));
            }}
          >
            <SkipForward size={13} aria-hidden />
          </button>
        </div>
      </div>
      {step.screenshot && (
        <BenchImage
          sessionId={sessionId}
          path={step.screenshot}
          alt={label}
          className="max-h-72 w-auto cursor-zoom-in rounded-md border border-line"
          onClick={() => onEnlarge(step.screenshot ?? "", label)}
        />
      )}
      <div className="flex flex-wrap items-center gap-2 text-2xs text-ink-3">
        <span className="font-mono text-ink-2">{label}</span>
        {step.error && <Badge tone="bad">{t("error")}</Badge>}
      </div>
      {step.result && (
        <p className="max-h-10 overflow-hidden whitespace-pre-wrap font-mono text-2xs text-ink-3">{step.result}</p>
      )}
      <div className="flex flex-wrap gap-1">
        {frames.map((frame, index) => (
          <button
            key={`${frame.index}-${index}`}
            type="button"
            aria-label={t("Step {n} of {total}", { n: index + 1, total })}
            title={frame.step.tool ?? t("Step {n} of {total}", { n: index + 1, total })}
            onClick={() => {
              setPlaying(false);
              setPosition(index);
            }}
            className={cx("h-1.5 w-5 rounded-full", index === at ? "bg-accent" : "bg-line-strong")}
          />
        ))}
      </div>
    </section>
  );
}

function AgentArtifacts({
  sessionId,
  artifacts,
  onEnlarge,
}: {
  sessionId: string;
  artifacts: BenchArtifacts;
  onEnlarge: (path: string, alt: string) => void;
}) {
  const steps = artifacts.steps ?? [];
  return (
    <div className="grid gap-3">
      {artifacts.prompt && <p className="rounded-md bg-bg p-2 text-2xs text-ink-3">{artifacts.prompt}</p>}
      {artifacts.final && (
        <div className="rounded-md border border-line bg-bg p-2.5">
          <div className="mb-1 text-2xs font-medium text-ink-3">{t("Final answer")}</div>
          <p className="whitespace-pre-wrap text-sm text-ink">{artifacts.final}</p>
        </div>
      )}
      <AgentReplay sessionId={sessionId} steps={steps} onEnlarge={onEnlarge} />
      {steps.length > 0 && (
        <ol className="grid gap-2">
          {steps.map((step, index) => (
            <AgentStepRow key={`${step.round ?? index}-${index}`} step={step} sessionId={sessionId} onEnlarge={onEnlarge} />
          ))}
        </ol>
      )}
      {artifacts.log_file && (
        <div>
          <Button
            size="sm"
            onClick={() => void downloadSessionFile(sessionId, artifacts.log_file ?? "", "agent_log.json").catch(() => undefined)}
          >
            {t("Save the step log")}
          </Button>
        </div>
      )}
    </div>
  );
}

function AgentStepRow({ step, sessionId, onEnlarge }: { step: AgentStep; sessionId: string; onEnlarge: (path: string, alt: string) => void }) {
  if (step.phase === "final") {
    return (
      <li className="rounded-md border border-line bg-bg p-2.5 text-sm whitespace-pre-wrap">{step.text ?? ""}</li>
    );
  }
  return (
    <li className="grid gap-1.5 rounded-md border border-line bg-bg p-2.5">
      <div className="flex items-center gap-2 text-xs">
        <span className="font-mono text-2xs text-ink-3">#{step.round ?? "?"}</span>
        <span className="font-mono font-medium">{step.tool ?? t("tool")}</span>
        {step.error && <Badge tone="bad">{t("error")}</Badge>}
      </div>
      {step.arguments !== undefined && (
        <pre className="max-h-32 overflow-auto whitespace-pre-wrap rounded-sm bg-surface p-1.5 font-mono text-2xs text-ink-2">{pretty(step.arguments)}</pre>
      )}
      {step.result && <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded-sm bg-surface p-1.5 font-mono text-2xs text-ink-2">{step.result}</pre>}
      {step.screenshot && (
        <BenchImage
          sessionId={sessionId}
          path={step.screenshot}
          alt={t("Screenshot of step {n}", { n: step.round ?? "?" })}
          className="max-h-44 w-auto cursor-zoom-in rounded-md border border-line"
          onClick={() => onEnlarge(step.screenshot ?? "", t("Screenshot of step {n}", { n: step.round ?? "?" }))}
        />
      )}
    </li>
  );
}

function VisionArtifacts({
  sessionId,
  task,
  artifacts,
  verdict,
  onEnlarge,
}: {
  sessionId: string;
  task: TaskRow;
  artifacts: BenchArtifacts;
  verdict: Verdict;
  onEnlarge: (path: string, alt: string) => void;
}) {
  const inputs = inputAssets(task, artifacts);
  const boxes = verdict.boxes ?? artifacts.boxes ?? [];
  return (
    <div className="grid gap-3">
      {inputs.length > 0 && (
        <div className={cx("grid gap-2", inputs.length > 1 ? "grid-cols-2 sm:grid-cols-3" : "grid-cols-1")}>
          {inputs.map((input, index) => {
            const name = input.name ?? t("Input image");
            if (!input.path) return null;
            return (
              <figure key={`${input.path}-${index}`} className="grid gap-1">
                {boxes.length > 0 ? (
                  <ImageWithBoxes
                    sessionId={sessionId}
                    path={input.path}
                    alt={name}
                    boxes={boxes}
                    onEnlarge={() => onEnlarge(input.path ?? "", name)}
                  />
                ) : (
                  <BenchImage
                    sessionId={sessionId}
                    path={input.path}
                    alt={name}
                    className="h-auto w-full cursor-zoom-in rounded-md border border-line bg-bg"
                    onClick={() => onEnlarge(input.path ?? "", name)}
                  />
                )}
                <figcaption className="text-2xs text-ink-3">{name}</figcaption>
              </figure>
            );
          })}
        </div>
      )}
      {verdict.expected !== undefined && (
        <div className="rounded-md bg-bg p-2 text-2xs">
          <span className="font-medium text-ink-3">{t("Expected")}: </span>
          <span className="font-mono text-ink-2">{pretty(verdict.expected)}</span>
        </div>
      )}
    </div>
  );
}

function DesignArtifacts({
  sessionId,
  task,
  artifacts,
  onEnlarge,
}: {
  sessionId: string;
  task: TaskRow;
  artifacts: BenchArtifacts;
  onEnlarge: (path: string, alt: string) => void;
}) {
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewWidth, setPreviewWidth] = useState<"desktop" | "mobile">("desktop");
  const inputs = inputAssets(task, artifacts);
  const screenshots = artifacts.screenshots ?? {};
  const errors = (artifacts.console ?? []).filter((message) => message.type === "error" || message.type === "pageerror");
  return (
    <div className="grid gap-3">
      {inputs.length > 0 && (
        <div>
          <div className="mb-1 text-2xs font-medium text-ink-3">{t("Reference")}</div>
          <div className="grid grid-cols-1 gap-2">
            {inputs.map((input, index) =>
              input.path ? (
                <BenchImage
                  key={`${input.path}-${index}`}
                  sessionId={sessionId}
                  path={input.path}
                  alt={input.name ?? t("Reference")}
                  className="h-auto max-h-64 w-full cursor-zoom-in rounded-md border border-line bg-bg object-contain"
                  onClick={() => onEnlarge(input.path ?? "", input.name ?? t("Reference"))}
                />
              ) : null,
            )}
          </div>
        </div>
      )}
      {(screenshots.desktop || screenshots.mobile) && (
        <div className="grid grid-cols-2 gap-2">
          {screenshots.desktop && (
            <figure className="grid gap-1">
              <BenchImage
                sessionId={sessionId}
                path={screenshots.desktop}
                alt={t("Desktop screenshot")}
                className="h-auto w-full cursor-zoom-in rounded-md border border-line bg-bg"
                onClick={() => onEnlarge(screenshots.desktop ?? "", t("Desktop screenshot"))}
              />
              <figcaption className="text-2xs text-ink-3">{t("Desktop 1440 px")}</figcaption>
            </figure>
          )}
          {screenshots.mobile && (
            <figure className="grid gap-1">
              <BenchImage
                sessionId={sessionId}
                path={screenshots.mobile}
                alt={t("Mobile screenshot")}
                className="h-auto w-full cursor-zoom-in rounded-md border border-line bg-bg"
                onClick={() => onEnlarge(screenshots.mobile ?? "", t("Mobile screenshot"))}
              />
              <figcaption className="text-2xs text-ink-3">{t("Mobile 390 px")}</figcaption>
            </figure>
          )}
        </div>
      )}
      {errors.length > 0 && (
        <Note tone="bad">
          <ul className="grid gap-0.5 font-mono text-2xs">
            {errors.slice(0, 6).map((message, index) => (
              <li key={index}>{message.text}</li>
            ))}
          </ul>
        </Note>
      )}
      {(artifacts.external ?? []).length > 0 && (
        <p className="text-2xs text-warn">{t("External requests: {list}", { list: (artifacts.external ?? []).slice(0, 3).join(", ") })}</p>
      )}
      {artifacts.html && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" onClick={() => setPreviewOpen(!previewOpen)}>
              {previewOpen ? t("Close preview") : t("Open interactive preview")}
            </Button>
            {previewOpen && (
              <div className="flex items-center gap-1 text-2xs text-ink-3">
                <button type="button" className={previewWidth === "desktop" ? "text-ink underline" : ""} onClick={() => setPreviewWidth("desktop")}>
                  {t("Desktop")}
                </button>
                <button type="button" className={previewWidth === "mobile" ? "text-ink underline" : ""} onClick={() => setPreviewWidth("mobile")}>
                  {t("Mobile")}
                </button>
              </div>
            )}
          </div>
          {previewOpen && (
            <div className="max-h-[560px] overflow-auto rounded-md border border-line bg-white">
              <iframe
                title={t("Interactive preview")}
                srcDoc={artifacts.html}
                sandbox="allow-scripts allow-forms"
                className="h-[540px] border-0 bg-white"
                style={{ width: previewWidth === "mobile" ? 390 : "100%" }}
              />
            </div>
          )}
        </>
      )}
      {artifacts.html && (
        <Collapsible title={t("The HTML the model wrote")}>
          <pre className="max-h-72 overflow-auto whitespace-pre-wrap rounded-md bg-bg p-2 font-mono text-2xs text-ink-2">{artifacts.html}</pre>
        </Collapsible>
      )}
      {artifacts.html && (
        <div>
          <Button
            size="sm"
            onClick={() => {
              const blob = new Blob([artifacts.html ?? ""], { type: "text/html" });
              const url = URL.createObjectURL(blob);
              const anchor = document.createElement("a");
              anchor.href = url;
              anchor.download = "index.html";
              anchor.click();
              window.setTimeout(() => URL.revokeObjectURL(url), 1000);
            }}
          >
            {t("Save the HTML")}
          </Button>
        </div>
      )}
    </div>
  );
}

function CodeArtifacts({ artifacts, verdict }: { artifacts: BenchArtifacts; verdict: Verdict }) {
  const code = artifacts.code ?? "";
  const tests = verdict.checks ?? [];
  return (
    <div className="grid gap-3">
      {tests.length > 0 && (
        <ul className="grid gap-1 text-2xs">
          {tests.map((item) => (
            <li key={item.name} className="flex gap-1.5">
              <span className={item.ok ? "text-ok" : "text-bad"}>{item.ok ? "✓" : "✗"}</span>
              <span className="font-mono text-ink-2">{item.name}</span>
              {item.detail && <span className="text-ink-3">{item.detail}</span>}
            </li>
          ))}
        </ul>
      )}
      {code && (
        <Collapsible title={t("The code the model wrote")} defaultOpen>
          <pre className="max-h-80 overflow-auto whitespace-pre-wrap rounded-md bg-bg p-2 font-mono text-2xs text-ink-2">{code}</pre>
        </Collapsible>
      )}
      {(artifacts.stdout || artifacts.stderr) && (
        <Collapsible title={t("Test output")}>
          <pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded-md bg-bg p-2 font-mono text-2xs text-ink-3">
            {(artifacts.stdout || "") + "\n" + (artifacts.stderr || "")}
          </pre>
        </Collapsible>
      )}
    </div>
  );
}

export function ArtifactBody({
  sessionId,
  task,
  result,
  onEnlarge,
}: {
  sessionId: string;
  task: TaskRow;
  result: BenchResult | undefined;
  onEnlarge: (path: string, alt: string) => void;
}) {
  if (!result) return <p className="text-xs text-ink-3">{t("Not run yet.")}</p>;
  const artifacts = result.artifacts ?? {};
  const verdict = result.verdict ?? { status: result.status };
  if (result.status === "skipped" || result.status === "error") {
    return (
      <div className="grid gap-2">
        <ScoreBadge result={result} />
        <VerdictDetails verdict={verdict} />
      </div>
    );
  }
  return (
    <div className="grid gap-3">
      {result.status === "manual" && <ScoreBadge result={result} />}
      <VerdictDetails verdict={verdict} />
      {result.status === "manual" && <p className="text-xs text-ink-3">{t("Use the stars above to score this result yourself.")}</p>}
      {task.kind.startsWith("blender") && <BlenderArtifacts sessionId={sessionId} artifacts={artifacts} onEnlarge={onEnlarge} />}
      {task.kind.startsWith("agent") && <AgentArtifacts sessionId={sessionId} artifacts={artifacts} onEnlarge={onEnlarge} />}
      {task.kind.startsWith("vision") && <VisionArtifacts sessionId={sessionId} task={task} artifacts={artifacts} verdict={verdict} onEnlarge={onEnlarge} />}
      {task.kind.startsWith("design") && <DesignArtifacts sessionId={sessionId} task={task} artifacts={artifacts} onEnlarge={onEnlarge} />}
      {task.kind.startsWith("code") && <CodeArtifacts artifacts={artifacts} verdict={verdict} />}
    </div>
  );
}
