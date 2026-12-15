import { describe, expect, it } from "vitest";

import { canResumeReport, fileUrl, formatDuration, percent, radarPoint, resultScore } from "./benchmark";

describe("the Benchmark arithmetic", () => {
  it("counts the vote beside the automatic score", () => {
    expect(resultScore({ auto_score: 1, manual_vote: null })).toBe(1);
    expect(resultScore({ auto_score: null, manual_vote: 4 })).toBe(0.8);
    expect(resultScore({ auto_score: 0.5, manual_vote: 5 })).toBe(0.75);
    expect(resultScore({ auto_score: null, manual_vote: null })).toBeNull();
  });

  it("shows a score as a percentage or a dash", () => {
    expect(percent(0.75)).toBe("75%");
    expect(percent(0)).toBe("0%");
    expect(percent(null)).toBe("—");
  });

  it("builds a session file address with each segment escaped", () => {
    expect(fileUrl("bench_1", "models/a b/shot.png")).toBe("/api/benchmark/sessions/bench_1/files/models/a%20b/shot.png");
    expect(fileUrl("bench_1", "/leading/slash.png")).toBe("/api/benchmark/sessions/bench_1/files/leading/slash.png");
    expect(fileUrl("bench_1", "models\\win\\shot.png")).toBe("/api/benchmark/sessions/bench_1/files/models/win/shot.png");
  });

  it("puts the first spoke of the radar at the top and scales by the value", () => {
    expect(radarPoint(0, 4, 100, 100, 100, 80)).toEqual([100, 20]);
    const [x, y] = radarPoint(1, 4, 100, 100, 100, 80);
    expect(x).toBeCloseTo(180);
    expect(y).toBeCloseTo(100);
    expect(radarPoint(0, 4, 50, 100, 100, 80)).toEqual([100, 60]);
  });

  it("prints short and long durations", () => {
    expect(formatDuration(4.25)).toBe("4.3 s");
    expect(formatDuration(72)).toBe("1 m 12 s");
    expect(formatDuration(null)).toBe("—");
  });

  it("offers Resume for interrupted sessions and for finished ones with missing or broken tests", () => {
    const base = { done: 2, total: 2, status: "done" as const };
    const model = { status: "done" };
    const ok = { status: "passed" as const };
    expect(canResumeReport({ session: base, models: [model], results: { m: { t: ok } } })).toBe(false);
    expect(canResumeReport({ session: { ...base, status: "paused" }, models: [model], results: {} })).toBe(false);
    expect(canResumeReport({ session: { ...base, status: "paused", done: 0 }, models: [model], results: {} })).toBe(true);
    expect(canResumeReport({ session: { ...base, done: 1 }, models: [model], results: {} })).toBe(true);
    expect(canResumeReport({ session: { ...base, done: 1 }, models: [{ status: "failed" }], results: {} })).toBe(true);
    expect(canResumeReport({ session: base, models: [model], results: { m: { t: { status: "error" } } } })).toBe(true);
    expect(canResumeReport({ session: { ...base, status: "running", done: 0 }, models: [model], results: {} })).toBe(false);
  });
});
