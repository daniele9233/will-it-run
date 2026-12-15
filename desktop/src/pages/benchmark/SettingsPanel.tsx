import { Download, Save, X } from "lucide-react";
import { useEffect, useState } from "react";

import { Badge, Button, Field, IconButton, Note, Section, TextInput } from "../../components/ui";
import { api } from "../../lib/api";
import { type BlenderSettings, JOB_STATE_LABEL, type Overview } from "../../lib/benchmark";
import { errorMessage } from "../../lib/hooks";
import { t } from "../../lib/i18n";
import { useApp } from "../../lib/store";

export function SettingsPanel({
  overview,
  onRefresh,
  onClose,
}: {
  overview: Overview;
  onRefresh: () => void;
  onClose: () => void;
}) {
  const toast = useApp((s) => s.toast);
  const [path, setPath] = useState(overview.settings.blender_configured || overview.settings.blender_found || "");
  const [saving, setSaving] = useState(false);
  const [installing, setInstalling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const browser = overview.browser;
  const job = browser.job;
  const jobRunning = job?.state === "running";

  useEffect(() => {
    setPath(overview.settings.blender_configured || overview.settings.blender_found || "");
  }, [overview.settings.blender_configured, overview.settings.blender_found]);

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      const next = await api.put<BlenderSettings>("/api/benchmark/settings", { blender_path: path.trim() });
      setPath(next.blender_configured || next.blender_found || "");
      toast({ tone: "ok", title: t("Settings saved"), body: next.blender_ok ? t("Blender {version} is ready.", { version: next.blender_version ?? "" }) : t("No Blender is set: its tasks will be skipped.") });
      onRefresh();
    } catch (err) {
      setError(errorMessage(err));
      toast({ tone: "bad", title: t("Settings not saved"), body: errorMessage(err) });
    } finally {
      setSaving(false);
    }
  };

  const prepareBrowser = async () => {
    setInstalling(true);
    setError(null);
    try {
      await api.post("/api/benchmark/browser/install");
      toast({ tone: "info", title: t("Preparing the browser engine"), body: t("It is installed in the app's own folder. The page updates while it works.") });
      onRefresh();
    } catch (err) {
      setError(errorMessage(err));
      toast({ tone: "bad", title: t("The browser engine could not be prepared"), body: errorMessage(err) });
    } finally {
      setInstalling(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[45] flex justify-end bg-black/50" onMouseDown={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t("Benchmark settings")}
        className="h-full w-[min(560px,96vw)] overflow-y-auto border-l border-line-strong bg-panel p-6"
        onMouseDown={(event) => event.stopPropagation()}
        style={{ boxShadow: "var(--shadow)" }}
      >
        <div className="mb-5 flex items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold">{t("Benchmark settings")}</h2>
            <p className="mt-1 text-xs text-ink-3">{t("What the tests may use on this PC. A missing tool skips its tests; it never counts as a failed model.")}</p>
          </div>
          <IconButton label={t("Close")} onClick={onClose}>
            <X size={15} />
          </IconButton>
        </div>
        <div className="grid gap-7">
          <Section title={t("Blender 5.3")}>
            <div className="grid gap-3">
              <Field label={t("Blender executable")} hint={t("For example C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe")}>
                <TextInput value={path} onChange={(event) => setPath(event.target.value)} placeholder="blender.exe" onKeyDown={(event) => { if (event.key === "Enter") void save(); }} />
              </Field>
              <div className="flex flex-wrap items-center gap-2">
                <Button variant="primary" icon={<Save size={13} />} loading={saving} onClick={() => void save()}>
                  {t("Save")}
                </Button>
                {overview.settings.blender_ok && (
                  <Badge tone="ok">{t("Blender {version} ready", { version: overview.settings.blender_version ?? "" })}</Badge>
                )}
                {!overview.settings.blender_ok && overview.settings.blender_found && (
                  <Badge tone="warn">{t("Found Blender {version}, not 5.3", { version: overview.settings.blender_version ?? "?" })}</Badge>
                )}
                {!overview.settings.blender_found && <Badge tone="off">{t("Not found")}</Badge>}
              </div>
              {overview.settings.blender_error === "not a file" && (
                <Note tone="warn">{t("The saved path is not a file any more.")}</Note>
              )}
              <p className="text-xs text-ink-3">
                {t("Scripts run in background mode (--background --factory-startup) and are stopped at the task's time limit. The tool is found automatically when the setting is empty.")}
              </p>
            </div>
          </Section>

          <Section title={t("Browser engine")}>
            <div className="grid gap-3">
              <div className="flex flex-wrap items-center gap-2">
                {browser.ready ? <Badge tone="ok">{t("Ready")}</Badge> : <Badge tone="warn">{t("Not ready")}</Badge>}
                {browser.version && <span className="text-xs text-ink-3">playwright-core {browser.version}</span>}
              </div>
              <div className="grid gap-1 text-xs text-ink-2">
                <span>{t("Browser")}: {browser.browser ? `${browser.browser.name} · ${browser.browser.executable}` : t("neither Chrome nor Edge found")}</span>
                <span>{t("Node.js")}: {browser.node?.version ?? "—"}</span>
                {browser.detail && <span className="text-ink-3">{browser.detail}</span>}
              </div>
              {!browser.ready && (
                <div>
                  <Button icon={<Download size={13} />} loading={installing} disabled={jobRunning} onClick={() => void prepareBrowser()}>
                    {t("Prepare browser")}
                  </Button>
                </div>
              )}
              {job && (
                <div className="rounded-md border border-line bg-bg p-2.5 text-xs">
                  <div className="font-medium text-ink-2">{job.label ?? t("Browser engine setup")}</div>
                  <div className="mt-0.5 text-ink-3">{job.state ? t(JOB_STATE_LABEL[job.state] ?? job.state) : ""}{job.error ? ` · ${job.error}` : ""}</div>
                  {job.lines && job.lines.length > 0 && (
                    <pre className="mt-2 max-h-32 overflow-auto whitespace-pre-wrap font-mono text-2xs text-ink-3">{job.lines.slice(-8).join("\n")}</pre>
                  )}
                </div>
              )}
              <p className="text-xs text-ink-3">
                {t("The same engine the site cloner uses (Playwright core driving the Chrome or Edge on this PC). It is kept in the app's folder; no browser is downloaded.")}
              </p>
            </div>
          </Section>

          <Section title={t("Other tools")}>
            <div className="grid gap-1 text-xs text-ink-2">
              <span>FFmpeg: {overview.tools.ffmpeg ?? t("not found")}</span>
              <span>Node.js: {overview.tools.node ?? t("not found")}</span>
              <span>Python: {overview.tools.python ?? "—"}</span>
            </div>
            <p className="mt-2 text-xs text-ink-3">
              {t("FFmpeg is used only to sample uploaded videos into frames. Python and Node run the generated code in a child process and compare what it returns with hidden checks kept in the app.")}
            </p>
          </Section>

          {error && <Note tone="bad">{error}</Note>}
          <Note>{t("This page is for the Benchmark suite only. The Arena has its own tests and is not changed.")}</Note>
        </div>
      </div>
    </div>
  );
}
