// The models a picker offers: the ones installed in LM Studio, then the cloud ones that have
// a key (Settings > Cloud models). A cloud model is given the shape of an installed one, so
// every picker lists, names and assigns both alike.

import { useMemo } from "react";

import { api } from "./api";
import { tps } from "./format";
import { useLoad } from "./hooks";
import { t } from "./i18n";
import type { CloudModel, CloudProvider, CloudStatus, InstalledModel } from "./types";

export function isCloudKey(key: string): boolean {
  return key.startsWith("cloud:");
}

/** The verified roles of a model and its estimated local speed, as one line. */
export function modelProfileText(model: InstalledModel): string {
  const parts = (model.specialties ?? []).map((name) => t(name));
  const speed = model.estimated_tokens_per_second;
  if (speed !== null && speed !== undefined && Number.isFinite(speed)) {
    parts.push(t("{speed} estimated", { speed: `~${tps(speed)}` }));
  }
  return parts.join(" · ");
}

export const DEFAULT_CONTEXT = 131_072;
export const CONTEXT_WINDOWS = [4096, 8192, 16384, 32768, 65536, DEFAULT_CONTEXT, 262144, 524288, 1048576];

export function contextWindows(limit?: number | null, preferred = DEFAULT_CONTEXT): number[] {
  const initial = limit ? Math.min(preferred, limit) : preferred;
  return [...new Set([initial, ...(limit ? [limit] : []), ...CONTEXT_WINDOWS.filter((size) => !limit || size <= limit)])]
    .sort((a, b) => a - b);
}

export function cloudAsInstalled(model: CloudModel): InstalledModel {
  return {
    model_key: model.key, display_name: `${model.label} · ${model.provider_label ?? "cloud"}`, type: "llm", repo: null, filename: null, quant: null, size_bytes: null,
    params_string: null, vision: model.vision ?? false, tool_use: true, max_context_length: model.context, loaded_instances: [],
  } as InstalledModel;
}

/** What a provider still needs before its models can be picked, or null when they can. */
export function providerGap(provider: CloudProvider): "key" | "list" | null {
  if (!provider.configured) return "key";
  return provider.models.length === 0 ? "list" : null;
}

export function useModelChoices(installedPath = "/api/models/installed") {
  const installed = useLoad(() => api.get<{ models: InstalledModel[] }>(installedPath));
  const cloud = useLoad(() => api.get<CloudStatus>("/api/cloud"));
  const local = useMemo(() => (installed.data?.models ?? []).filter((m) => m.type === "llm"), [installed.data]);
  const remote = useMemo(() => (cloud.data?.models ?? []).map(cloudAsInstalled), [cloud.data]);
  const all = useMemo(() => [...local, ...remote], [local, remote]);
  return { installed, cloud, local, remote, all, providers: cloud.data?.providers ?? [] };
}
