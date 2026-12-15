import { Pause, Play, RefreshCw, Square, Trash2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { Badge, Button, Note, SkeletonRows, Tabs } from "../../components/ui";
import { api, ApiError } from "../../lib/api";
import {
  type BenchReport,
  SESSION_STATUS_LABEL,
  SESSION_STATUS_TONE,
  canResumeReport,
  formatDuration,
} from "../../lib/benchmark";
import { timeAgo } from "../../lib/format";
import { errorMessage, useBus, useInterval } from "../../lib/hooks";
import { t } from "../../lib/i18n";
import { useApp } from "../../lib/store";
import { Gallery } from "./Gallery";
import { LiveView, type LiveStep } from "./Live";
import { Ranking } from "./Ranking";

type Tab = "live" | "gallery" | "ranking";

const ACTIVE = new Set(["queued", "running", "pausing", "stopping"]);

export function SessionView({
  sessionId,
  onGone,
  onChanged,
}: {
  sessionId: string;
  onGone: () => void;
  onChanged: () => void;
}) {
  const toast = useApp((s) => s.toast);
  const [report, setReport] = useState<BenchReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("live");
  const [steps, setSteps] = useState<LiveStep[]>([]);
  const [deltas, setDeltas] = useState<Record<string, string>>({});
  const [busyAction, setBusyAction] = useState(false);
  const [resumeConsent, setResumeConsent] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const pending = useRef<number | null>(null);
  const chosenTab = useRef(false);
  const loadedOnce = useRef(false);

  const load = useCallback(async () => {
    try {
      const next = await api.get<BenchReport>(`/api/benchmark/sessions/${sessionId}`);
      setReport(next);
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) onGone();
      else setError(errorMessage(err));
    }
  }, [sessionId, onGone]);

  useEffect(() => {
    loadedOnce.current = false;
    chosenTab.current = false;
    setReport(null);
    setSteps([]);
    setDeltas({});
    setResumeConsent(false);
    setConfirmDelete(false);
    setTab("live");
    void load();
  }, [load]);

  const soon = useCallback(() => {
    if (pending.current !== null) return;
    pending.current = window.setTimeout(() => {
      pending.current = null;
      void load();
    }, 350);
  }, [load]);

  const isActive = report ? ACTIVE.has(report.session.status) : true;
  useInterval(() => void load(), isActive ? 2500 : null);

  useBus("benchmark.session", (event) => {
    if (event.data.session_id !== sessionId) return;
    void load();
    if (event.data.status === "paused" || event.data.status === "done" || event.data.status === "failed") {
      setSteps([]);
    }
    onChanged();
  });
  useBus("benchmark.task", (event) => {
    if (event.data.session_id !== sessionId) return;
    const data = event.data as LiveStep;
    const model = String(data.model ?? "");
    if (model) setDeltas((now) => ({ ...now, [model]: "" }));
    setSteps((now) => [...now.slice(-120), data]);
    soon();
  });
  useBus("benchmark.step", (event) => {
    if (event.data.session_id !== sessionId) return;
    setSteps((now) => [...now.slice(-120), event.data as LiveStep]);
    soon();
  });
  useBus("benchmark.delta", (event) => {
    if (event.data.session_id !== sessionId) return;
    const model = String(event.data.model ?? "");
    const text = String(event.data.text ?? "");
    if (!model || !text) return;
    setDeltas((now) => ({ ...now, [model]: ((now[model] ?? "") + text).slice(-6000) }));
  });
  useBus("benchmark.model", (event) => {
    if (event.data.session_id === sessionId) soon();
  });

  useEffect(
    () => () => {
      if (pending.current !== null) window.clearTimeout(pending.current);
    },
    [],
  );

  useEffect(() => {
    if (!report || loadedOnce.current) return;
    loadedOnce.current = true;
    if (!ACTIVE.has(report.session.status) && report.session.done > 0) setTab("gallery");
  }, [report]);

  if (error && !report) {
    return (
      <div className="px-7 py-6">
        <Note tone="bad">{error}</Note>
      </div>
    );
  }
  if (!report) {
    return (
      <div className="px-7 py-6">
        <SkeletonRows rows={4} height={64} />
      </div>
    );
  }

  const session = report.session;
  const active = ACTIVE.has(session.status);
  const settings = session.settings;
  const suite = (settings.suite ?? {}) as { id?: string; version?: string };
  const canResume = canResumeReport(report);
  const needsRetry = !active && session.status === "done" && canResume;

  const act = async (action: "pause" | "stop" | "resume" | "delete", confirmUnload = false) => {
    setBusyAction(true);
    try {
      if (action === "pause") await api.post(`/api/benchmark/sessions/${sessionId}/pause`);
      if (action === "stop") await api.post(`/api/benchmark/sessions/${sessionId}/stop`);
      if (action === "resume") await api.post(`/api/benchmark/sessions/${sessionId}/resume`, { confirm_unload: confirmUnload });
      if (action === "delete") {
        await api.del(`/api/benchmark/sessions/${sessionId}`);
        onGone();
        onChanged();
        return;
      }
      setResumeConsent(false);
      await load();
      onChanged();
    } catch (err) {
      if (err instanceof ApiError && err.data.code === "needs_unload" && action === "resume") {
        setResumeConsent(true);
        return;
      }
      toast({ tone: "bad", title: t("The action did not work"), body: errorMessage(err) });
    } finally {
      setBusyAction(false);
    }
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-line px-7 pt-5 pb-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="truncate text-lg font-semibold tracking-tight">{session.title}</h2>
            <Badge tone={SESSION_STATUS_TONE[session.status] ?? "off"}>{t(SESSION_STATUS_LABEL[session.status] ?? session.status)}</Badge>
          </div>
          <p className="mt-1 text-xs text-ink-3">
            {t("{done} of {total} tests have a result", { done: session.done, total: session.total })} · {timeAgo(session.created_at)}
            {suite.version ? ` · ${t("suite {version}", { version: suite.version })}` : ""}
            {typeof settings.context === "number" ? ` · ${t("context {n}", { n: settings.context.toLocaleString() })}` : ""}
            {typeof settings.seed === "number" ? ` · seed ${settings.seed}` : ""}
            {session.started_at && ["done", "failed", "stopped"].includes(session.status)
              ? ` · ${formatDuration(session.finished_at ? (Date.parse(session.finished_at) - Date.parse(session.started_at)) / 1000 : null)}`
              : ""}
          </p>
          {session.note && <p className="mt-1 text-xs text-warn">{session.note}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {active && session.status === "running" && (
            <Button icon={<Pause size={13} />} disabled={busyAction} onClick={() => void act("pause")}>
              {t("Pause")}
            </Button>
          )}
          {active && (
            <Button variant="danger" icon={<Square size={12} />} disabled={busyAction} onClick={() => void act("stop")}>
              {t("Stop now")}
            </Button>
          )}
          {canResume && (
            <Button variant="primary" icon={<Play size={13} />} disabled={busyAction} onClick={() => void act("resume")}>
              {t("Resume")}
            </Button>
          )}
          <Button icon={<RefreshCw size={13} />} disabled={busyAction} onClick={() => void load()} aria-label={t("Reload")}>
            {t("Reload")}
          </Button>
          {!active && !confirmDelete && (
            <Button variant="danger" icon={<Trash2 size={13} />} disabled={busyAction} onClick={() => setConfirmDelete(true)}>
              {t("Delete")}
            </Button>
          )}
        </div>
      </div>
      {confirmDelete && (
        <div className="px-7 pt-3">
          <Note
            tone="bad"
            action={
              <div className="flex gap-2">
                <Button size="sm" variant="danger" loading={busyAction} onClick={() => void act("delete")}>
                  {t("Delete for good")}
                </Button>
                <Button size="sm" onClick={() => setConfirmDelete(false)}>
                  {t("Cancel")}
                </Button>
              </div>
            }
          >
            {t("Delete this session and every render, screenshot and file it made?")}
          </Note>
        </div>
      )}
      {resumeConsent && (
        <div className="px-7 pt-3">
          <Note
            tone="warn"
            action={
              <Button size="sm" variant="primary" loading={busyAction} onClick={() => void act("resume", true)}>
                {t("Unload and resume")}
              </Button>
            }
          >
            {t("LM Studio holds models that must be unloaded to test one at a time. Agree to unload them and continue?")}
          </Note>
        </div>
      )}
      {!active && report.browser?.ready === false && session.done < session.total && (
        <div className="px-7 pt-3">
          <Note tone="warn">{t("The browser engine is not ready: tests that need it will be skipped until it is prepared.")}</Note>
        </div>
      )}
      {needsRetry && (
        <div className="px-7 pt-3">
          <Note tone="warn">{t("Some tests are missing, failed to load or ended with a technical error. Resume retries only those; results already kept are not repeated.")}</Note>
        </div>
      )}
      <div className="px-7 pt-3">
        <Tabs<Tab>
          value={tab}
          onChange={(value) => {
            chosenTab.current = true;
            setTab(value);
          }}
          tabs={[
            { value: "live", label: t("Live") },
            { value: "gallery", label: t("Gallery") },
            { value: "ranking", label: t("Ranking") },
          ]}
        />
      </div>
      {tab === "live" && <LiveView report={report} steps={steps} deltas={deltas} />}
      {tab === "gallery" && <Gallery report={report} onReport={setReport} />}
      {tab === "ranking" && <Ranking report={report} />}
    </div>
  );
}
