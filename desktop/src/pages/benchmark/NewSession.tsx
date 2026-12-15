import { Check, Eye, Play, Trash2, Wrench } from "lucide-react";
import { useMemo, useState } from "react";

import { Button, Field, Note, Section, TextArea, TextInput, Toggle, cx } from "../../components/ui";
import { api, ApiError } from "../../lib/api";
import {
  AREA_LABEL,
  AREA_ORDER,
  type CloudModelChoice,
  type CustomTaskInput,
  type LocalModelChoice,
  type ModelsResponse,
  type Overview,
  type RunRequest,
  type TaskInfo,
  formatDuration,
} from "../../lib/benchmark";
import { sizeLabel } from "../../lib/format";
import { errorMessage } from "../../lib/hooks";
import { t } from "../../lib/i18n";
import { useApp } from "../../lib/store";

function Box({ checked }: { checked: boolean }) {
  return (
    <span className={cx("grid h-4 w-4 shrink-0 place-content-center rounded-[4px] border transition-colors duration-150", checked ? "border-accent bg-accent text-accent-ink" : "border-line-strong bg-bg")} aria-hidden>
      {checked && <Check size={11} strokeWidth={3} />}
    </span>
  );
}

function CheckRow({ checked, onToggle, children, disabled = false }: { checked: boolean; onToggle: () => void; children: React.ReactNode; disabled?: boolean }) {
  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={checked}
      disabled={disabled}
      onClick={onToggle}
      className={cx(
        "flex min-w-0 items-start gap-2.5 rounded-md border px-3 py-2 text-left transition-colors duration-150 disabled:opacity-40",
        checked ? "border-line-strong bg-raised" : "border-line hover:border-line-strong",
      )}
    >
      <span className="mt-0.5">
        <Box checked={checked} />
      </span>
      <span className="min-w-0 flex-1">{children}</span>
    </button>
  );
}

function positive(text: string, fallback: number): number {
  const value = Number(text.replace(",", "."));
  return Number.isFinite(value) && value > 0 ? value : fallback;
}

function readBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result ?? "");
      const comma = result.indexOf(",");
      resolve(comma >= 0 ? result.slice(comma + 1) : result);
    };
    reader.onerror = () => reject(new Error("read failed"));
    reader.readAsDataURL(file);
  });
}

interface Upload {
  id: number;
  file: File;
  title: string;
  prompt: string;
  expected: string;
}

const NEED_LABEL: Record<string, string> = {
  blender: t("Blender"),
  browser: t("Browser"),
  vision: t("Vision"),
  tools: t("Tools"),
  agent: t("Agent"),
  node: t("Node.js"),
  python: t("Python"),
};

export function NewSession({
  overview,
  models,
  busy,
  onStarted,
  onOpenSettings,
  onReloadModels,
}: {
  overview: Overview;
  models: ModelsResponse | undefined;
  busy: string | null;
  onStarted: (id: string) => void;
  onOpenSettings: () => void;
  onReloadModels: () => void;
}) {
  const toast = useApp((s) => s.toast);
  const [chosen, setChosen] = useState<string[]>([]);
  const [picked, setPicked] = useState<string[]>(() => overview.tasks.filter((task) => task.default).map((task) => task.key));
  const [seed, setSeed] = useState(String(overview.defaults.seed));
  const [temperature, setTemperature] = useState(String(overview.defaults.temperature));
  const [maxTokens, setMaxTokens] = useState(String(overview.defaults.max_tokens));
  const [context, setContext] = useState(String(overview.defaults.context));
  const [timeoutScale, setTimeoutScale] = useState(String(overview.defaults.timeout_scale));
  const [live, setLive] = useState(overview.defaults.live);
  const [title, setTitle] = useState("");
  const [uploads, setUploads] = useState<Upload[]>([]);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [unloadOk, setUnloadOk] = useState(false);
  const [cloudOk, setCloudOk] = useState(false);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const [nextUploadId, setNextUploadId] = useState(1);

  const local = models?.local ?? [];
  const cloud = models?.cloud ?? [];
  const pickedLocal = chosen.filter((key) => local.some((model) => model.key === key));
  const pickedCloud = chosen.filter((key) => cloud.some((model) => model.key === key));
  const chosenDetails: (LocalModelChoice | CloudModelChoice)[] = chosen
    .map((key) => local.find((model) => model.key === key) ?? cloud.find((model) => model.key === key))
    .filter((model): model is LocalModelChoice | CloudModelChoice => model !== undefined);
  const blind = chosenDetails.filter((model) => !model.vision);
  const noTools = chosenDetails.filter((model) => "tool_use" in model && !model.tool_use);
  const loaded = models?.loaded ?? [];
  const taskInfo = useMemo(() => new Map(overview.tasks.map((task) => [task.key, task])), [overview.tasks]);
  const selectedTasks = picked
    .map((key) => taskInfo.get(key))
    .filter((task): task is TaskInfo => task !== undefined);
  const selectedCustom = uploads.length;
  const needs = useMemo(() => new Set(selectedTasks.flatMap((task) => task.needs)), [selectedTasks]);
  const videos = uploads.filter((item) => item.file.type.startsWith("video/") || /\.(mp4|webm|mov|mkv)$/i.test(item.file.name)).length;

  const needUnload = pickedLocal.length > 0 && loaded.length > 0 && !unloadOk;
  const needCloud = pickedCloud.length > 0 && !cloudOk;
  const bothBusy = Boolean(busy || overview.busy || overview.other_busy);
  const canStart =
    chosen.length > 0 && (selectedTasks.length > 0 || selectedCustom > 0) && !bothBusy && !needUnload && !needCloud && !starting;
  const budgetSeconds = (selectedTasks.reduce((sum, task) => sum + task.timeout_s, 0) + uploads.length * 180)
    * positive(timeoutScale, 1) * chosen.length;

  const toggleModel = (key: string) => setChosen((now) => {
    if (now.includes(key)) return now.filter((item) => item !== key);
    return now.length >= overview.limits.models ? now : [...now, key];
  });
  const toggleTask = (key: string) => setPicked((now) => (now.includes(key) ? now.filter((item) => item !== key) : [...now, key]));
  const toggleArea = (area: string) => {
    const keys = overview.tasks.filter((task) => task.area === area).map((task) => task.key);
    const allOn = keys.every((key) => picked.includes(key));
    setPicked((now) => (allOn ? now.filter((key) => !keys.includes(key)) : Array.from(new Set([...now, ...keys]))));
  };

  const addFiles = async (list: FileList | null) => {
    if (!list || list.length === 0) return;
    const files = Array.from(list);
    setUploadError(null);
    const accepted: Upload[] = [];
    let count = uploads.length;
    for (const file of files) {
      if (count >= overview.limits.custom_tasks) {
        setUploadError(t("At most {n} custom inputs.", { n: overview.limits.custom_tasks }));
        break;
      }
      if (file.size > overview.limits.custom_bytes) {
        setUploadError(t("{name} is larger than {mb} MB.", { name: file.name, mb: Math.round(overview.limits.custom_bytes / (1024 * 1024)) }));
        continue;
      }
      accepted.push({ id: nextUploadId + accepted.length, file, title: file.name, prompt: "", expected: "" });
      count += 1;
    }
    if (accepted.length) {
      setUploads((now) => [...now, ...accepted]);
      setNextUploadId((now) => now + accepted.length);
    }
  };

  const updateUpload = (id: number, patch: Partial<Upload>) => setUploads((now) => now.map((item) => (item.id === id ? { ...item, ...patch } : item)));

  const start = async () => {
    setStarting(true);
    setStartError(null);
    try {
      const customTasks: CustomTaskInput[] = [];
      for (const item of uploads) {
        try {
          customTasks.push({
            title: item.title.trim() || item.file.name,
            prompt: item.prompt.trim(),
            expected: item.expected.trim(),
            filename: item.file.name,
            mime: item.file.type || "",
            data_b64: await readBase64(item.file),
          });
        } catch {
          throw new Error(t("Could not read {name}.", { name: item.file.name }));
        }
      }
      const body: RunRequest = {
        models: chosen,
        tasks: picked,
        custom_tasks: customTasks,
        seed: Math.round(positive(seed, overview.defaults.seed)),
        temperature: Number(temperature.replace(",", ".")) || 0,
        max_tokens: Math.round(positive(maxTokens, overview.defaults.max_tokens)),
        context: Math.round(positive(context, overview.defaults.context)),
        timeout_scale: positive(timeoutScale, overview.defaults.timeout_scale),
        live,
        title: title.trim(),
        confirm_unload: unloadOk,
        confirm_cloud: cloudOk,
      };
      const reply = await api.post<{ id: string }>("/api/benchmark/sessions", body);
      onStarted(reply.id);
    } catch (err) {
      const message = errorMessage(err);
      setStartError(message);
      if (err instanceof ApiError && (err.data.code === "needs_unload" || err.data.code === "needs_cloud")) {
        void onReloadModels();
      }
      toast({ tone: "bad", title: t("The session did not start"), body: message });
    } finally {
      setStarting(false);
    }
  };

  return (
    <div className="min-h-0 flex-1 overflow-y-auto px-7 py-6">
      <div className="grid max-w-[1180px] gap-8">
        <Note tone="accent">
          {t("This is a long session: a full run can take hours. Each test is saved as soon as it ends, so you can pause, stop or close the app and resume later.")}
        </Note>

        <Section title={t("Models")} aside={t("One at a time, the same tasks for every model · up to {n}", { n: overview.limits.models })}>
          {!models && <p className="text-sm text-ink-3">{t("Loading models…")}</p>}
          {models && local.length === 0 && cloud.length === 0 && (
            <Note tone="warn">{t("No installed models were found. Install one in LM Studio first.")}</Note>
          )}
          {local.length > 0 && (
            <div className="grid gap-2 md:grid-cols-2">
              {local.map((model) => {
                const on = chosen.includes(model.key);
                const full = !on && chosen.length >= overview.limits.models;
                return (
                  <CheckRow key={model.key} checked={on} onToggle={() => toggleModel(model.key)} disabled={full}>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-sm font-medium">{model.label}</span>
                      {model.loaded && <span className="text-2xs text-ok">{t("loaded now")}</span>}
                    </div>
                    <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-2xs text-ink-3">
                      {model.params && <span>{model.params}</span>}
                      {model.quant && <span>{model.quant}</span>}
                      {model.vision && (
                        <span className="inline-flex items-center gap-0.5">
                          <Eye size={10} aria-hidden /> {t("vision")}
                        </span>
                      )}
                      {model.tool_use && (
                        <span className="inline-flex items-center gap-0.5">
                          <Wrench size={10} aria-hidden /> {t("tools")}
                        </span>
                      )}
                    </div>
                  </CheckRow>
                );
              })}
            </div>
          )}
          {cloud.length > 0 && (
            <div className="mt-3 grid gap-2 md:grid-cols-2">
              {cloud.map((model) => {
                const on = chosen.includes(model.key);
                const full = !on && chosen.length >= overview.limits.models;
                return (
                  <CheckRow key={model.key} checked={on} onToggle={() => toggleModel(model.key)} disabled={full}>
                    <span className="text-sm font-medium">{model.label}</span>
                    <div className="mt-0.5 text-2xs text-ink-3">
                      {t("Cloud")} · {model.provider} {model.vision ? `· ${t("vision")}` : ""}
                    </div>
                  </CheckRow>
                );
              })}
            </div>
          )}
          {pickedCloud.length > 0 && (
            <div className="mt-3 flex items-center gap-2.5 rounded-md border border-line bg-surface p-3">
              <Toggle checked={cloudOk} onChange={setCloudOk} label={t("Allow cloud models")} />
              <div className="text-xs text-ink-2">
                {t("Cloud models send the task content to their provider and are paid by the answer.")}
              </div>
            </div>
          )}
          {pickedLocal.length > 0 && loaded.length > 0 && (
            <div className="mt-3 flex items-center gap-2.5 rounded-md border border-line bg-surface p-3">
              <Toggle checked={unloadOk} onChange={setUnloadOk} label={t("Unload the models LM Studio holds")} />
              <div className="text-xs text-ink-2">
                {t("LM Studio already holds {n} model(s). They have to be unloaded to test one at a time.", { n: loaded.length })}
              </div>
            </div>
          )}
        </Section>

        <Section title={t("Tests")} aside={t("{n} selected", { n: selectedTasks.length + selectedCustom })}>
          <div className="grid gap-4">
            {AREA_ORDER.map((area) => {
              const group = overview.tasks.filter((task) => task.area === area);
              if (!group.length) return null;
              const selectedInArea = group.filter((task) => picked.includes(task.key)).length;
              return (
                <section key={area} className="grid gap-2">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-xs font-semibold tracking-wide text-ink-2 uppercase">{AREA_LABEL[area] ?? area}</h3>
                    <button type="button" className="text-2xs text-ink-3 hover:text-ink" onClick={() => toggleArea(area)}>
                      {selectedInArea === group.length ? t("Clear this area") : t("Select this area")}
                    </button>
                  </div>
                  <div className="grid gap-2 md:grid-cols-2">
                    {group.map((task) => {
                      const on = picked.includes(task.key);
                      return (
                        <CheckRow key={task.key} checked={on} onToggle={() => toggleTask(task.key)}>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="text-sm font-medium">{task.title}</span>
                            <span className="text-2xs text-ink-3">{t("up to {m} min", { m: Math.max(1, Math.round(task.timeout_s / 60)) })}</span>
                          </div>
                          <p className="mt-0.5 text-xs text-ink-3">{task.hint}</p>
                          <div className="mt-1 flex flex-wrap gap-1">
                            {task.needs.map((need) => (
                              <span key={need} className="rounded-sm border border-line px-1.5 text-2xs text-ink-3">
                                {NEED_LABEL[need] ?? need}
                              </span>
                            ))}
                          </div>
                        </CheckRow>
                      );
                    })}
                  </div>
                </section>
              );
            })}
          </div>
          {needs.has("blender") && !overview.tools.blender.ok && (
            <div className="mt-3">
              <Note tone="warn" action={<Button size="sm" onClick={onOpenSettings}>{t("Open settings")}</Button>}>
                {t("Blender tasks will be skipped: set the executable of Blender 5.3 in the Benchmark settings.")}
              </Note>
            </div>
          )}
          {needs.has("browser") && !overview.tools.browser.ready && (
            <div className="mt-3">
              <Note tone="warn" action={<Button size="sm" onClick={onOpenSettings}>{t("Open settings")}</Button>}>
                {t("Tests that open a browser will be skipped until the browser engine and Chrome or Edge are ready.")}
              </Note>
            </div>
          )}
          {needs.has("node") && !overview.tools.node && <div className="mt-3"><Note tone="warn">{t("Node.js was not found: the JavaScript test will be skipped.")}</Note></div>}
          {needs.has("vision") && blind.length > 0 && (
            <div className="mt-3">
              <Note tone="warn">{t("{names} cannot see pictures: vision tests will be skipped for it.", { names: blind.map((model) => model.label).join(", ") })}</Note>
            </div>
          )}
          {needs.has("agent") && noTools.length > 0 && (
            <div className="mt-3">
              <Note tone="warn">{t("{names} is not marked as supporting tool calls: agent tests will be skipped for it.", { names: noTools.map((model) => model.label).join(", ") })}</Note>
            </div>
          )}
          {videos > 0 && !overview.tools.ffmpeg && <div className="mt-3"><Note tone="warn">{t("FFmpeg was not found: uploaded videos will be skipped.")}</Note></div>}
          {needs.has("vision") && !overview.tools.browser.ready && selectedTasks.some((task) => task.area === "vision") && (
            <p className="mt-2 text-2xs text-ink-3">{t("The built-in vision tests make their screenshots with the browser engine.")}</p>
          )}
        </Section>

        <Section title={t("Your own images and videos")} aside={t("Optional · judged by you unless you give the expected answer")}>
          <div className="grid gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <label className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-md border border-line bg-raised px-3 text-sm text-ink hover:border-line-strong">
                <input
                  type="file"
                  multiple
                  accept="image/*,video/*"
                  className="hidden"
                  onChange={(event) => {
                    void addFiles(event.target.files);
                    event.currentTarget.value = "";
                  }}
                />
                {t("Add images or videos")}
              </label>
              <span className="text-xs text-ink-3">
                {t("Up to {n} files, {mb} MB each.", { n: overview.limits.custom_tasks, mb: Math.round(overview.limits.custom_bytes / (1024 * 1024)) })}
              </span>
            </div>
            {uploadError && <Note tone="warn">{uploadError}</Note>}
            {uploads.length === 0 && <p className="text-xs text-ink-3">{t("Photos, screenshots or short clips are sent to the vision models as they are. A video is sampled at six timestamps.")}</p>}
            {uploads.map((item) => (
              <div key={item.id} className="grid gap-2 rounded-md border border-line bg-surface p-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <span className="truncate text-sm font-medium">{item.file.name}</span>
                    <span className="ml-2 text-2xs text-ink-3">{sizeLabel(item.file.size)}</span>
                  </div>
                  <Button size="sm" variant="ghost" icon={<Trash2 size={12} />} onClick={() => setUploads((now) => now.filter((entry) => entry.id !== item.id))} aria-label={t("Remove {name}", { name: item.file.name })} />
                </div>
                <div className="grid gap-2 md:grid-cols-2">
                  <Field label={t("Task title")}>
                    <TextInput value={item.title} onChange={(event) => updateUpload(item.id, { title: event.target.value })} />
                  </Field>
                  <Field label={t("Expected answer (optional)")} hint={t("Leave empty to score it with your stars.")}>
                    <TextInput value={item.expected} onChange={(event) => updateUpload(item.id, { expected: event.target.value })} placeholder={t("e.g. blue door")} />
                  </Field>
                </div>
                <Field label={t("Question about this file")}>
                  <TextArea rows={2} value={item.prompt} onChange={(event) => updateUpload(item.id, { prompt: event.target.value })} placeholder={t("Describe what is shown and point out anything important or wrong.")} />
                </Field>
              </div>
            ))}
          </div>
        </Section>

        <Section title={t("Run settings")}>
          <div className="grid gap-3 md:grid-cols-3 lg:grid-cols-5">
            <Field label={t("Title (optional)")}>
              <TextInput value={title} onChange={(event) => setTitle(event.target.value)} placeholder={t("e.g. Qwen vs Gemma")} />
            </Field>
            <Field label={t("Seed")}>
              <TextInput type="number" value={seed} onChange={(event) => setSeed(event.target.value)} />
            </Field>
            <Field label={t("Temperature")}>
              <TextInput type="number" min={0} max={2} step={0.1} value={temperature} onChange={(event) => setTemperature(event.target.value)} />
            </Field>
            <Field label={t("Max tokens per answer")}>
              <TextInput type="number" min={128} max={32768} value={maxTokens} onChange={(event) => setMaxTokens(event.target.value)} />
            </Field>
            <Field label={t("Context length")}>
              <TextInput type="number" min={2048} step={1024} value={context} onChange={(event) => setContext(event.target.value)} />
            </Field>
            <Field label={t("Time multiplier")} hint={t("1 = the task's own limit")}>
              <TextInput type="number" min={0.25} max={4} step={0.25} value={timeoutScale} onChange={(event) => setTimeoutScale(event.target.value)} />
            </Field>
            <div className="flex items-center gap-2.5 pt-5">
              <Toggle checked={live} onChange={setLive} label={t("Live watch")} />
              <span className="text-sm text-ink-2">{t("Live watch")}</span>
              <span className="text-xs text-ink-3">{t("Opens the browser and Blender windows on this PC so you can watch the model work.")}</span>
            </div>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button variant="primary" icon={<Play size={13} />} loading={starting} disabled={!canStart} onClick={() => void start()}>
              {t("Start the session")}
            </Button>
            <span className="text-xs text-ink-3">
              {t("{n} tests × {m} models = {k} results", { n: selectedTasks.length + selectedCustom, m: chosen.length, k: (selectedTasks.length + selectedCustom) * chosen.length })}
              {" · "}
              {t("budget up to {duration}", { duration: formatDuration(budgetSeconds) })}
            </span>
          </div>
          {bothBusy && <div className="mt-3"><Note tone="warn">{t("Another run (Arena, a workflow or a Benchmark session) is working. Wait for it or stop it.")}</Note></div>}
          {startError && <div className="mt-3"><Note tone="bad">{startError}</Note></div>}
        </Section>
      </div>
    </div>
  );
}
