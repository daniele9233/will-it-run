import { Play, Plus, RefreshCw, SlidersHorizontal } from "lucide-react";
import { useEffect, useState } from "react";

import { Button, EmptyState, Note, PageHeader, Select, SkeletonRows } from "../components/ui";
import { api } from "../lib/api";
import {
  type ModelsResponse,
  type Overview,
  type SessionList,
  SESSION_STATUS_LABEL,
} from "../lib/benchmark";
import { timeAgo } from "../lib/format";
import { useBus, useInterval, useLoad } from "../lib/hooks";
import { t } from "../lib/i18n";
import { useApp } from "../lib/store";
import { NewSession } from "./benchmark/NewSession";
import { SessionView } from "./benchmark/SessionView";
import { SettingsPanel } from "./benchmark/SettingsPanel";

export function BenchmarkSuitePage() {
  const params = useApp((s) => s.params);
  const overview = useLoad(() => api.get<Overview>("/api/benchmark/overview"));
  const models = useLoad(() => api.get<ModelsResponse>("/api/arena/models"));
  const sessions = useLoad(() => api.get<SessionList>("/api/benchmark/sessions"));
  const [selected, setSelected] = useState<string | null>(params.session ?? null);
  const [creating, setCreating] = useState<boolean>(Boolean(params.new) || !params.session);
  const [settingsOpen, setSettingsOpen] = useState(false);

  useEffect(() => {
    if (params.session) {
      setSelected(params.session);
      setCreating(false);
    }
  }, [params.session]);

  useEffect(() => {
    if (!sessions.data || selected || creating) return;
    const first = sessions.data.busy ?? sessions.data.sessions[0]?.id ?? null;
    if (first) setSelected(first);
    else setCreating(true);
  }, [sessions.data, selected, creating]);

  useBus("benchmark.session", () => sessions.reload());
  const installRunning = overview.data?.browser?.job?.state === "running";
  useInterval(() => overview.reload(), installRunning ? 2000 : null);

  const refresh = () => {
    overview.reload();
    models.reload();
  };

  const startNew = () => {
    setCreating(true);
    setSelected(null);
  };

  const list = sessions.data?.sessions ?? [];
  const selectValue = creating ? "__new__" : selected ?? "";
  const busy = sessions.data?.busy ?? overview.data?.busy ?? null;
  const otherBusy = sessions.data?.other_busy ?? overview.data?.other_busy ?? null;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <PageHeader
        title={t("Benchmark")}
        subtitle={t("A professional suite: Blender 5.3, an agent that drives the browser and tools, vision on screenshots, frame sequences and your own media, and design and code rendered in a real browser. Each session can take hours; results and your votes are kept as you go. The Arena is unchanged.")}
        actions={
          <>
            <Button icon={<SlidersHorizontal size={13} />} onClick={() => setSettingsOpen(true)} disabled={!overview.data}>
              {t("Settings")}
            </Button>
            <Button variant="primary" icon={<Plus size={13} />} onClick={startNew}>
              {t("New session")}
            </Button>
          </>
        }
      />
      <div className="flex shrink-0 flex-wrap items-center gap-3 border-b border-line px-7 py-2.5">
        <div className="w-[min(560px,100%)]">
          <Select value={selectValue} onChange={(event) => {
            const value = event.target.value;
            if (value === "__new__") startNew();
            else {
              setSelected(value || null);
              setCreating(false);
            }
          }} aria-label={t("Session")}>
            <option value="__new__">{t("New session…")}</option>
            {list.map((session) => (
              <option key={session.id} value={session.id}>
                {session.title} — {t(SESSION_STATUS_LABEL[session.status] ?? session.status)} ({session.done}/{session.total}) · {timeAgo(session.created_at)}
              </option>
            ))}
          </Select>
        </div>
        {(busy || otherBusy) && <span className="text-xs text-warn">{t("A run is working: {id}", { id: busy ?? otherBusy ?? "" })}</span>}
        <Button size="sm" variant="ghost" icon={<RefreshCw size={12} />} onClick={() => { sessions.reload(); overview.reload(); }} aria-label={t("Reload")} />
        {models.error && <span className="text-xs text-bad">{models.error}</span>}
      </div>
      {overview.error && !overview.data && <div className="px-7 pt-4"><Note tone="bad">{overview.error}</Note></div>}
      {!overview.data && overview.loading && <div className="px-7 py-6"><SkeletonRows rows={4} height={60} /></div>}
      {overview.data && creating && (
        <NewSession
          overview={overview.data}
          models={models.data ?? undefined}
          busy={busy ?? otherBusy}
          onStarted={(id) => {
            setSelected(id);
            setCreating(false);
            sessions.reload();
            overview.reload();
          }}
          onOpenSettings={() => setSettingsOpen(true)}
          onReloadModels={() => models.reload()}
        />
      )}
      {overview.data && !creating && selected && (
        <SessionView
          key={selected}
          sessionId={selected}
          onGone={() => {
            setSelected(null);
            sessions.reload();
            overview.reload();
          }}
          onChanged={() => sessions.reload()}
        />
      )}
      {overview.data && !creating && !selected && sessions.data && list.length === 0 && (
        <div className="px-7 py-8">
          <EmptyState title={t("No sessions yet")} action={<Button variant="primary" icon={<Play size={13} />} onClick={startNew}>{t("Start a session")}</Button>}>
            {t("Choose the models and the tasks: the Benchmark suite will make the renders, screenshots and replays for you to compare.")}
          </EmptyState>
        </div>
      )}
      {settingsOpen && overview.data && (
        <SettingsPanel overview={overview.data} onRefresh={refresh} onClose={() => setSettingsOpen(false)} />
      )}
    </div>
  );
}
