import { useState } from "react";
import { I18N_COPY, type Locale } from "../../i18n";
import type { GrowthStageSpan } from "../plants/types";

export type NdviObservationPoint = {
  date: string;
  interval_end: string;
  ndvi_mean: number | null;
  ndvi_min: number | null;
  ndvi_max: number | null;
  ndvi_stdev: number | null;
  valid_pixels: number;
  no_data_pixels: number;
  valid_pixel_ratio: number;
  cloud_gap: boolean;
};

export type NdviApiResponse = {
  status: "ok" | "unavailable";
  area_ha: number;
  area_acres: number;
  from_date: string;
  to_date: string;
  seasons: number;
  total_observations: number;
  cloud_gap_count: number;
  observations: NdviObservationPoint[];
  provenance: {
    provider: string;
    dataset: string;
    resolution_m: number;
    cloud_mask: string;
    label: string;
    licence: string;
    url: string;
    cached: boolean;
    fetched_at: string;
  };
  reason?: string | null;
};

const STAGE_COLORS: Record<string, string> = {
  germination: "rgba(217, 192, 138, 0.35)",
  vegetative: "rgba(184, 240, 74, 0.28)",
  flowering: "rgba(255, 176, 0, 0.24)",
  fill: "rgba(11, 122, 67, 0.22)",
  maturity: "rgba(201, 119, 58, 0.28)",
};

export function splitIntoContiguousSegments(
  observations: NdviObservationPoint[],
): NdviObservationPoint[][] {
  const segments: NdviObservationPoint[][] = [];
  let current: NdviObservationPoint[] = [];
  for (const obs of observations) {
    if (obs.cloud_gap || obs.ndvi_mean === null || !Number.isFinite(obs.ndvi_mean)) {
      if (current.length > 0) {
        segments.push(current);
        current = [];
      }
      continue;
    }
    current.push(obs);
  }
  if (current.length > 0) segments.push(current);
  return segments;
}

export function NdviTimelineChart({
  locale,
  data,
  stages = [],
  sowingDate,
}: {
  locale: Locale;
  data: NdviApiResponse;
  stages?: GrowthStageSpan[];
  sowingDate?: string | null;
}) {
  const t = I18N_COPY[locale].ux.satelliteNdvi;
  const [showTable, setShowTable] = useState(false);

  const width = 340;
  const height = 190;
  const padL = 34;
  const padR = 12;
  const padT = 18;
  const padB = 34;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const obs = data.observations;
  const xFor = (idx: number) =>
    obs.length <= 1 ? padL + plotW / 2 : padL + (idx / (obs.length - 1)) * plotW;
  const yFor = (val: number) => {
    const clamped = Math.max(-0.2, Math.min(1.0, val));
    return padT + plotH - ((clamped + 0.2) / 1.2) * plotH;
  };

  const dateToX = (iso: string): number | null => {
    if (obs.length === 0) return null;
    const target = Date.parse(iso);
    const start = Date.parse(obs[0].date);
    const end = Date.parse(obs[obs.length - 1].date);
    if (!Number.isFinite(target) || !Number.isFinite(start) || !Number.isFinite(end) || end <= start) {
      return null;
    }
    return padL + Math.max(0, Math.min(1, (target - start) / (end - start))) * plotW;
  };

  const idxMap = new Map<string, number>();
  obs.forEach((item, idx) => idxMap.set(item.date, idx));
  const segments = splitIntoContiguousSegments(obs);

  return (
    <div className="ndvi-chart-card" data-testid="ndvi-timeline-chart">
      <div className="ndvi-chart-head">
        <strong>{t.chartTitle}</strong>
        <span className="ndvi-honesty-badge">{t.satelliteLabel}</span>
      </div>
      <p className="ndvi-meta-line">
        {t.observationsSummary
          .replace("{total}", String(data.total_observations))
          .replace("{gaps}", String(data.cloud_gap_count))
          .replace("{area}", String(data.area_acres))}
      </p>

      <svg
        aria-label={`${t.chartTitle}. ${t.satelliteLabel}`}
        className="ndvi-svg"
        role="img"
        viewBox={`0 0 ${width} ${height}`}
      >
        {/* Optional crop stage timeline overlay when sowingDate is provided */}
        {sowingDate &&
          stages.map((st) => {
            const sMs = Date.parse(sowingDate) + st.start_day * 86_400_000;
            const eMs = Date.parse(sowingDate) + st.end_day * 86_400_000;
            if (!Number.isFinite(sMs) || !Number.isFinite(eMs)) return null;
            const x1 = dateToX(new Date(sMs).toISOString().slice(0, 10));
            const x2 = dateToX(new Date(eMs).toISOString().slice(0, 10));
            if (x1 === null || x2 === null || x2 <= x1) return null;
            return (
              <rect
                data-stage={st.id}
                fill={STAGE_COLORS[st.id] ?? "rgba(184,240,74,0.2)"}
                height={plotH}
                key={st.id}
                width={x2 - x1}
                x={x1}
                y={padT}
              />
            );
          })}

        {/* Y axis gridlines */}
        {[0, 0.2, 0.4, 0.6, 0.8].map((tick) => {
          const y = yFor(tick);
          return (
            <g key={tick}>
              <line stroke="rgba(27,18,48,0.14)" strokeDasharray="3 3" x1={padL} x2={width - padR} y1={y} y2={y} />
              <text fill="#554b63" fontSize="9" textAnchor="end" x={padL - 4} y={y + 3}>
                {tick.toFixed(1)}
              </text>
            </g>
          );
        })}

        {/* Cloud gap vertical shaded markers (never bridged!) */}
        {obs.map((item, idx) => {
          if (!item.cloud_gap) return null;
          const x = xFor(idx);
          return (
            <rect
              data-cloud-gap={item.date}
              fill="rgba(116,107,130,0.18)"
              height={plotH}
              key={`gap-${item.date}`}
              width={Math.max(4, plotW / Math.max(12, obs.length))}
              x={x - 2}
              y={padT}
            />
          );
        })}

        {/* Disconnected polyline segments across cloud gaps */}
        {segments.map((seg, sIdx) => {
          if (seg.length === 1) {
            const p = seg[0];
            const idx = idxMap.get(p.date) ?? 0;
            return (
              <circle
                cx={xFor(idx)}
                cy={yFor(p.ndvi_mean ?? 0)}
                fill="#0b7a43"
                key={`dot-${sIdx}`}
                r={3.5}
                stroke="#1b1230"
                strokeWidth={1.2}
              />
            );
          }
          const d = seg
            .map((p, i) => {
              const idx = idxMap.get(p.date) ?? 0;
              return `${i === 0 ? "M" : "L"}${xFor(idx).toFixed(1)},${yFor(p.ndvi_mean ?? 0).toFixed(1)}`;
            })
            .join(" ");
          return (
            <path
              d={d}
              data-segment-index={sIdx}
              fill="none"
              key={`seg-${sIdx}`}
              stroke="#0b7a43"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2.5}
            />
          );
        })}

        {/* Clear points */}
        {obs.map((item, idx) => {
          if (item.cloud_gap || item.ndvi_mean === null) return null;
          return (
            <circle
              cx={xFor(idx)}
              cy={yFor(item.ndvi_mean)}
              fill="#b8f04a"
              key={`pt-${item.date}`}
              r={2.8}
              stroke="#1b1230"
              strokeWidth={1}
            />
          );
        })}

        {/* X axis labels (start, mid, end) */}
        {obs.length > 0 && (
          <>
            <text fill="#554b63" fontSize="9" textAnchor="start" x={padL} y={height - 10}>
              {obs[0].date}
            </text>
            <text fill="#554b63" fontSize="9" textAnchor="end" x={width - padR} y={height - 10}>
              {obs[obs.length - 1].date}
            </text>
          </>
        )}
      </svg>

      <div className="ndvi-legend">
        <span>
          <i className="ndvi-swatch ndvi-swatch-line" /> NDVI (0–1)
        </span>
        <span>
          <i className="ndvi-swatch ndvi-swatch-gap" /> {t.cloudGapLabel}
        </span>
      </div>

      <button
        className="ndvi-table-toggle"
        onClick={() => setShowTable((prev) => !prev)}
        type="button"
      >
        {showTable ? t.hideTable : t.showTable}
      </button>

      {showTable && (
        <div className="ndvi-table-wrap">
          <table className="ndvi-table">
            <thead>
              <tr>
                <th>{t.colDate}</th>
                <th>NDVI</th>
                <th>{t.colStatus}</th>
              </tr>
            </thead>
            <tbody>
              {obs.map((row) => (
                <tr key={row.date}>
                  <td>{row.date}</td>
                  <td>{row.cloud_gap || row.ndvi_mean === null ? "—" : row.ndvi_mean.toFixed(2)}</td>
                  <td>{row.cloud_gap ? t.cloudGapLabel : `${Math.round(row.valid_pixel_ratio * 100)}%`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <small className="provenance-meta">
        {data.provenance.provider} · {data.provenance.dataset} · {data.provenance.licence}
        {data.provenance.cached ? " · cached" : ""}
      </small>
    </div>
  );
}
