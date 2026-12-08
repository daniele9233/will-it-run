import { describe, expect, it } from "vitest";
import { layoutFrameOptions, layoutSizes, layoutTrimNote, type LayoutInfo } from "./layout";

describe("layout sizes", () => {
  it("offers only sizes divisible by 64 that keep the layout's shape, the native size first", () => {
    const sizes = layoutSizes(1920, 1088);
    expect(sizes[0]).toEqual([1920, 1088]);
    expect(sizes).toContainEqual([1024, 576]);
    for (const [w, h] of sizes) {
      expect(w % 64).toBe(0);
      expect(h % 64).toBe(0);
      expect(Math.abs(w / h - 1920 / 1088) / (1920 / 1088)).toBeLessThanOrEqual(0.02);
    }
  });

  it("never offers a size that would stretch a square layout into 16:9", () => {
    expect(layoutSizes(1024, 1024).every(([w, h]) => w === h)).toBe(true);
  });
});

describe("layout frames", () => {
  it("stays on the 8k+1 grid and never asks for more frames than the layout has", () => {
    expect(layoutFrameOptions(504 - 7)).toEqual([33, 73, 97, 121, 161, 241, 497]);
    expect(layoutFrameOptions(65)).toEqual([33, 65]);
    expect(layoutFrameOptions(73)).toEqual([33, 73]);
  });

  it("says how many layout frames the recipe leaves out", () => {
    const layout: LayoutInfo = { name: "a.mp4", width: 1920, height: 1088, fps: 24, frames: 72, codec: "h264",
      usable_frames: 65, trimmed_frames: 7, fps_ok: true, size_ok: true };
    expect(layoutTrimNote(layout)).toContain("7");
    expect(layoutTrimNote({ ...layout, frames: 73, usable_frames: 73, trimmed_frames: 0 })).toBe("");
  });
});
