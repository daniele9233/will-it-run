import { Badge, Note } from "../../components/ui";
import {
  AREA_LABEL,
  type Area,
  type BenchReport,
  areaTasks,
  formatDuration,
  label,
  modelColor,
  percent,
  radarPoint,
} from "../../lib/benchmark";
import { t } from "../../lib/i18n";

interface RadarSeries {
  key: string;
  label: string;
  color: string;
  values: Record<string, number | null>;
}

function Radar({ axes, series }: { axes: string[]; series: RadarSeries[] }) {
  const size = 320;
  const cx = size / 2;
  const cy = size / 2;
  const radius = size / 2 - 70;
  const count = axes.length;
  const ring = (level: number) =>
    axes
      .map((_, index) => radarPoint(index, count, level, cx, cy, radius))
      .map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`)
      .join(" ");
  return (
    <svg viewBox={`0 0 ${size} ${size}`} className="h-auto w-full max-w-[380px] overflow-visible" role="img" aria-label={t("Radar of the areas: {names}", { names: series.map((item) => item.label).join(", ") })}>
      {[25, 50, 75, 100].map((level) => (
        <polygon key={level} points={ring(level)} fill="none" stroke="var(--line)" strokeWidth={1} />
      ))}
      {axes.map((axis, index) => {
        const [x, y] = radarPoint(index, count, 100, cx, cy, radius);
        const [lx, ly] = radarPoint(index, count, 100, cx, cy, radius + 16);
        const anchor = Math.abs(lx - cx) < 10 ? "middle" : lx > cx ? "start" : "end";
        return (
          <g key={axis}>
            <line x1={cx} y1={cy} x2={x} y2={y} stroke="var(--line)" />
            <text x={lx} y={ly + 4} textAnchor={anchor} fontSize={11} fill="var(--ink-2)">
              {label(AREA_LABEL, axis)}
            </text>
          </g>
        );
      })}
      {series.map((item) => {
        const points = axes.map((axis, index) => radarPoint(index, count, item.values[axis] ?? 0, cx, cy, radius));
        const missing = axes.some((axis) => item.values[axis] === null || item.values[axis] === undefined);
        return (
          <g key={item.key}>
            <polygon
              points={points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ")}
              fill={item.color}
              fillOpacity={0.12}
              stroke={item.color}
              strokeWidth={2}
              strokeLinejoin="round"
              strokeDasharray={missing ? "5 4" : undefined}
            />
            {points.map(([x, y], index) => (
              <circle key={axes[index]} cx={x} cy={y} r={3} fill={item.color} stroke="var(--surface)" strokeWidth={1.5}>
                <title>{`${item.label} · ${label(AREA_LABEL, axes[index] ?? "")}: ${item.values[axes[index] ?? ""] === null || item.values[axes[index] ?? ""] === undefined ? t("no score") : `${Math.round(item.values[axes[index] ?? ""] ?? 0)}%`}`}</title>
              </circle>
            ))}
          </g>
        );
      })}
    </svg>
  );
}

export function Ranking({ report }: { report: BenchReport }) {
  const axes: Area[] = report.axes;
  const series: RadarSeries[] = report.models.map((model, index) => ({
    key: model.key,
    label: model.label,
    color: modelColor(index),
    values: Object.fromEntries(
      axes.map((axis) => [
        axis,
        model.summary.areas[axis] === null || model.summary.areas[axis] === undefined ? null : (model.summary.areas[axis] as number) * 100,
      ]),
    ),
  }));
  const failed = report.models.filter((model) => model.status === "failed" && model.error);
  const tasksByArea = areaTasks(report.tasks);
  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <div className="grid max-w-[1200px] gap-7 px-7 py-6">
        {failed.length > 0 && (
          <Note tone="warn">
            {failed.map((model) => `${model.label}: ${model.error ?? t("it could not run")}`).join(" · ")}
          </Note>
        )}
        <div className="grid gap-6 lg:grid-cols-[380px_1fr]">
          <section>
            <h2 className="mb-2 text-sm font-semibold">{t("Areas")}</h2>
            <Radar axes={axes} series={series} />
            <p className="mt-2 text-2xs text-ink-3">{t("An area without a score (nothing ran or every test was skipped) is drawn at the centre with a dashed line; it is not a real zero.")}</p>
            <div className="mt-3 grid gap-1">
              {series.map((item) => (
                <div key={item.key} className="flex items-center gap-2 text-xs text-ink-2">
                  <span className="inline-block h-2 w-2 rounded-full" style={{ background: item.color }} aria-hidden />
                  {item.label}
                </div>
              ))}
            </div>
          </section>
          <section className="min-w-0">
            <h2 className="mb-2 text-sm font-semibold">{t("Ranking")}</h2>
            <div className="overflow-x-auto rounded-lg border border-line bg-surface">
              <table className="w-full min-w-[900px] text-sm">
                <thead>
                  <tr className="border-b border-line text-left text-2xs text-ink-3">
                    <th className="py-2.5 pr-4 pl-3 font-medium">#</th>
                    <th className="py-2.5 pr-4 font-medium">{t("Model")}</th>
                    <th className="py-2.5 pr-4 font-medium">{t("Overall")}</th>
                    <th className="py-2.5 pr-4 font-medium">{t("Automatic")}</th>
                    <th className="py-2.5 pr-4 font-medium">{t("Your vote")}</th>
                    {axes.map((axis) => (
                      <th key={axis} className="py-2.5 pr-4 font-medium">
                        {label(AREA_LABEL, axis)}
                      </th>
                    ))}
                    <th className="py-2.5 pr-4 font-medium">{t("Tests")}</th>
                    <th className="py-2.5 pr-4 font-medium">{t("Time")}</th>
                    <th className="py-2.5 pr-4 font-medium">tok/s</th>
                  </tr>
                </thead>
                <tbody>
                  {report.ranking.map((row) => {
                    const index = report.models.findIndex((model) => model.key === row.model);
                    const color = modelColor(Math.max(index, 0));
                    return (
                      <tr key={row.model} className="border-b border-line last:border-0">
                        <td className="py-2.5 pr-4 pl-3 text-ink-2">{row.rank ?? "–"}</td>
                        <td className="max-w-[260px] py-2.5 pr-4">
                          <div className="flex items-center gap-2">
                            <span className="inline-block h-2 w-2 shrink-0 rounded-full" style={{ background: color }} aria-hidden />
                            <span className="truncate font-medium">{row.label}</span>
                            {row.status === "done" && <Badge tone="ok">{t("done")}</Badge>}
                          </div>
                        </td>
                        <td className="py-2.5 pr-4 tabular font-semibold">{percent(row.overall)}</td>
                        <td className="py-2.5 pr-4 tabular">{percent(row.automatic)}</td>
                        <td className="py-2.5 pr-4 tabular">{row.visual === null ? "—" : percent(row.visual)}</td>
                        {axes.map((axis) => (
                          <td key={axis} className="py-2.5 pr-4 tabular">
                            {percent(row.areas[axis])}
                          </td>
                        ))}
                        <td className="py-2.5 pr-4 tabular text-ink-2">
                          {row.results}/{report.tasks.length}
                        </td>
                        <td className="py-2.5 pr-4 tabular text-ink-2">{formatDuration(row.duration_s)}</td>
                        <td className="py-2.5 pr-4 tabular text-ink-2">{row.tps === null ? "—" : row.tps.toFixed(1)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="mt-3 grid gap-1.5 text-xs text-ink-3">
              <p>
                {t("The overall score is the mean of the area scores; a test counts only in its area. Your stars are half of a result's score; a test skipped because the model or a tool cannot do it is left out, not counted as a failure.")}
              </p>
              <p>
                {t("{n} tasks", { n: report.tasks.length })} · {axes.map((axis) => `${label(AREA_LABEL, axis)} ${tasksByArea[axis]?.length ?? 0}`).join(" · ")}
              </p>
            </div>
          </section>
        </div>
        <div className="grid gap-3">
          {report.models.map((model, index) => (
            <div key={model.key} className="grid grid-cols-[220px_1fr] items-center gap-3">
              <span className="truncate text-xs text-ink-2">{model.label}</span>
              <div className="grid gap-1">
                {axes.map((axis) => (
                  <div key={axis} className="flex items-center gap-2 text-2xs text-ink-3">
                    <span className="w-24 shrink-0">{label(AREA_LABEL, axis)}</span>
                    <div className="relative h-[6px] flex-1 rounded-r-[4px] bg-raised">
                      <div
                        className="absolute inset-y-0 left-0 rounded-r-[4px]"
                        style={{ width: `${Math.max(0, Math.min(100, (model.summary.areas[axis] ?? 0) * 100))}%`, background: modelColor(index) }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
