/** Convert local attachments into the existing chat vision input. */

export const MEDIA_ACCEPT = "image/png,image/jpeg,image/webp,.mp4,.webm,.mov,.m4v";
const MAX_IMAGE_BYTES = 5 * 1024 * 1024;
const VIDEO = /\.(mp4|webm|mov|m4v)$/i;

export function attachmentKind(file: File): "image" | "video" | null {
  if (VIDEO.test(file.name)) return "video";
  if (/^image\/(png|jpeg|webp)$/.test(file.type) || /\.(png|jpe?g|webp)$/i.test(file.name)) return "image";
  return null;
}

export function validAttachment(file: File): boolean {
  const kind = attachmentKind(file);
  return file.size > 0 && (kind === "video" || (kind === "image" && file.size <= MAX_IMAGE_BYTES));
}

function dataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

function eventOnce(video: HTMLVideoElement, name: "loadeddata" | "seeked", start: () => void): Promise<void> {
  return new Promise((resolve, reject) => {
    const finish = (error?: Error) => {
      window.clearTimeout(timer);
      video.removeEventListener(name, loaded);
      video.removeEventListener("error", failed);
      if (error) reject(error);
      else resolve();
    };
    const loaded = () => finish();
    const failed = () => finish(new Error("Video decoding failed"));
    const timer = window.setTimeout(failed, 15_000);
    video.addEventListener(name, loaded, { once: true });
    video.addEventListener("error", failed, { once: true });
    try { start(); } catch { failed(); }
  });
}

async function videoFrames(file: File): Promise<string> {
  const source = URL.createObjectURL(file);
  const video = document.createElement("video");
  video.muted = true;
  video.preload = "auto";
  try {
    await eventOnce(video, "loadeddata", () => { video.src = source; });
    if (!Number.isFinite(video.duration) || video.duration <= 0 || !video.videoWidth || !video.videoHeight) {
      throw new Error("No video frames");
    }
    const canvas = document.createElement("canvas");
    const scale = Math.min(1, 352 / video.videoWidth, 300 / video.videoHeight);
    const w = Math.max(1, Math.round(video.videoWidth * scale));
    const h = Math.max(1, Math.round(video.videoHeight * scale));
    const columns = video.videoWidth >= video.videoHeight ? 2 : 3;
    const cell = h + 22;
    canvas.width = columns * w;
    canvas.height = (6 / columns) * cell;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Canvas unavailable");
    ctx.fillStyle = "#141414";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.font = "14px sans-serif";
    for (const [i, fraction] of [0, 0.2, 0.4, 0.6, 0.8, 0.98].entries()) {
      const time = video.duration * fraction;
      if (Math.abs(video.currentTime - time) > 0.001) {
        await eventOnce(video, "seeked", () => { video.currentTime = time; });
      }
      const x = (i % columns) * w;
      const y = Math.floor(i / columns) * cell;
      ctx.drawImage(video, x, y, w, h);
      ctx.fillStyle = "#ffffff";
      ctx.fillText(`${time.toFixed(2)} s`, x + 5, y + h + 16, Math.max(1, w - 8));
    }
    return canvas.toDataURL("image/jpeg", 0.86);
  } finally {
    video.removeAttribute("src");
    video.load();
    URL.revokeObjectURL(source);
  }
}

export async function encodeAttachment(file: File): Promise<string> {
  if (attachmentKind(file) === "video") return videoFrames(file);
  const image = await dataUrl(file);
  if (/^data:image\/(png|jpeg);base64,/.test(image)) return image;
  const bitmap = await createImageBitmap(file);
  try {
    const canvas = document.createElement("canvas");
    const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Canvas unavailable");
    ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL("image/jpeg", 0.9);
  } finally {
    bitmap.close();
  }
}
