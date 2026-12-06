import { useEffect, useRef, useState } from "react";
import { Clapperboard, Copy, ImagePlus, Play, X } from "lucide-react";
import { Button } from "./ui";
import { VideoJobProgress, type VideoJob } from "./VideoJobProgress";
import { api, inTauri } from "../lib/api";
import { t } from "../lib/i18n";
import { layoutFrameOptions, layoutSizes, layoutTrimNote, type LayoutInfo } from "../lib/layout";
import { copyText } from "../lib/masterPrompts";
import type { VideoModel } from "../lib/types";

interface Picture { name: string; data: string; file: string }
interface Extra extends Picture { frame: number; strength: number }
const SAMPLE = {
  path: `${import.meta.env.BASE_URL}layouts/fpv-skyscrapers/`,
  width: 1024,
  height: 576,
  frames: 217,
  anchors: ["first.png", "middle.png", "last.png"],
  prompt: "Live-action ultra-wide aerial cinematography in a real modern downtown at dusk. Fine anodized metal window frames, real office interiors behind slightly reflective structural glass, varied limestone and brushed aluminum panels, wet street with restrained amber reflections, atmospheric skyline and natural blue-orange exposure. Preserve the existing architecture, exact framing and relative placement. Documentary camera texture and realistic material scale.",
};

async function sampleFile(name: string) {
  const response = await fetch(SAMPLE.path + name);
  if (!response.ok) throw new Error(t("Could not load the FPV sample."));
  const blob = await response.blob();
  return new File([blob], name, { type: blob.type });
}

const inputStyle = "w-full rounded-md border border-line bg-bg p-2 text-sm text-ink";

async function dataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => { const r = new FileReader(); r.onload = () => resolve(String(r.result)); r.onerror = reject; r.readAsDataURL(file); });
}

/** LTX 2.5 — Layout to Render: a grey layout animation and a Look Still in, a finished shot with the same camera out. */
export function LayoutToRenderPanel({ model, engineReady, locked, job, last, onAction }: {
  model: VideoModel; engineReady: boolean; locked: boolean; job?: VideoJob; last?: VideoJob;
  onAction: (run: () => Promise<unknown>) => Promise<void>;
}) {
  const [sampleAvailable, setSampleAvailable] = useState(false);
  const [sample, setSample] = useState(false);
  const [brief, setBrief] = useState("");
  const [copyResult, setCopyResult] = useState<boolean>();
  const [layout, setLayout] = useState<LayoutInfo | null>(null);
  const [blendPath, setBlendPath] = useState("");
  const [referenceCount, setReferenceCount] = useState(3);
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
  const source = sample ? SAMPLE : layout;
  const sizes: [number, number][] = source ? layoutSizes(source.width, source.height) : blendPath ? [[1024, 576], [576, 1024]] : [];
  const recommended = sizes.find(([w, h]) => Math.max(w, h) <= 1024) ?? sizes[0];
  const frameOptions = sample ? [SAMPLE.frames] : layout ? layoutFrameOptions(layout.usable_frames) : blendPath ? [73, 97, 121, 161, 241] : [];
  const [width = 0, height = 0] = (size || (recommended ? recommended.join("x") : "")).split("x").map(Number);
  const count = frames || (blendPath ? frameOptions[0] : frameOptions.at(-1)) || 0;
  const limit = model.max_images - 1;
  const toolWords = /\b(clay|blockout|blender|unreal|viewport|playblast)\b/i.test(prompt);
  const ready = engineReady && model.ready && (sample || !!blendPath || !!layout?.fps_ok) && (sample || !!referenceCount || !!look)
    && !!prompt.trim() && sizes.length > 0 && count > 0 && !job;
  const blenderPrompt = [
    t("Shot brief"), brief.trim() || t("[Describe the subject, camera movement, atmosphere and duration.]"),
    "",
    t("Build one continuous shot with a single animated camera. Define its trajectory, lens and timing in Blender. Use 24 FPS and the aspect ratio requested in the brief."),
    t("Prepare a readable blockout and a beauty view from the same camera, with identical frame numbers and framing. Use clear silhouettes and flat colors without motion blur or depth of field in the blockout. Add materials and lighting in the beauty view."),
    t("Check close passes, occlusions and contacts. Use the same timeline for the camera, moving objects and any speed changes. Mark key events and bake simulations when needed."),
    t("Save the .blend with its required assets. Export the blockout as a 24 FPS MP4 and the first beauty frame as a PNG from that exact layout frame. Keep the same crop and aspect ratio."),
  ].join("\n");

  useEffect(() => {
    const controller = new AbortController();
    fetch(SAMPLE.path + SAMPLE.anchors[0], { signal: controller.signal })
      .then(response => setSampleAvailable(response.ok && response.headers.get("content-type")?.startsWith("image/") === true))
      .catch(() => undefined);
    return () => controller.abort();
  }, []);

  useEffect(() => () => {
    if (layoutPreview) URL.revokeObjectURL(layoutPreview);
  }, [layoutPreview]);

  function selectSample() {
    setSample(true);
    setLayout(null);
    setLayoutPreview("");
    setBlendPath("");
    setLook(null);
    setExtras([]);
    setSize("");
    setFrames(0);
    setSeed(42);
    setAdapterStrength(1);
    setVideoStrength(1);
    setPrompt(SAMPLE.prompt);
  }

  async function uploadLayout(file: File) {
    return api.post<LayoutInfo>("/api/videos/layout", { filename: file.name, data: await dataUrl(file) });
  }

  async function chooseLayout(file: File) {
    if (file.size > 300 * 1024 * 1024) { await onAction(async () => { throw new Error(t("Choose a layout video of at most 300 MB.")); }); return; }
    setUploading("layout");
    try {
      await onAction(async () => {
        const info = await uploadLayout(file);
        setSample(false); setLayout(info); setBlendPath(""); setSize(""); setFrames(0); setExtras([]);
        if (sample) setLook(null);
        setLayoutPreview(URL.createObjectURL(file));
      });
    } finally { setUploading(""); if (layoutInput.current) layoutInput.current.value = ""; }
  }

  async function chooseBlend() {
    const { open } = await import("@tauri-apps/plugin-dialog");
    const selected = await open({ multiple: false, filters: [{ name: "Blender", extensions: ["blend"] }] });
    if (typeof selected !== "string") return;
    setSample(false); setLayoutPreview(""); setLayout(null); setBlendPath(selected);
    setSize(""); setFrames(0); setExtras([]);
    if (!referenceCount) setReferenceCount(3);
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
    return onAction(async () => {
      let layoutName = layout?.name;
      let references = referenceCount || !look ? [] : [look.name, ...extras.map(e => e.name)];
      let indices = referenceCount ? [] : extras.map(e => e.frame);
      let strengths = referenceCount ? [] : extras.map(e => e.strength);
      if (sample) {
        const sampleLayout = await uploadLayout(await sampleFile("layout.mp4"));
        layoutName = sampleLayout.name;
        const guides = await Promise.all(SAMPLE.anchors.map(async name => picture(await sampleFile(name))));
        references = guides.map(guide => guide.name);
        indices = [(SAMPLE.frames - 1) / 2, SAMPLE.frames - 1];
        strengths = [0.85, 0.85];
      }
      await api.post("/api/videos/generate", {
        model_key: model.key, input_mode: "layout", layout_video: layoutName, prompt, width, height, frames: count, seed,
        blend_path: blendPath, auto_references: sample ? 0 : referenceCount, images: references,
        keyframe_frames: indices, keyframe_strengths: strengths, adapter_strength: adapterStrength, video_strength: videoStrength,
      });
    });
  }

  const badFrames = !sample && !referenceCount && extras.some((e, i) => e.frame < 1 || e.frame >= count || (i > 0 && e.frame <= (extras[i - 1]?.frame ?? 0)));
  return <section className="grid gap-4 rounded-xl border border-line bg-surface p-4" aria-label={t("Layout to Render")}>
    <h2 className="flex items-center gap-2 font-semibold"><Clapperboard size={18} />{t("Layout to Render")}</h2>
    <div className="flex flex-wrap gap-2">
      {sampleAvailable && <Button variant={sample ? "primary" : undefined} disabled={locked || !!uploading} onClick={selectSample}>{t("FPV skyscraper flight")}</Button>}
      <input ref={layoutInput} className="hidden" type="file" accept="video/mp4,video/quicktime,video/webm" aria-label={t("Choose the layout video")} onChange={e => { const f = e.target.files?.[0]; if (f) void chooseLayout(f); }} />
      <Button loading={uploading === "layout"} disabled={!engineReady || locked} onClick={() => layoutInput.current?.click()}>{layout ? t("Replace the layout video") : t("Choose the layout video")}</Button>
    </div>

    {sample && <div className="overflow-hidden rounded-lg border border-line bg-bg">
      <video src={SAMPLE.path + "preview.mp4"} poster={SAMPLE.path + SAMPLE.anchors[0]} className="aspect-video w-full" muted loop playsInline controls preload="metadata" aria-label={t("FPV skyscraper flight")} />
      <div className="flex flex-wrap items-center justify-between gap-2 p-3 text-xs">
        <span className="text-ink-2">{t("9 s · 24 FPS · 3 matched reference frames")}</span>
        <a className="font-medium text-accent hover:underline" href={SAMPLE.path + "FPV_Grattacieli.blend"} download>{t("Download Blender project")}</a>
      </div>
    </div>}


    <div className="grid gap-2 text-sm">
      {layout && <>
        {layoutPreview && <video src={layoutPreview} className="w-full rounded-md border border-line" muted loop controls aria-label={t("Layout video preview")} />}
        <p className="text-xs text-ink-2">{layout.width} × {layout.height} · {layout.fps != null ? `${Number(layout.fps.toFixed(3))} FPS` : t("Unknown frame rate")} · {layout.frames} {t("frames")}</p>
        {!layout.fps_ok && <p role="alert" className="text-sm text-bad">{t("Render the layout at 24 FPS: the model follows the layout's own timing.")}</p>}
        {layoutTrimNote(layout) && <p className="text-xs text-warn">{layoutTrimNote(layout)}</p>}
        {sizes.length === 0 && <p role="alert" className="text-sm text-bad">{t("No size divisible by 64 keeps this layout's shape. Render the layout at 1920 × 1088 or 1024 × 576.")}</p>}
      </>}
    </div>

    {blendPath && <p className="break-all text-xs text-ink-2">{blendPath}</p>}
    {!sample && <label className="grid gap-1 text-sm">{t("Describe the finished first frame")}<textarea className={inputStyle} rows={3} value={prompt} disabled={locked} onChange={e => setPrompt(e.target.value)} /></label>}
    {count > 0 && width > 0 && <p className="text-xs text-ink-2">{width} × {height} · {(count / 24).toFixed(1)} s · 24 FPS</p>}
    <Button variant="primary" icon={<Play size={14} />} disabled={!ready || badFrames || locked || !!uploading} onClick={() => void generate()}>{t("Render the layout")}</Button>
    {(job || last) && <VideoJobProgress job={(job || last)!} />}
    {job && <Button onClick={() => void onAction(() => api.post(`/api/videos/jobs/${job.id}/cancel`))}>{t("Cancel")}</Button>}
    {!job && last?.status === "failed" && <p role="alert" className="text-sm text-bad">{last.error}</p>}

    <details className="rounded-md border border-line bg-bg p-3 text-sm">
      <summary className="cursor-pointer font-medium">{t("Advanced settings")}</summary>
      <div className="mt-3 grid gap-3">
        {inTauri && <Button className="justify-start" disabled={locked || !!uploading} onClick={() => void onAction(chooseBlend)}>{t("Choose a Blender project")}</Button>}
        {sample && <label className="grid gap-1">{t("Describe the finished first frame")}<textarea className={inputStyle} rows={3} value={prompt} disabled={locked} onChange={e => setPrompt(e.target.value)} /></label>}
        {!sample && <>    <label className="grid gap-1 text-sm">{t("Photorealistic references")}
      <select className={inputStyle} value={referenceCount} disabled={locked || !!uploading} onChange={e => setReferenceCount(Number(e.target.value))}>
        <option value={0} disabled={!!blendPath}>{t("Upload references manually")}</option>
        <option value={1}>{t("Automatic: first frame")}</option>
        <option value={2}>{t("Automatic: first and last frames")}</option>
        <option value={3}>{t("Automatic: first, middle and last frames")}</option>
      </select>
    </label>
    {!!referenceCount && <p className="text-xs text-ink-2">{t("Qwen-Image 2.1 edits frames from the layout using the description below. Will It Run feeds them to LTX automatically.")}</p>}

    {!referenceCount && <><div className="grid gap-2 text-sm">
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
    </div></>}

</>}
    {toolWords && <p className="text-xs text-warn">{t("Leave out words like clay, Blender or viewport: they describe the tool, not the shot.")}</p>}

    {sizes.length > 0 && <div className="grid grid-cols-2 gap-3">
      <label className="grid gap-1 text-sm">{t("Generation resolution")}<select className={inputStyle} value={`${width}x${height}`} disabled={locked} onChange={e => setSize(e.target.value)}>{sizes.map(([w, h]) => <option key={`${w}x${h}`} value={`${w}x${h}`}>{w} × {h}</option>)}</select></label>
      <label className="grid gap-1 text-sm">{t("Frames")}<select className={inputStyle} value={count} disabled={locked || sample} onChange={e => setFrames(Number(e.target.value))}>{frameOptions.map(n => <option key={n} value={n}>{n} · {((n - 1) / 24).toFixed(2)} s</option>)}</select></label>
    </div>}
    <p className="text-xs text-ink-2">{t("Stage 1 at half size (8 steps), x2 latent upscaler, stage 2 at full size (3 steps); CFG 1, euler ancestral. The layout guides both stages. Output: silent MP4 at 24 FPS.")}</p>
    <div className="grid grid-cols-3 gap-3">
      <label className="grid gap-1 text-sm">{t("Seed")}<input className={inputStyle} type="number" min={0} max={2147483647} value={seed} disabled={locked} onChange={e => setSeed(Number(e.target.value))} /></label>
      <label className="grid gap-1 text-sm">{t("Adapter strength")}<input className={inputStyle} type="number" min={0} max={2} step={0.05} value={adapterStrength} disabled={locked} onChange={e => setAdapterStrength(Number(e.target.value))} /></label>
      <label className="grid gap-1 text-sm">{t("Layout strength")}<input className={inputStyle} type="number" min={0} max={1} step={0.05} value={videoStrength} disabled={locked} onChange={e => setVideoStrength(Number(e.target.value))} /></label>
    </div>
    <p className="text-xs text-ink-3">{t("Memory: the engine offloads weights it cannot keep on the GPU by itself and decodes in tiles. Longer clips and bigger sizes need more memory; if the engine runs out, try fewer frames or 1024 × 576.")}</p>
    <details className="rounded-md border border-line bg-bg p-3 text-sm">
      <summary className="cursor-pointer font-medium">{t("Blender prompt for your LLM")}</summary>
      <div className="mt-3 grid gap-2">
        <label className="grid gap-1">{t("Shot brief")}
          <textarea className={inputStyle} rows={2} value={brief} onChange={e => { setBrief(e.target.value); setCopyResult(undefined); }} />
        </label>
        <label className="grid gap-1">{t("Prompt ready to copy")}
          <textarea className={inputStyle} rows={7} readOnly value={blenderPrompt} />
        </label>
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" icon={<Copy size={16} />} onClick={() => void copyText(blenderPrompt).then(setCopyResult)}>{t("Copy Blender prompt")}</Button>
          {copyResult !== undefined && <span role="status">{copyResult ? t("Prompt copied.") : t("The clipboard refused it. Select the text and copy it by hand.")}</span>}
        </div>
      </div>
    </details>
      </div>
    </details>
  </section>;
}
