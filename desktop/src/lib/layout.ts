import { t } from "./i18n";

/** What the core measured in an uploaded layout video (POST /api/videos/layout). */
export interface LayoutInfo {
  name: string; width: number; height: number; fps: number | null; frames: number; codec: string | null;
  usable_frames: number; trimmed_frames: number; fps_ok: boolean; size_ok: boolean;
}

/** Sizes divisible by 64 that keep the layout's shape within 2 % (the core refuses more: it would stretch). */
export function layoutSizes(width: number, height: number): [number, number][] {
  const ratio = width / height;
  const found: [number, number][] = [];
  for (let w = 1920; w >= 512; w -= 64) {
    const h = Math.round(w / ratio / 64) * 64;
    if (h >= 256 && Math.abs(w / h - ratio) / ratio <= 0.02 && !found.some(([fw, fh]) => fw === w && fh === h)) found.push([w, h]);
  }
  // The native size first when it is valid, then the published 1920 x 1088 and the local 1024 x 576 test sizes.
  const preferred = [[width, height], [1920, 1088], [1024, 576]].map(([w, h]) => found.findIndex(([fw, fh]) => fw === w && fh === h)).filter(i => i >= 0);
  const head = [...new Set(preferred)].map(i => found[i]!);
  return [...head, ...found.filter(item => !head.includes(item))];
}

/** Frame counts on the 8k+1 grid up to the usable length: the recipe's test lengths first, then the longest. */
export function layoutFrameOptions(usable: number): number[] {
  const options = [33, 73, 97, 121, 161, 241].filter(n => n <= usable);
  if (usable >= 9 && !options.includes(usable)) options.push(usable);
  return options;
}

export function layoutTrimNote(layout: LayoutInfo): string {
  return layout.trimmed_frames > 0
    ? t("The model uses frames on an 8k+1 grid: the last {count} layout frames are left out ({usable} of {frames}).", { count: layout.trimmed_frames, usable: layout.usable_frames, frames: layout.frames })
    : "";
}
