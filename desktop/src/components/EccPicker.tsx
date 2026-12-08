import { Search, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { api } from "../lib/api";
import { errorMessage, useLoad } from "../lib/hooks";
import { t } from "../lib/i18n";
import { Button, IconButton, Note, Select, SkeletonRows, TextInput, cx } from "./ui";

interface Guide {
  id: string;
  name: string;
  kind: "skill" | "agent" | "command";
  category: string;
  description: string;
  available: boolean;
  installed: boolean;
}

interface Catalog {
  items: Guide[];
  profiles: Record<string, string[]>;
}

const PROFILE_LABELS: Record<string, string> = {
  core: t("Core"), developer: t("Developer"), security: t("Security"), research: t("Research"),
  "ai-engineering": t("AI Engineering"), full: t("Full"),
};
const KINDS = { skill: t("Skill"), agent: t("Agent"), command: t("Command") };
const CATEGORY_LABELS: Record<string, string> = {
  core: t("Core"), workflow: t("Workflow"), "ai-agent": t("AI and agents"), security: t("Security"),
  research: t("Research"), frontend: t("Frontend"), backend: t("Backend"), python: "Python", go: "Go",
  jvm: "JVM", swift: "Swift", cpp: "C++", perl: "Perl", industry: t("Industry"), content: t("Content"),
  specialized: t("Specialized"),
};

export function EccPicker({ ids, onClose, onUse }: { ids: string[]; onClose: () => void; onUse: (ids: string[]) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const catalog = useLoad(() => api.get<Catalog>("/api/ecc/catalog"));
  const [picked, setPicked] = useState(() => new Set(ids));
  const [text, setText] = useState("");
  const [category, setCategory] = useState("");
  const [kind, setKind] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  const items = catalog.data?.items;
  const categories = [...new Set(items?.map((guide) => guide.category))];
  const search = text.trim().toLowerCase();
  const visible = items?.filter((guide) =>
    (!category || guide.category === category) && (!kind || guide.kind === kind)
    && (!search || `${guide.id} ${guide.name} ${guide.description}`.toLowerCase().includes(search)),
  ) ?? [];
  const selected = (items ?? []).filter((guide) => picked.has(guide.id) && guide.available);
  const apply = async () => {
    setBusy(true);
    setError(null);
    try {
      if (selected.some((guide) => !guide.installed)) {
        await api.post("/api/ecc/install", { ids: selected.map((guide) => guide.id) });
      }
      onUse(selected.map((guide) => guide.id));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  };
  return (
    <dialog
      ref={dialog} aria-labelledby="ecc-picker-title"
      className="fixed inset-0 m-auto max-h-[86vh] w-[min(900px,92vw)] overflow-hidden rounded-xl border border-line-strong bg-panel text-ink shadow-2xl backdrop:bg-black/65"
      onCancel={(event) => { event.preventDefault(); if (!busy) onClose(); }}
    >
      <div className="grid max-h-[86vh] grid-rows-[auto_auto_minmax(0,1fr)_auto]">
        <header className="flex items-center justify-between border-b border-line px-5 py-3">
          <h2 id="ecc-picker-title" className="font-semibold">{t("ECC skills, agents and commands")}</h2>
          <IconButton label={t("Close")} disabled={busy} onClick={onClose}><X size={15} aria-hidden /></IconButton>
        </header>
        <div className="grid gap-3 border-b border-line px-5 py-3">
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(catalog.data?.profiles ?? {}).map(([profile, profileIds]) => (
              <Button key={profile} size="sm" disabled={busy} onClick={() => setPicked(new Set(profileIds))}>
                {PROFILE_LABELS[profile] ?? profile}
              </Button>
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            <label className="relative min-w-[220px] flex-1">
              <Search size={14} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-ink-3" aria-hidden />
              <TextInput className="w-full pl-9" value={text} onChange={(event) => setText(event.target.value)} placeholder={t("Search ECC guides")} aria-label={t("Search ECC guides")} />
            </label>
            <Select value={category} aria-label={t("Category")} onChange={(event) => setCategory(event.target.value)}>
              <option value="">{t("All categories")}</option>
              {categories.map((value) => <option key={value} value={value}>{CATEGORY_LABELS[value] ?? value}</option>)}
            </Select>
            <Select value={kind} aria-label={t("Type")} onChange={(event) => setKind(event.target.value)}>
              <option value="">{t("All types")}</option>
              {Object.entries(KINDS).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
            </Select>
          </div>
        </div>
        <div className="min-h-[180px] overflow-y-auto px-5 py-3">
          {catalog.error && <Note tone="bad">{catalog.error}</Note>}
          {catalog.loading && <SkeletonRows rows={4} height={48} />}
          {items && visible.length === 0 && <p className="py-3 text-sm text-ink-3">{t("No matching guides.")}</p>}
          <ul className="grid gap-2 sm:grid-cols-2">
            {visible.map((guide) => (
              <li key={guide.id}>
                <label className={cx("flex h-full cursor-pointer items-start gap-2.5 rounded-lg border p-3",
                  picked.has(guide.id) && guide.available ? "border-accent bg-raised" : "border-line bg-surface",
                  !guide.available && "cursor-default opacity-60")}>
                  <input type="checkbox" className="mt-1 accent-accent" disabled={busy || !guide.available}
                    checked={guide.available && picked.has(guide.id)} onChange={(event) => {
                      const enabled = event.target.checked;
                      setPicked((current) => {
                        const next = new Set(current);
                        if (enabled) next.add(guide.id);
                        else next.delete(guide.id);
                        return next;
                      });
                    }} />
                  <span className="grid gap-1 text-[13px]">
                    <span className="flex flex-wrap items-baseline gap-x-2">
                      <strong>{guide.name}</strong><span className="text-xs text-ink-3">{KINDS[guide.kind]}</span>
                      {guide.installed && <span className="text-xs text-ok">{t("Installed")}</span>}
                      {!guide.available && <span className="text-xs text-ink-3">{t("Unavailable upstream")}</span>}
                    </span>
                    <span className="line-clamp-2 text-xs leading-relaxed text-ink-2" title={guide.description}>{guide.description}</span>
                  </span>
                </label>
              </li>
            ))}
          </ul>
        </div>
        <footer className="grid gap-2 border-t border-line px-5 py-3">
          {error && <Note tone="bad">{error}</Note>}
          <div className="flex items-center gap-2">
            <span className="mr-auto text-sm text-ink-2">{t("{n} selected", { n: selected.length })}</span>
            <Button size="sm" variant="ghost" disabled={busy || picked.size === 0} onClick={() => setPicked(new Set())}>{t("Clear selection")}</Button>
            <Button size="sm" variant="primary" disabled={!items} loading={busy} onClick={() => void apply()}>
              {selected.some((guide) => !guide.installed) ? t("Install and use") : t("Use in chat")}
            </Button>
          </div>
        </footer>
      </div>
    </dialog>
  );
}
