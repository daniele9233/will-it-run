import { Box, ExternalLink, FolderGit2, FolderOpen, ImagePlus, MessageSquarePlus, Square, Trash2, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import { CloudModelsLink, ModelOptions } from "../components/ModelOptions";
import { EccPicker } from "../components/EccPicker";
import { Markdown } from "../components/Markdown";
import { RunComposer } from "../components/RunComposer";
import { Button, EmptyState, IconButton, Note, Select, SkeletonRows, StatusDot, cx } from "../components/ui";
import { api, mediaBlob } from "../lib/api";
import { attachmentKind, encodeAttachment, MEDIA_ACCEPT, validAttachment } from "../lib/chatMedia";
import { contextLabel, duration, money, retryText, timeAgo, tps } from "../lib/format";
import { errorMessage, useBus, useInterval, useLoad } from "../lib/hooks";
import { t } from "../lib/i18n";
import { contextWindows, DEFAULT_CONTEXT, isCloudKey, modelProfileText, useModelChoices } from "../lib/models";
import { repoName, sourceFromEvent, sourcePayload, type ApprovalMode, type RunSource } from "../lib/runSource";
import { useApp } from "../lib/store";
import type { BlenderPreset, ChatBlenderStatus, ChatDetail, ChatInfo, ChatTurn, CloudProvider, InstalledModel, PendingApproval, RunEvent } from "../lib/types";
import { ApprovalCard, RecalledLine, SavedLine, SwitchLine, ToolCard, type LiveText } from "./Sessions";

const TERMINAL = new Set(["completed", "failed", "rejected", "cancelled", "retry_limit", "no_route", "blocked"]);
const MODEL_KEY = "agentfit.chat.model";
const STRATA_KEY = "qwen4-35b-a3b-strata";
const INKLING_KEY = "inkling-2-mini-iq3-s";
const tokenFormat = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });
const percentFormat = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 1 });
const fullTokenFormat = new Intl.NumberFormat();

function rememberedModel(): string {
  try {
    return window.localStorage.getItem(MODEL_KEY) ?? "";
  } catch {
    return "";
  }
}

function sizeLabel(model: InstalledModel): string {
  const quant = model.quant && !model.display_name.includes(model.quant) ? model.quant : null;
  const parts = [model.display_name, quant, model.size_bytes ? `${(model.size_bytes / 1024 ** 3).toFixed(1)} GB` : null];
  return parts.filter(Boolean).join(" · ");
}

type TurnItemKind = "tool" | "retry" | "switch" | "failed" | "recalled" | "saved";

/** The tool calls of a turn, each with its running and finished event, plus the lines between them. */
function turnItems(events: RunEvent[]): { key: string; kind: TurnItemKind; events: RunEvent[]; repeat?: number; pendingRepeat?: boolean }[] {
  const items: { key: string; kind: TurnItemKind; events: RunEvent[]; repeat?: number; pendingRepeat?: boolean }[] = [];
  for (const event of events) {
    if (event.type === "tool.call") {
      const last = items[items.length - 1];
      const sameTool = last && last.kind === "tool" && last.events[0]?.payload.tool === event.payload.tool;
      const running = last?.events[last.events.length - 1]?.payload.status === "running";
      const sameArguments = last && sameTool
        && JSON.stringify(last.events[0]?.payload.arguments ?? {}) === JSON.stringify(event.payload.arguments ?? {});
      if (last && sameTool && running) {
        last.events.push(event);
      } else if (last && sameArguments && event.payload.status === "running") {
        // The same call again: one card with a count, not twelve identical "Run Python" rows.
        last.repeat = (last.repeat ?? 1) + 1;
        last.pendingRepeat = true;
      } else if (last?.pendingRepeat && sameArguments) {
        last.pendingRepeat = false;  // the success of the call just counted
      } else {
        items.push({ key: `t${event.seq}`, kind: "tool", events: [event] });
      }
    } else if (event.type === "node.retry") {
      items.push({ key: `r${event.seq}`, kind: "retry", events: [event] });
    } else if (event.type === "model.switch") {
      items.push({ key: `s${event.seq}`, kind: "switch", events: [event] });
    } else if (event.type === "memory.recalled") {
      items.push({ key: `b${event.seq}`, kind: "recalled", events: [event] });
    } else if (event.type === "memory.saved") {
      items.push({ key: `w${event.seq}`, kind: "saved", events: [event] });
    }
  }
  return items;
}

function BlenderTurnPreview({ chatId, turn }: { chatId: string; turn: ChatTurn }) {
  const latest = turn.events.findLast((event) => event.type === "blender.preview");
  const rendered = turn.events.findLast((event) => event.type === "blender.preview" && event.payload.status === "success");
  const version = rendered?.seq;
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    if (version == null) return;
    let active = true;
    let objectUrl: string | null = null;
    setUrl(null);
    setError(false);
    void mediaBlob(`/api/chats/${chatId}/blender/preview/${turn.id}?v=${version}`).then((blob) => {
      if (!active) return;
      objectUrl = URL.createObjectURL(blob);
      setUrl(objectUrl);
    }).catch(() => { if (active) setError(true); });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [chatId, turn.id, version]);
  if (!latest) return null;
  return (
    <div className="grid gap-1" aria-live="polite">
      {latest.payload.status === "running" && <p className="text-xs text-ink-3">{t("Rendering the camera preview…")}</p>}
      {latest.payload.status === "error" && (
        <p className="text-xs text-warn" title={String(latest.payload.reason ?? "")}>{t("The latest camera preview failed.")}</p>
      )}
      {error && <p className="text-xs text-warn">{t("Could not load the Blender preview.")}</p>}
      {url && rendered && (
        <figure className="grid gap-1">
          <img src={url} alt={t("Blender camera preview")} className="max-h-[460px] max-w-full rounded-lg border border-line object-contain" />
          <figcaption className="text-xs text-ink-3">{t("Blender camera preview · pass {n}", { n: Number(rendered.payload.pass) })}</figcaption>
        </figure>
      )}
    </div>
  );
}

/** One prompt's numbers: average speed, time taken and money spent. */
function TurnStats({ turn, stream }: { turn: ChatTurn; stream?: LiveText }) {
  const working = !TERMINAL.has(turn.status);
  const stats = turn.stats;
  const live = turn.started_at ? (Date.now() - Date.parse(turn.started_at)) / 1000 : Number.NaN;
  const elapsed = turn.finished_at ? stats?.seconds : Number.isFinite(live) ? Math.max(0, live) : null;
  const speed = working ? stream?.tokensPerSecond ?? stats?.tokens_per_second : stats?.tokens_per_second;
  if (!working && !stats && !turn.finished_at) return null;
  const cost = stats?.cost_usd;
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-2xs tabular-nums text-ink-3">
      <span className="text-bad" title={t("Average tokens per second generated for this prompt.")}>
        {speed != null ? tps(speed) : t("Not measured")}
      </span>
      <span title={t("Wall-clock time from the message to the answer.")}>{t("Time {time}", { time: elapsed != null ? duration(elapsed) : t("Not measured") })}</span>
      <span title={stats?.cost_estimated
        ? t("Estimated from the provider's published price per million tokens. The provider's bill is the source of truth.")
        : t("Local models run on this PC: nothing is paid.")}>
        {cost == null ? t("Cost unknown") : t("Cost {amount}", { amount: `${stats?.cost_estimated ? "≈ " : ""}${money(cost)}` })}
      </span>
    </div>
  );
}

export function Turn({
  turn, stream, onDecide, chatId,
}: {
  turn: ChatTurn;
  stream?: LiveText;
  chatId?: string;
  onDecide: (approval: PendingApproval, approved: boolean, comment: string) => void;
}) {
  const working = !TERMINAL.has(turn.status);
  const items = useMemo(() => turnItems(turn.events), [turn.events]);
  const writing = working && stream && stream.content.trim().length > 0;
  return (
    <div className="grid gap-3">
      <div className="selectable max-w-[82%] justify-self-end rounded-2xl bg-raised px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap">{turn.message}</div>
      <div className="grid min-w-0 gap-2">
        {items.length > 0 && (
          <ol className="grid gap-1.5" aria-label={t("What the model did")}>
            {items.map((item) =>
              item.kind === "tool" ? (
                <li key={item.key}>
                  <ToolCard events={item.events} repeat={item.repeat} />
                </li>
              ) : item.kind === "switch" ? (
                <SwitchLine key={item.key} event={item.events[0] as RunEvent} />
              ) : item.kind === "recalled" ? (
                <li key={item.key}>
                  <RecalledLine event={item.events[0] as RunEvent} />
                </li>
              ) : item.kind === "saved" ? (
                <SavedLine key={item.key} event={item.events[0] as RunEvent} />
              ) : (
                <li key={item.key} className="text-xs text-warn" title={String(item.events[0]?.payload.reason ?? "")}>
                  {retryText(item.events[0]?.payload ?? {})}
                </li>
              ),
            )}
          </ol>
        )}
        {turn.answer && !working && <Markdown text={turn.answer} />}
        {writing && <Markdown text={stream.content} />}
        {chatId && <BlenderTurnPreview chatId={chatId} turn={turn} />}
        {turn.pending_approvals.length > 0 && (
          <ol>
            {turn.pending_approvals.map((approval) => (
              <ApprovalCard key={approval.id} approval={approval} onDecide={(approved, comment) => onDecide(approval, approved, comment)} />
            ))}
          </ol>
        )}
        {working && !writing && turn.pending_approvals.length === 0 && (
          <div className="flex items-center gap-2 text-xs text-ink-3">
            <span className="pulse-dot h-1.5 w-1.5 rounded-full bg-accent" aria-hidden />
            {t("Working")}
          </div>
        )}
        {turn.status === "cancelled" && <div className="text-xs text-ink-3">{t("Stopped by you.")}</div>}
        {turn.status === "failed" && <Note tone="bad">{turn.error ?? t("The model gave no answer.")}</Note>}
        <TurnStats turn={turn} stream={stream} />
      </div>
    </div>
  );
}

/**
 * What the model answering a turn is writing right now, from the live events of that turn's run.
 * `onEvent` is called with the type of every other event of the run: a tool call, the end.
 */
export function useAnswerStream(workingId: string | null, onEvent: (type: string) => void): LiveText | null {
  const [stream, setStream] = useState<LiveText | null>(null);
  const startedAt = useRef<number | null>(null);
  // A new turn starts from nothing.
  useEffect(() => {
    setStream(null);
    startedAt.current = null;
  }, [workingId]);
  useBus(workingId ? `run.${workingId}` : "run.none", (event) => {
    const data = event.data as { type?: string; payload?: Record<string, unknown> };
    if (data.type !== "node.stream") {
      if (data.type === "node.context" && data.payload?.estimated === true) {
        setStream(null);
        startedAt.current = null;
      }
      onEvent(data.type ?? "");
      return;
    }
    const p = data.payload ?? {};
    setStream((before) => {
      const current = before ?? { reasoning: "", content: "", tokens: 0, tokensPerSecond: null };
      // A count that went back means the model started a new call: its text starts again.
      const fresh = typeof p.tokens === "number" && p.tokens < current.tokens;
      if (fresh || startedAt.current === null) startedAt.current = Date.now();
      const tokens = typeof p.tokens === "number" ? p.tokens : current.tokens;
      // A tool-only turn can come in a handful of chunks: the runtime leaves the speed
      // empty, but the person still wants to see it move. Fall back to the chunks seen
      // since the first one, with a half-second floor so the first event is not infinite.
      const measured = typeof p.tokens_per_second === "number"
        ? p.tokens_per_second
        : tokens > 0 && startedAt.current !== null
          ? tokens / Math.max(0.5, (Date.now() - startedAt.current) / 1000)
          : null;
      return {
        reasoning: ((fresh ? "" : current.reasoning) + String(p.reasoning ?? "")).slice(-12000),
        content: ((fresh ? "" : current.content) + String(p.content ?? "")).slice(-40000),
        tokens,
        tokensPerSecond: measured ?? current.tokensPerSecond,
      };
    });
  });
  return stream;
}

function ChatContext({ model, turn, running, liveTokens, liveTokensPerSecond, draft }: {
  model: InstalledModel; turn?: ChatTurn; running: boolean; liveTokens: number; liveTokensPerSecond: number | null; draft: string;
}) {
  const snapshot = turn?.events.findLast((event) => event.type === "node.context" && event.payload.model_key === model.model_key)?.payload;
  const granted = typeof snapshot?.context_length === "number" && snapshot.context_length > 0
    ? snapshot.context_length
    : model.loaded_instances?.find((instance) => (instance.context_length ?? 0) > 0)?.context_length;
  // A turn from before a model's window was capped can carry a larger figure: the panel
  // shows what the next message can use, never more than the model is offered now.
  const limit = granted != null && model.max_context_length
    ? Math.min(granted, model.max_context_length)
    : granted ?? model.max_context_length;
  const input = typeof snapshot?.input_tokens === "number" ? snapshot.input_tokens : null;
  const output = typeof snapshot?.output_tokens === "number" ? snapshot.output_tokens : running ? liveTokens : null;
  const tuned = turn?.stats?.model_key === model.model_key ? turn.stats : undefined;
  const speed = running ? liveTokensPerSecond ?? tuned?.tokens_per_second ?? null : tuned?.tokens_per_second ?? null;
  const used = input === null ? null : input + (output ?? 0);
  const ratio = limit && used !== null ? used / limit : null;
  const fill = ratio === null ? 0 : Math.min(ratio * 100, 100);
  const inputFill = limit && input !== null ? Math.min((100 * input) / limit, fill) : 0;
  const estimated = snapshot?.estimated !== false;
  const draftTokens = Math.ceil(draft.trim().length / 3.5);
  const amount = (value: number | null | undefined) => value == null ? "—" : tokenFormat.format(value);
  const fullAmount = (value: number | null | undefined) => value == null ? "—" : fullTokenFormat.format(value);

  return (
    <details className="mb-2 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs">
      <summary className="cursor-pointer text-ink-2">
        <span className="ml-1 font-medium text-ink">{t("Context")}</span>
        <span className="float-right font-mono tabular-nums" title={limit ? fullAmount(limit) : undefined}>
          {used !== null ? <>{estimated && "≈ "}{amount(used)} / </> : null}
          {limit ? amount(limit) : t("Context limit unavailable")}
          {ratio !== null && <> · {percentFormat.format(ratio)}</>}
          {speed != null && <span className="ml-2 font-semibold text-bad">{tps(speed)}</span>}
        </span>
        {ratio !== null && (
          <span
            role="meter" aria-label={t("Context usage")} aria-valuemin={0} aria-valuemax={100} aria-valuenow={fill}
            className="mt-1 flex h-1 overflow-hidden rounded-full bg-raised"
          >
            <span className="bg-accent" style={{ width: `${inputFill}%` }} />
            <span className="bg-ok" style={{ width: `${fill - inputFill}%` }} />
          </span>
        )}
      </summary>
      <dl className="mt-2 grid grid-cols-[1fr_auto] gap-x-3 gap-y-1 text-ink-2">
        <dt>{snapshot ? t("Context window used") : granted ? t("Loaded context window") : t("Model maximum context")}</dt>
        <dd className="font-mono tabular-nums">{fullAmount(limit)}</dd>
        {input !== null && (
          <>
            <dt>{t("Input tokens")}</dt><dd className="font-mono tabular-nums">{fullAmount(input)}</dd>
            <dt>{t("Output tokens")}</dt><dd className="font-mono tabular-nums">{fullAmount(output)}</dd>
            {limit && used !== null ? <>
              <dt>{t("Tokens available")}</dt><dd className="font-mono tabular-nums">{fullAmount(Math.max(0, limit - used))}</dd>
            </> : null}
          </>
        )}
        <dt>{t("Tokens per second")}</dt>
        <dd className="font-mono font-semibold tabular-nums text-bad">{speed != null ? tps(speed) : t("Not measured")}</dd>
        {draftTokens > 0 && <>
          <dt>{t("Draft tokens (estimated)")}</dt><dd className="font-mono tabular-nums">≈ {amount(draftTokens)}</dd>
        </>}
      </dl>
      {snapshot && (
        <p className="mt-2 text-ink-3">
          {running ? t("Current model call") : t("Last model call")} · {estimated ? t("Estimated token usage") : t("Token usage reported by the runtime")}
        </p>
      )}
    </details>
  );
}

function ChatView({ chatId, models, providers, onChanged }: { chatId: string | null; models: InstalledModel[]; providers: CloudProvider[]; onChanged: () => void }) {
  const toast = useApp((s) => s.toast);
  const navigate = useApp((s) => s.navigate);
  const [chat, setChat] = useState<ChatDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [model, setModel] = useState(rememberedModel);
  const [contextOverrides, setContextOverrides] = useState<Record<string, "auto" | number>>({});
  const preferredContext = useApp((s) => s.settings?.models.default_context_length ?? DEFAULT_CONTEXT);
  const cloudContext = useApp((s) => s.settings?.cloud.max_context ?? 200_000);
  const [blenderOverride, setBlenderOverride] = useState<boolean | null>(null);
  const [presetOverride, setPresetOverride] = useState<BlenderPreset | "" | null>(null);
  const [images, setImages] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);
  const [eccOpen, setEccOpen] = useState(false);
  const [eccOverride, setEccOverride] = useState<string[] | null>(null);
  const imageInput = useRef<HTMLInputElement>(null);
  const blenderStatus = useLoad(() => api.get<ChatBlenderStatus>("/api/chats/blender"));
  const bottom = useRef<HTMLDivElement>(null);

  const refresh = () => {
    if (!chatId) return;
    api
      .get<ChatDetail>(`/api/chats/${chatId}`)
      .then((data) => {
        setChat(data);
        setError(null);
      })
      .catch((err: unknown) => setError(errorMessage(err)));
  };
  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chatId]);

  const turns = chat?.turns ?? [];
  const working = turns.find((turn) => !TERMINAL.has(turn.status)) ?? null;
  const workingId = working?.id ?? null;
  useInterval(refresh, working ? 2000 : null);

  // Text as the model writes it.
  const stream = useAnswerStream(workingId, (type) => {
    if (type === "run.followed" || type === "run.completed") onChanged();
    refresh();
  });

  // The model of this chat, else the one used last, else the first one there is.
  const chosen = models.find((m) => m.model_key === model) ?? models.find((m) => m.model_key === chat?.model_key) ?? models[0] ?? null;
  const localModel = chosen && !isCloudKey(chosen.model_key) ? chosen : null;
  const acceptsImages = localModel?.vision === true && (localModel.model_key === STRATA_KEY || localModel.model_key === INKLING_KEY);
  const eccSelection = eccOverride ?? chat?.ecc_ids ?? [];
  // Blender is offered for every local model: the MCP tools are the same, whatever runs them.
  const blenderAvailable = localModel !== null && blenderStatus.data?.available === true;
  const blenderEnabled = blenderAvailable && (blenderOverride ?? chat?.blender ?? true);
  const blenderPreset = blenderEnabled && acceptsImages ? (presetOverride ?? chat?.blender_preset ?? "") : "";
  const limit = chosen && !localModel ? Math.min(chosen.max_context_length ?? cloudContext, cloudContext) : chosen?.max_context_length;
  const defaultChoice = limit ? Math.min(preferredContext, limit) : preferredContext;
  const savedChoice = (chosen ? contextOverrides[chosen.model_key] : undefined)
    ?? (chat?.model_key === chosen?.model_key ? chat?.context_length : undefined);
  const contextChoice = savedChoice === "auto" || (typeof savedChoice === "number" && (!limit || savedChoice <= limit))
    ? savedChoice : defaultChoice;
  const windows = contextWindows(limit, typeof contextChoice === "number" ? contextChoice : defaultChoice);
  useEffect(() => {
    if (chat?.model_key && models.some((m) => m.model_key === chat.model_key)) setModel(chat.model_key);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chat?.id]);
  const pickModel = (key: string) => {
    setModel(key);
    setImages([]);
    try {
      window.localStorage.setItem(MODEL_KEY, key);
    } catch {
      // Not remembered this time.
    }
  };

  const count = turns.length;
  const written = stream?.tokens ?? 0;
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [count, written, working?.status]);

  const attachImages = (files: File[]) => {
    if (!acceptsImages || busy || !files.length) return;
    if (files.length + images.length > 4 || files.some((file) => !validAttachment(file))) {
      toast({ tone: "bad", title: t("Attach up to four photos or videos. Photos must be at most 5 MB.") });
      return;
    }
    setImages((current) => [...current, ...files]);
  };

  const send = async (message: string, source: RunSource, approval: ApprovalMode) => {
    if (!chosen) return;
    setBusy(true);
    try {
      const attachments: string[] = [];
      for (const file of acceptsImages ? images : []) {
        try {
          attachments.push(await encodeAttachment(file));
        } catch {
          throw new Error(t("Could not read {name}. For video, try MP4 with H.264.", { name: file.name }));
        }
      }
      const data = await api.post<{ chat: string; run?: string; queued?: boolean }>(chatId ? `/api/chats/${chatId}/messages` : "/api/chats", {
        message, model_key: chosen.model_key, approval, queue: working !== null, blender: blenderEnabled, ...sourcePayload(source),
        ecc_ids: eccSelection,
        ...(blenderPreset ? { blender_preset: blenderPreset } : {}),
        context_length: contextChoice,
        ...(attachments.length ? { images: attachments, attachment_labels: images.map((file) =>
          attachmentKind(file) === "video" ? `Video frames, in chronological order: ${file.name}` : `Photo: ${file.name}`) } : {}),
      });
      setImages([]);
      onChanged();
      if (!chatId) navigate("chat", { chat: data.chat });
      else refresh();
    } catch (err) {
      toast({ tone: "bad", title: t("Could not send the message"), body: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  };
  const openScene = () => {
    if (!chatId) return;
    void api.post(`/api/chats/${chatId}/blender/open`, {}).catch((err: unknown) =>
      toast({ tone: "bad", title: t("Could not open Blender"), body: errorMessage(err) }));
  };
  const stop = () => {
    if (workingId) void api.post(`/api/runs/${workingId}/cancel`).then(refresh);
  };
  const unqueue = () => {
    if (workingId) void api.del(`/api/runs/${workingId}/queued`).then(refresh);
  };
  const decide = (runId: string, approval: PendingApproval, approved: boolean, comment: string) => {
    api
      .post(`/api/runs/${runId}/approvals/${approval.id}`, { approved, comment })
      .then(refresh)
      .catch((err: unknown) => toast({ tone: "bad", title: t("Decision not recorded"), body: errorMessage(err) }));
  };

  if (chatId && error && !chat) return <div className="p-7"><Note tone="bad">{error}</Note></div>;
  if (chatId && !chat) return <div className="flex-1 p-7"><SkeletonRows rows={4} height={56} /></div>;

  const source = chat ? sourceFromEvent({ source: chat.source, protect_existing: true }) : undefined;
  return (
    <div className="flex min-h-0 min-w-0 flex-1 flex-col">
      {eccOpen && <EccPicker ids={eccSelection} onClose={() => setEccOpen(false)} onUse={(ids) => {
        setEccOverride(ids);
        setEccOpen(false);
      }} />}
      <div className="flex shrink-0 flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-line px-6 py-2.5">
        <div className="min-w-0">
          <h1 className="truncate text-base font-semibold tracking-tight">{chat ? chat.title : t("New chat")}</h1>
          {source && source.kind !== "none" && (
            <p className="selectable flex items-center gap-1.5 truncate font-mono text-xs text-ink-3">
              {source.kind === "github" ? <FolderGit2 size={12} aria-hidden /> : <FolderOpen size={12} aria-hidden />}
              {source.kind === "github" ? `github.com/${repoName(source.url)}${source.branch ? ` (${source.branch})` : ""}` : source.path}
            </p>
          )}
        </div>
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <label htmlFor="chat-model" className="text-xs text-ink-3">
            {t("Model")}
          </label>
          <Select id="chat-model" value={chosen?.model_key ?? ""} onChange={(event) => pickModel(event.target.value)} className="h-8 max-w-[340px] text-xs" disabled={models.length === 0}>
            <ModelOptions models={models} providers={providers} label={sizeLabel} />
          </Select>
          {chosen && modelProfileText(chosen) && (
            <span className="max-w-[420px] text-2xs leading-tight text-ink-3" title={modelProfileText(chosen)}>
              {modelProfileText(chosen)}
            </span>
          )}
          {chosen && (
            <label className="flex items-center gap-2 text-xs text-ink-3">
              {t("Context window")}
              <Select value={contextChoice} title={t("Applies to the next message.")} className="h-8 text-xs" onChange={(event) => {
                const value = event.target.value;
                setContextOverrides((current) => ({ ...current, [chosen.model_key]: value === "auto" ? "auto" : Number(value) }));
              }}>
                <option value="auto">{t("Automatic")}</option>
                {windows.map((size) => <option key={size} value={size}>{contextLabel(size)}</option>)}
              </Select>
            </label>
          )}
          {localModel && (
            <Button size="sm" variant="ghost" aria-pressed={blenderEnabled} disabled={!blenderAvailable}
              icon={<Box size={13} aria-hidden />}
              title={blenderAvailable
                ? (blenderStatus.data?.version
                  ? t("Blender MCP {version} ready — use Blender automatically when the request needs it", { version: blenderStatus.data.version })
                  : t("Use Blender automatically when the request needs it"))
                : t("Blender could not be found on this PC.")}
              className={cx(blenderEnabled && "bg-raised text-ok")}
              onClick={() => setBlenderOverride(!blenderEnabled)}>
              {blenderStatus.data?.version ? `${t("Blender")} ${blenderStatus.data.version}` : t("Blender")}
            </Button>
          )}
          {blenderEnabled && (
            <label className="flex items-center gap-2 text-xs text-ink-3">
              {t("Blender workflow")}
              <Select value={blenderPreset} disabled={!acceptsImages} className="h-8 text-xs" onChange={(event) => {
                const next = event.target.value;
                setPresetOverride(next === "archviz" || next === "drovex" ? next : "");
              }} title={acceptsImages ? t("Preview and revise with the selected model") : t("Choose Qwen4 Compact or Inkling 2 Mini with vision to use images.")}>
                <option value="">{t("Standard")}</option>
                <option value="archviz">{t("Blender Skills · Archviz")}</option>
                <option value="drovex">{t("Drovex Technique")}</option>
              </Select>
            </label>
          )}
          {chat?.blender_has_scene && (
            <Button size="sm" variant="ghost" onClick={openScene} icon={<ExternalLink size={12} aria-hidden />}>
              {t("Open scene")}
            </Button>
          )}
          <CloudModelsLink models={models} />
          {working && (
            <Button size="sm" variant="danger" icon={<Square size={11} />} onClick={stop}>
              {t("Stop")}
            </Button>
          )}
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        {turns.length === 0 ? (
          <div className="mx-auto max-w-[620px] px-6 pt-16">
            <h2 className="text-xl font-semibold tracking-tight">{t("Chat with one model")}</h2>
            <p className="mt-2 max-w-[60ch] text-sm leading-relaxed text-ink-2">
              {t("One model answers, with no team around it. Pick the model above and write below. With the + you give it a folder on this PC or one of your GitHub repositories to read and work in.")}
            </p>
            {models.length === 0 && (
              <div className="mt-4">
                <Note tone="warn" action={<Button size="sm" onClick={() => navigate("models")}>{t("Explore Models")}</Button>}>
                  {t("No model is installed in LM Studio yet. Download one first.")}
                </Note>
              </div>
            )}
          </div>
        ) : (
          <div className="mx-auto grid w-full max-w-[860px] gap-7 px-6 py-6">
            {turns.map((turn) => (
              <Turn key={turn.id} chatId={chatId ?? undefined} turn={turn} stream={turn.id === workingId ? (stream ?? undefined) : undefined} onDecide={(approval, approved, comment) => decide(turn.id, approval, approved, comment)} />
            ))}
          </div>
        )}
        <div ref={bottom} />
      </div>

      <div className={cx("shrink-0 border-t border-line bg-panel px-4 pt-3 pb-2.5", dragging && "ring-2 ring-inset ring-accent")}
        onDragOver={(event) => {
          if (!event.dataTransfer.types.includes("Files")) return;
          event.preventDefault();
          event.dataTransfer.dropEffect = acceptsImages && !busy ? "copy" : "none";
          setDragging(acceptsImages && !busy);
        }}
        onDragLeave={(event) => {
          if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) setDragging(false);
        }}
        onDrop={(event) => {
          if (!event.dataTransfer.files.length) return;
          event.preventDefault();
          setDragging(false);
          if (!acceptsImages) toast({ tone: "info", title: t("Choose Qwen4 Compact or Inkling 2 Mini with vision to attach photos and videos.") });
          else attachImages(Array.from(event.dataTransfer.files));
        }}>
        <RunComposer
          key={chatId ?? "new"}
          busy={busy}
          initialSource={source}
          initialApproval={chat?.approval === "bypass" ? "bypass" : undefined}
          placeholder={chosen ? t("Write to {model}", { model: chosen.display_name }) : t("Install a model to chat")}
          running={working !== null}
          queued={working?.queued ?? null}
          onUnqueue={unqueue}
          onStop={stop}
          clearOnSend
          abovePrompt={chosen ? (draft) => (
            <>
              <ChatContext model={chosen} turn={working ?? turns.at(-1)} running={working !== null} liveTokens={written}
                liveTokensPerSecond={stream?.tokensPerSecond ?? null} draft={draft} />
              <Button size="sm" variant="ghost" className="mb-2" disabled={busy} onClick={() => setEccOpen(true)}>
                {eccSelection.length ? t("ECC skills ({n})", { n: eccSelection.length }) : t("ECC skills")}
              </Button>
              {acceptsImages && (
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  <input ref={imageInput} type="file" accept={MEDIA_ACCEPT} multiple hidden onChange={(event) => {
                    attachImages(Array.from(event.currentTarget.files ?? []));
                    event.currentTarget.value = "";
                  }} />
                  <Button size="sm" variant="ghost" disabled={busy} icon={<ImagePlus size={14} aria-hidden />} onClick={() => imageInput.current?.click()}>
                    {t("Attach photos or videos")}
                  </Button>
                  {images.map((image, index) => (
                    <span key={`${index}-${image.name}`} className="inline-flex max-w-full items-center gap-1 rounded-full bg-raised pl-3 text-xs text-ink-2">
                      <span className="truncate" title={image.name}>{image.name}{attachmentKind(image) === "video" ? ` · ${t("6 frames")}` : ""}</span>
                      <IconButton label={t("Remove {name}", { name: image.name })} disabled={busy} onClick={() => setImages((files) => files.filter((_, i) => i !== index))}>
                        <X size={12} aria-hidden />
                      </IconButton>
                    </span>
                  ))}
                </div>
              )}
            </>
          ) : undefined}
          onStart={send}
        />
      </div>
    </div>
  );
}

/**
 * The questions asked about a session's work once it ended, under its result. Each is answered
 * by one model in the place the team worked; the team does not run again.
 */
export function SessionQuestions({ runId, version }: { runId: string; version: number }) {
  const toast = useApp((s) => s.toast);
  const [chat, setChat] = useState<ChatDetail | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const refresh = () => {
    api
      .get<{ chat: ChatDetail | null }>(`/api/runs/${runId}/questions`)
      .then((data) => setChat(data.chat))
      .catch(() => undefined);
  };
  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runId, version]);

  const turns = chat?.turns ?? [];
  const working = turns.find((turn) => !TERMINAL.has(turn.status)) ?? null;
  const workingId = working?.id ?? null;
  useInterval(refresh, working ? 2000 : null);
  const stream = useAnswerStream(workingId, refresh);
  const written = stream?.tokens ?? 0;
  useEffect(() => {
    if (turns.length > 0) bottom.current?.scrollIntoView({ block: "end" });
  }, [turns.length, written]);

  if (!chat || turns.length === 0) return null;
  const decide = (turnId: string, approval: PendingApproval, approved: boolean, comment: string) => {
    api
      .post(`/api/runs/${turnId}/approvals/${approval.id}`, { approved, comment })
      .then(refresh)
      .catch((err: unknown) => toast({ tone: "bad", title: t("Decision not recorded"), body: errorMessage(err) }));
  };
  const stop = () => {
    if (workingId) void api.post(`/api/runs/${workingId}/cancel`).then(refresh);
  };
  return (
    <section aria-label={t("Questions about this work")} className="mt-6 grid max-w-[860px] gap-6 border-t border-line pt-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm text-ink-2">{t("Questions about this work")}</span>
        <span className="flex items-center gap-2 text-xs text-ink-3">
          {t("answered by {model}, without running the team again", { model: chat.model_key })}
          {working && (
            <Button size="sm" variant="danger" icon={<Square size={11} />} onClick={stop}>
              {t("Stop")}
            </Button>
          )}
        </span>
      </div>
      {turns.map((turn) => (
        <Turn key={turn.id} turn={turn} stream={turn.id === workingId ? (stream ?? undefined) : undefined} onDecide={(approval, approved, comment) => decide(turn.id, approval, approved, comment)} />
      ))}
      <div ref={bottom} />
    </section>
  );
}

export function ChatPage() {
  const routeChat = useApp((s) => s.params.chat);
  const navigate = useApp((s) => s.navigate);
  const toast = useApp((s) => s.toast);
  const chats = useLoad(() => api.get<{ chats: ChatInfo[] }>("/api/chats"));
  useInterval(chats.reload, 5000);
  // Local models, then the cloud ones that have a key (Settings > Cloud models), spelled like local ones.
  const { installed, all: models, providers } = useModelChoices("/api/chats/models");
  const list = chats.data?.chats ?? [];

  const remove = (id: string) => {
    api
      .del(`/api/chats/${id}`)
      .then(() => {
        if (id === routeChat) navigate("chat");
        chats.reload();
      })
      .catch((err: unknown) => toast({ tone: "bad", title: t("Could not delete"), body: errorMessage(err) }));
  };

  return (
    <div className="flex min-h-0 flex-1">
      <div className="flex w-[250px] shrink-0 flex-col border-r border-line bg-panel">
        <div className="flex h-12 shrink-0 items-center justify-between border-b border-line px-4">
          <span className="text-sm font-semibold">{t("Chat")}</span>
          <Button size="sm" icon={<MessageSquarePlus size={13} />} onClick={() => navigate("chat")}>
            {t("New")}
          </Button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto p-2">
          {chats.loading && !chats.data && <SkeletonRows rows={4} height={40} />}
          {chats.data && list.length === 0 && <p className="px-2 py-3 text-xs text-ink-3">{t("No chats yet. Each conversation with a model appears here.")}</p>}
          <ul className="grid gap-px">
            {list.map((chat) => {
              const active = chat.id === routeChat;
              return (
                <li key={chat.id} className="group relative">
                  <button
                    type="button"
                    onClick={() => navigate("chat", { chat: chat.id })}
                    aria-current={active ? "true" : undefined}
                    className={cx("grid w-full grid-cols-[10px_1fr] items-baseline gap-2 rounded-md px-2 py-1.5 text-left transition-colors duration-150", active ? "bg-raised" : "hover:bg-surface")}
                  >
                    <span className="pt-1">
                      <StatusDot tone={chat.active ? "accent" : "off"} pulse={chat.active} />
                    </span>
                    <span className="min-w-0">
                      <span className={cx("block truncate text-sm", active ? "text-ink" : "text-ink-2")}>{chat.title}</span>
                      <span className="block truncate text-2xs text-ink-3">
                        {chat.active ? t("Answering") : timeAgo(chat.updated_at)} · {chat.model_key}
                      </span>
                    </span>
                  </button>
                  {!chat.active && (
                    <IconButton label={t("Delete {name}", { name: chat.title })} onClick={() => remove(chat.id)} className="absolute top-1.5 right-1 opacity-0 group-hover:opacity-100 focus:opacity-100">
                      <Trash2 size={13} />
                    </IconButton>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      </div>
      {installed.loading && !installed.data ? (
        <div className="flex-1 p-7">
          <SkeletonRows rows={4} height={56} />
        </div>
      ) : installed.error && !installed.data && models.length === 0 ? (
        <div className="flex-1 px-8">
          <EmptyState title={t("LM Studio is not reachable")}>{installed.error}</EmptyState>
        </div>
      ) : (
        <ChatView key={routeChat ?? "new"} chatId={routeChat ?? null} models={models} providers={providers} onChanged={chats.reload} />
      )}
    </div>
  );
}
