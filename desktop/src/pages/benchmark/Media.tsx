import { useEffect, useState } from "react";

import { mediaBlob } from "../../lib/api";
import { fileUrl } from "../../lib/benchmark";
import { t } from "../../lib/i18n";

/** Fetch a session file with the bearer token and keep a blob URL while the component is on screen. */
export function useBlob(path: string | null): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!path) {
      setUrl(null);
      return;
    }
    let cancelled = false;
    let made: string | null = null;
    setUrl(null);
    void mediaBlob(path)
      .then((blob) => {
        if (cancelled) return;
        made = URL.createObjectURL(blob);
        setUrl(made);
      })
      .catch(() => {
        if (!cancelled) setUrl(null);
      });
    return () => {
      cancelled = true;
      if (made) URL.revokeObjectURL(made);
    };
  }, [path]);
  return url;
}

export function BenchImage({
  sessionId,
  path,
  alt,
  className,
  onClick,
}: {
  sessionId: string;
  path: string | null | undefined;
  alt: string;
  className?: string;
  onClick?: () => void;
}) {
  const url = useBlob(path ? fileUrl(sessionId, path) : null);
  if (!path) return null;
  if (!url) {
    return (
      <div className={`grid min-h-24 place-content-center rounded-md border border-line bg-bg text-xs text-ink-3 ${className ?? ""}`}>
        {t("Loading image…")}
      </div>
    );
  }
  const image = <img src={url} alt={alt} className={className ?? "h-auto w-full rounded-md border border-line bg-bg"} loading="lazy" />;
  if (!onClick) return image;
  return (
    <button type="button" onClick={onClick} className="block w-full cursor-zoom-in text-left" title={t("Enlarge")}>
      {image}
    </button>
  );
}

export async function downloadSessionFile(sessionId: string, path: string, filename: string): Promise<void> {
  const blob = await mediaBlob(fileUrl(sessionId, path));
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Lightbox({ sessionId, path, alt, onClose }: { sessionId: string; path: string | null; alt: string; onClose: () => void }) {
  const url = useBlob(path ? fileUrl(sessionId, path) : null);
  if (!path) return null;
  return (
    <div className="fixed inset-0 z-[60] grid place-items-center bg-black/75 p-8" onMouseDown={onClose} role="dialog" aria-modal="true" aria-label={alt}>
      {url ? (
        <img src={url} alt={alt} className="max-h-full max-w-full rounded-md bg-panel object-contain" onMouseDown={(event) => event.stopPropagation()} />
      ) : (
        <div className="rounded-md bg-panel px-4 py-2 text-sm text-ink-2" onMouseDown={(event) => event.stopPropagation()}>
          {t("Loading image…")}
        </div>
      )}
      <button type="button" onClick={onClose} className="absolute top-4 right-5 rounded-md bg-panel px-3 py-1.5 text-sm text-ink" aria-label={t("Close")}>
        {t("Close")}
      </button>
    </div>
  );
}
