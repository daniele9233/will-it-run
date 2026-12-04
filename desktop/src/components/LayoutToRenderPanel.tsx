import { useRef, useState } from "react";
import { Clapperboard, ImagePlus, Play, X } from "lucide-react";
import { Button } from "./ui";
import { VideoJobProgress, type VideoJob } from "./VideoJobProgress";
import { api } from "../lib/api";
import { t } from "../lib/i18n";
import { layoutFrameOptions, layoutSizes, layoutTrimNote, type LayoutInfo } from "../lib/layout";
import type { VideoModel } from "../lib/types";

interface Picture { name: string; data: string; file: string }
interface Extra extends Picture { frame: number; strength: number }
const inputStyle = "w-full rounded-md border border-line bg-bg p-2 text-sm text-ink";

async function dataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => { const r = new FileReader(); r.onload = () => resolve(String(r.result)); r.onerror = reject; r.readAsDataURL(file); });
}

/** LTX 2.5 — Layout to Render: a grey layout animation and a Look Still in, a finished shot with the same camera out. */
export function LayoutToRenderPanel({ model, engineReady, locked, job, last, onAction }: {
  model: VideoModel; engineReady: boolean; locked: boolean; job?: VideoJob; last?: VideoJob;
  onAction: (run: () => Promise<unknown>) => Promise<void>;
}) {
  const [layout, setLayout] = useState<LayoutInfo | null>(null);
  const [layoutPreview, setLayoutPreview] = useState("");
  const [look, setLook] = useState<Picture | null>(null);
  const [extras, setExtras] = useState<Extra[]>([]);
  const [prompt, setPrompt] = useState("");
  const [size, setSize] = useState("");
  const [frames, setFrames] = useState(0);
  const [seed, setSeed] = useState(42);
  const [adapterStrength, setAdapterStrength] = useState(1);
  const [videoStrength, setVideoStrength] = useState(1);
  const [uploading, setUploading] = useState("");
  const layoutInput = useRef<HTMLInputElement>(null);
  const lookInput = useRef<HTMLInputElement>(null);
  const extraInput = useRef<HTMLInputElement>(null);
  const sizes = layout ? layoutSizes(layout.width, layout.height) : [];
  const frameOptions = layout ? layoutFrameOptions(layout.usable_frames) : [];
  const [width = 0, height = 0] = (size || (sizes[0] ? `${sizes[0][0]}x${sizes[0][1]}` : "")).split("x").map(Number);
  const count = frames || frameOptions.at(-1) || 0;
  const limit = model.max_images - 1;
  const toolWords = /\b(clay|blockout|blender|unreal|viewport|playblast)\b/i.test(prompt);
  const ready = model.ready && !!layout && layout.fps_ok && !!look && !!prompt.trim() && sizes.length > 0 && count > 0 && !job;

  async function chooseLayout(file: File) {
    if (file.size > 300 * 1024 * 1024) { await onAction(async () => { throw new Error(t("Choose a layout video of at most 300 MB.")); }); return; }
    setUploading("layout");
    try {
      await onAction(async () => {
        const info = await api.post<LayoutInfo>("/api/videos/layout", { filename: file.name, data: await dataUrl(file) });
        setLayout(info); setSize(""); setFrames(0); setExtras([]);
        if (layoutPreview) URL.revokeObjectURL(layoutPreview);
        setLayoutPreview(URL.createObjectURL(file));
      });
    } finally { setUploading(""); if (layoutInput.current) layoutInput.current.value = ""; }
  }

  async function picture(file: File): Promise<Picture> {
    if (file.size > 40 * 1024 * 1024) throw new Error(t("The picture is larger than 40 MB."));
    const data = await dataUrl(file);
    const result = await api.post<{ name: string }>("/api/images/upload", { filename: `layout-look-${crypto.randomUUID()}-${file.name.slice(-80)}`, data });
    return { name: result.name, data, file: file.name };
  }

  async function chooseLook(file: File) {
    setUploading("look");
    try { await onAction(async () => setLook(await picture(file))); }
    finally { setUploading(""); if (lookInput.current) lookInput.current.value = ""; }
  }

  async function addExtra(file: File) {
    setUploading("extra");
    try {
      await onAction(async () => {
        const added = await picture(file);
        setExtras(list => [...list, { ...added, frame: count - 1, strength: 1 }].sort((a, b) => a.frame - b.frame));
      });
    } finally { setUploading(""); if (extraInput.current) extraInput.current.value = ""; }
  }

  function generate() {
    return onAction(() => api.post("/api/videos/generate", {
      model_key: model.key, input_mode: "layout", layout_video: layout?.name, prompt, width, height, frames: count, seed,
      images: [look?.name, ...extras.map(e => e.name)], keyframe_frames: extras.map(e => e.frame),
      keyframe_strengths: extras.map(e => e.strength), adapter_strength: adapterStrength, video_strength: videoStrength,
    }));
  }

  const badFrames = extras.some((e, i) => e.frame < 1 || e.frame >= count || (i > 0 && e.frame <= (extras[i - 1]?.frame ?? 0)));
  return <section className="grid gap-4 rounded-xl border border-line bg-surface p-4" aria-label={t("Layout to Render")}>
    <h2 className="flex items-center gap-2 font-semibold"><Clapperboard size={18} />{t("Layout to Render")}</h2>
    <p className="text-sm text-ink-2">{t("The layout video sets the camera, the movement and where every object sits; the Look Still sets palette, light and materials. Output frame i is layout frame i.")}</p>

    <div className="grid gap-2 text-sm">
      <p className="font-medium">{t("Layout video (clay or blocking render, 24 FPS)")}</p>
      <input ref={layoutInput} className="hidden" type="file" accept="video/mp4,video/quicktime,video/webm" aria-label={t("Layout video (clay or blocking render, 24 FPS)")} onChange={e => { const f = e.target.files?.[0]; if (f) void chooseLayout(f); }} />
      <Button className="min-h-11 justify-start" icon={<Clapperboard size={18} />} loading={uploading === "layout"} disabled={!engineReady || locked} onClick={() => layoutInput.current?.click()}>{layout ? t("Replace the layout video") : t("Choose the layout video")}</Button>
      {layout && <>
        {layoutPreview && <video src={layoutPreview} className="w-full rounded-md border border-line" muted loop controls aria-label={t("Layout video preview")} />}
        <p className="text-xs text-ink-2">{layout.width} × {layout.height} · {layout.fps != null ? `${Number(layout.fps.toFixed(3))} FPS` : t("Unknown frame rate")} · {layout.frames} {t("frames")}</p>
        {!layout.fps_ok && <p role="alert" className="text-sm text-bad">{t("Render the layout at 24 FPS: the model follows the layout's own timing.")}</p>}
        {layoutTrimNote(layout) && <p className="text-xs text-warn">{layoutTrimNote(layout)}</p>}
        {sizes.length === 0 && <p role="alert" className="text-sm text-bad">{t("No size divisible by 64 keeps this layout's shape. Render the layout at 1920 × 1088 or 1024 × 576.")}</p>}
      </>}
    </div>

    <div className="grid gap-2 text-sm">
      <p className="font-medium">{t("Look Still (the art-directed first frame)")}</p>
      <input ref={lookInput} className="hidden" type="file" accept="image/png,image/jpeg,image/webp" aria-label={t("Look Still (the art-directed first frame)")} onChange={e => { const f = e.target.files?.[0]; if (f) void chooseLook(f); }} />
      <Button className="min-h-11 justify-start" icon={<ImagePlus size={18} />} loading={uploading === "look"} disabled={!engineReady || locked} onClick={() => lookInput.current?.click()}>{look ? t("Replace the Look Still") : t("Choose the Look Still")}</Button>
      {look && <img src={look.data} alt={t("Look Still")} className="w-full rounded-md border border-line object-cover" />}
      <p className="text-xs text-ink-3">{t("Make it from the first frame of the same layout with any image model: same camera, same objects. Do not use the grey clay frame itself.")}</p>
    </div>

    <div className="grid gap-2 text-sm">
      <div className="flex items-baseline justify-between"><p className="font-medium">{t("Extra keyframes (optional)")}</p><span className="text-xs text-ink-3">{extras.length} / {limit}</span></div>
      <input ref={extraInput} className="hidden" type="file" accept="image/png,image/jpeg,image/webp" aria-label={t("Extra keyframes (optional)")} onChange={e => { const f = e.target.files?.[0]; if (f) void addExtra(f); }} />
      {extras.map((item, index) => <div key={item.name} className="grid grid-cols-[80px_1fr] gap-2 rounded-md border border-line bg-bg p-2">
        <img src={item.data} alt={t("Keyframe picture {number}", { number: index + 2 })} className="h-14 w-20 rounded object-cover" />
        <div className="grid gap-1 text-xs text-ink-2">
          <div className="flex justify-between gap-2"><span className="truncate">{item.file}</span><button type="button" aria-label={t("Remove keyframe {number}", { number: index + 2 })} className="text-ink-2 hover:text-bad" disabled={locked} onClick={() => setExtras(extras.filter((_, i) => i !== index))}><X size={14} /></button></div>
          <label className="flex items-center gap-2">{t("At frame")}<input className="w-20 rounded border border-line bg-surface px-1" type="number" min={1} max={Math.max(1, count - 1)} value={item.frame} disabled={locked} onChange={e => setExtras(extras.map((x, i) => i === index ? { ...x, frame: Number(e.target.value) } : x))} /></label>
          <label className="flex items-center gap-2">{t("Strength")}<input className="w-20 rounded border border-line bg-surface px-1" type="number" min={0} max={1} step={0.05} value={item.strength} disabled={locked} onChange={e => setExtras(extras.map((x, i) => i === index ? { ...x, strength: Number(e.target.value) } : x))} /></label>
        </div>
      </div>)}
      {extras.length < limit && <Button className="justify-start" icon={<ImagePlus size={16} />} loading={uploading === "extra"} disabled={!engineReady || locked || !layout} onClick={() => extraInput.current?.click()}>{t("Add a keyframe at a frame")}</Button>}
      {badFrames && <p role="alert" className="text-xs text-warn">{t("Extra keyframes go after the first frame, inside the clip, in increasing order.")}</p>}
      <p className="text-xs text-ink-3">{t("A mid and a last frame hold the look through longer shots. Render them from the same layout frame.")}</p>
    </div>

    <label className="grid gap-1 text-sm">{t("Describe the finished first frame")}<textarea className={inputStyle} rows={4} value={prompt} onChange={e => setPrompt(e.target.value)} /></label>
    <p className="text-xs text-ink-2">{t("One or two sentences about what the shot looks like. The camera comes from the layout: do not describe a different movement.")}</p>
    {toolWords && <p className="text-xs text-warn">{t("Leave out words like clay, Blender or viewport: they describe the tool, not the shot.")}</p>}

    {layout && sizes.length > 0 && <div className="grid grid-cols-2 gap-3">
      <label className="grid gap-1 text-sm">{t("Generation resolution")}<select className={inputStyle} value={`${width}x${height}`} disabled={locked} onChange={e => setSize(e.target.value)}>{sizes.map(([w, h]) => <option key={`${w}x${h}`} value={`${w}x${h}`}>{w} × {h}</option>)}</select></label>
      <label className="grid gap-1 text-sm">{t("Frames")}<select className={inputStyle} value={count} disabled={locked} onChange={e => setFrames(Number(e.target.value))}>{frameOptions.map(n => <option key={n} value={n}>{n} · {((n - 1) / 24).toFixed(2)} s</option>)}</select></label>
    </div>}
    <p className="text-xs text-ink-2">{t("Stage 1 at half size (8 steps), x2 latent upscaler, stage 2 at full size (3 steps); CFG 1, euler ancestral. The layout guides both stages. Output: silent MP4 at 24 FPS.")}</p>
    <div className="grid grid-cols-3 gap-3">
      <label className="grid gap-1 text-sm">{t("Seed")}<input className={inputStyle} type="number" min={0} max={2147483647} value={seed} disabled={locked} onChange={e => setSeed(Number(e.target.value))} /></label>
      <label className="grid gap-1 text-sm">{t("Adapter strength")}<input className={inputStyle} type="number" min={0} max={2} step={0.05} value={adapterStrength} disabled={locked} onChange={e => setAdapterStrength(Number(e.target.value))} /></label>
      <label className="grid gap-1 text-sm">{t("Layout strength")}<input className={inputStyle} type="number" min={0} max={1} step={0.05} value={videoStrength} disabled={locked} onChange={e => setVideoStrength(Number(e.target.value))} /></label>
    </div>
    <p className="text-xs text-ink-3">{t("Memory: the engine offloads weights it cannot keep on the GPU by itself and decodes in tiles. Longer clips and bigger sizes need more memory; if the engine runs out, try fewer frames or 1024 × 576.")}</p>
    <Button variant="primary" icon={<Play size={14} />} disabled={!ready || badFrames || locked} onClick={() => void generate()}>{t("Render the layout")}</Button>
    {(job || last) && <VideoJobProgress job={(job || last)!} />}
    {job && <Button onClick={() => void onAction(() => api.post(`/api/videos/jobs/${job.id}/cancel`))}>{t("Cancel")}</Button>}
    {!job && last?.status === "failed" && <p role="alert" className="text-sm text-bad">{last.error}</p>}
  </section>;
}
