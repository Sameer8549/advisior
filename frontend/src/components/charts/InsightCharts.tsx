import { useState, type ReactNode } from "react";
import { I18N_COPY, type Locale } from "../../i18n";
import type {
  DailyWeatherSummary,
  DrySpellsBlock,
  PriceInsightsBlock,
  RainHistoryBlock,
  YieldInsightsBlock,
} from "../../api/types";
import { ProvenanceChip } from "../ProvenanceChip";

function ChartCard({
  title,
  takeaway,
  tableRows,
  tableHeaders,
  provenanceSource,
  provenanceFetchedAt,
  provenanceCached = false,
  provenanceNote,
  provenanceUnavailable = false,
  locale,
  children,
}: {
  title: string;
  takeaway: string;
  tableHeaders: [string, string, string];
  tableRows: Array<{ col1: string; col2: string; col3: string }>;
  provenanceSource: string;
  provenanceFetchedAt?: string | null;
  provenanceCached?: boolean;
  provenanceNote?: string;
  provenanceUnavailable?: boolean;
  locale: Locale;
  children: ReactNode;
}) {
  const [tableOpen, setTableOpen] = useState(false);
  const tp = I18N_COPY[locale].ux.breakdown.past;

  return (
    <article className="insight-chart-card">
      <header className="insight-chart-head">
        <strong>{title}</strong>
        {tableRows.length > 0 && (
          <button
            aria-expanded={tableOpen}
            className="chart-table-btn"
            onClick={() => setTableOpen((v) => !v)}
            type="button"
          >
            {tableOpen ? tp.hideTable : tp.showTable}
          </button>
        )}
      </header>
      <p className="insight-chart-takeaway">{takeaway}</p>

      {children}

      {tableOpen && tableRows.length > 0 && (
        <div className="cross-table-scroll">
          <table className="cross-section-table">
            <thead>
              <tr>
                <th>{tableHeaders[0]}</th>
                <th>{tableHeaders[1]}</th>
                <th>{tableHeaders[2]}</th>
              </tr>
            </thead>
            <tbody>
              {tableRows.map((row, idx) => (
                <tr key={`${row.col1}-${idx}`}>
                  <td>{row.col1}</td>
                  <td>{row.col2}</td>
                  <td>{row.col3}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <ProvenanceChip
        cached={provenanceCached}
        compact
        fetchedAt={provenanceFetchedAt}
        locale={locale}
        note={provenanceNote}
        source={provenanceSource}
        unavailable={provenanceUnavailable}
      />
    </article>
  );
}

export function RainHistoryChart({
  block,
  fetchedAt,
  locale,
}: {
  block: RainHistoryBlock | null | undefined;
  fetchedAt?: string | null;
  locale: Locale;
}) {
  const t = I18N_COPY[locale];
  const tp = t.ux.breakdown.past;
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);
  const seasons = block?.seasons ?? [];

  if (!block || (block.status !== "ok" && block.status !== "partial") || seasons.length === 0) {
    return (
      <ChartCard
        locale={locale}
        provenanceFetchedAt={fetchedAt}
        provenanceSource="Open-Meteo 30-Year Rainfall Archive"
        provenanceUnavailable
        tableHeaders={[tp.yearCol, tp.valueCol, tp.statusCol]}
        tableRows={[]}
        takeaway={block?.detail || tp.noData}
        title={tp.rainTitle}
      >
        <p className="chart-empty-msg">{block?.detail || tp.noData}</p>
      </ChartCard>
    );
  }

  const recent = seasons.slice(-18);
  const activeIdx =
    selectedIdx !== null ? Math.min(selectedIdx, recent.length - 1) : recent.length - 1;
  const activePt = recent[activeIdx];
  const minNeed = block.crop_need_mm?.min_mm ?? 0;
  const maxNeed = block.crop_need_mm?.max_mm ?? 0;
  const maxVal = Math.max(maxNeed * 1.15, ...recent.map((s) => s.total_mm), 100);
  const chartW = 320;
  const chartH = 128;
  const padB = 22;
  const plotH = chartH - padB - 10;
  const barW = Math.max(8, Math.floor((chartW - 20) / recent.length) - 3);
  const gap = (chartW - 20) / recent.length;

  const yFor = (val: number) => 10 + plotH - (val / maxVal) * plotH;
  const bandTop = yFor(maxNeed);
  const bandBot = yFor(minNeed);

  const takeaway = tp.rainTakeaway
    .replace("{adequate}", String(block.adequacy?.adequate_seasons ?? 0))
    .replace("{total}", String(block.adequacy?.total_seasons ?? seasons.length))
    .replace("{mean}", String(Math.round(block.mean_mm ?? 0)));

  return (
    <ChartCard
      locale={locale}
      provenanceCached={Boolean(block.cached)}
      provenanceFetchedAt={fetchedAt}
      provenanceNote={block.crop_need_mm?.verification || undefined}
      provenanceSource="Open-Meteo 30-Year Rainfall Archive"
      tableHeaders={[tp.yearCol, `${tp.valueCol} (mm)`, tp.statusCol]}
      tableRows={recent.map((s) => ({
        col1: String(s.year),
        col2: `${Math.round(s.total_mm)} mm`,
        col3: s.adequacy,
      }))}
      takeaway={takeaway}
      title={tp.rainTitle}
    >
      <div className="chart-inspect-bar">
        <span>{tp.tapHint}</span>
        {activePt && (
          <strong>
            {activePt.year}: {Math.round(activePt.total_mm)} mm ({activePt.adequacy})
          </strong>
        )}
      </div>

      <svg
        aria-label={tp.rainTitle}
        className="insight-svg-chart"
        role="img"
        viewBox={`0 0 ${chartW} ${chartH}`}
      >
        <defs>
          <pattern
            height="6"
            id="pat-rain-short"
            patternTransform="rotate(45)"
            patternUnits="userSpaceOnUse"
            width="6"
          >
            <rect fill="#ffb000" height="6" width="6" />
            <line stroke="#1b1230" strokeWidth="2" x1="0" x2="0" y1="0" y2="6" />
          </pattern>
          <pattern height="6" id="pat-rain-excess" patternUnits="userSpaceOnUse" width="6">
            <rect fill="#19c7d9" height="6" width="6" />
            <circle cx="3" cy="3" fill="#1b1230" r="1.1" />
          </pattern>
        </defs>
        {maxNeed > 0 && (
          <rect
            fill="#b8f04a"
            height={Math.max(4, bandBot - bandTop)}
            opacity="0.24"
            width={chartW - 12}
            x="6"
            y={bandTop}
          />
        )}
        {recent.map((pt, idx) => {
          const h = Math.max(4, (pt.total_mm / maxVal) * plotH);
          const x = 10 + idx * gap;
          const y = 10 + plotH - h;
          const fill =
            pt.adequacy === "short"
              ? "url(#pat-rain-short)"
              : pt.adequacy === "excess"
                ? "url(#pat-rain-excess)"
                : "#0b7a43";
          const isSel = idx === activeIdx;
          return (
            <g
              key={pt.year}
              onClick={() => setSelectedIdx(idx)}
              role="button"
              style={{ cursor: "pointer" }}
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  setSelectedIdx(idx);
                }
              }}
            >
              <rect
                fill={fill}
                height={h}
                rx="2"
                stroke="#1b1230"
                strokeWidth={isSel ? 2.4 : 1.3}
                width={barW}
                x={x}
                y={y}
              />
              {pt.adequacy === "adequate" && (
                <circle
                  cx={x + barW / 2}
                  cy={Math.max(6, y - 3)}
                  fill="#b8f04a"
                  r="2.2"
                  stroke="#1b1230"
                  strokeWidth="1"
                />
              )}
              {(idx === 0 || idx === recent.length - 1 || idx % 5 === 0) && (
                <text
                  fill="#1b1230"
                  fontSize="8"
                  fontWeight="700"
                  textAnchor="middle"
                  x={x + barW / 2}
                  y={chartH - 5}
                >
                  {String(pt.year).slice(-2)}
                </text>
              )}
            </g>
          );
        })}
        {maxNeed > 0 && (
          <text fill="#1b1230" fontSize="8.5" fontWeight="800" x="10" y={Math.max(10, bandTop - 2)}>
            {tp.rainNeedBand.replace("{min}", String(minNeed)).replace("{max}", String(maxNeed))}
          </text>
        )}
      </svg>
    </ChartCard>
  );
}

export function DrySpellsChart({
  block,
  fetchedAt,
  locale,
}: {
  block: DrySpellsBlock | null | undefined;
  fetchedAt?: string | null;
  locale: Locale;
}) {
  const tp = I18N_COPY[locale].ux.breakdown.past;
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);
  const seasons = block?.seasons ?? [];

  if (!block || (block.status !== "ok" && block.status !== "partial") || seasons.length === 0) {
    return (
      <ChartCard
        locale={locale}
        provenanceFetchedAt={fetchedAt}
        provenanceSource="Open-Meteo 30-Year Rainfall Archive"
        provenanceUnavailable
        tableHeaders={[tp.yearCol, tp.valueCol, tp.statusCol]}
        tableRows={[]}
        takeaway={block?.detail || tp.noData}
        title={tp.dryTitle}
      >
        <p className="chart-empty-msg">{block?.detail || tp.noData}</p>
      </ChartCard>
    );
  }

  const recent = seasons.slice(-18);
  const activeIdx =
    selectedIdx !== null ? Math.min(selectedIdx, recent.length - 1) : recent.length - 1;
  const activePt = recent[activeIdx];
  const tol = block.tolerance_days ?? 14;
  const maxVal = Math.max(tol + 6, ...recent.map((s) => s.max_consecutive_dry_days), 20);
  const chartW = 320;
  const chartH = 122;
  const plotH = chartH - 28;
  const gap = (chartW - 20) / recent.length;
  const barW = Math.max(8, Math.floor(gap) - 3);
  const tolY = 10 + plotH - (tol / maxVal) * plotH;

  const takeaway = tp.dryTakeaway
    .replace("{days}", String(tol))
    .replace("{exceeded}", String(block.exceeded_seasons ?? 0))
    .replace("{total}", String(block.total_seasons ?? seasons.length));

  return (
    <ChartCard
      locale={locale}
      provenanceFetchedAt={fetchedAt}
      provenanceNote={block.tolerance_verification}
      provenanceSource="Open-Meteo 30-Year Rainfall Archive"
      tableHeaders={[tp.yearCol, `${tp.valueCol} (d)`, tp.statusCol]}
      tableRows={recent.map((s) => ({
        col1: String(s.year),
        col2: `${s.max_consecutive_dry_days} d`,
        col3: s.exceeded_tolerance ? "> tol" : "ok",
      }))}
      takeaway={takeaway}
      title={tp.dryTitle}
    >
      <div className="chart-inspect-bar">
        <span>{tp.tapHint}</span>
        {activePt && (
          <strong>
            {activePt.year}: {activePt.max_consecutive_dry_days} d
          </strong>
        )}
      </div>

      <svg
        aria-label={tp.dryTitle}
        className="insight-svg-chart"
        role="img"
        viewBox={`0 0 ${chartW} ${chartH}`}
      >
        {recent.map((pt, idx) => {
          const h = Math.max(4, (pt.max_consecutive_dry_days / maxVal) * plotH);
          const x = 10 + idx * gap;
          const y = 10 + plotH - h;
          const over = Boolean(pt.exceeded_tolerance || pt.max_consecutive_dry_days > tol);
          const isSel = idx === activeIdx;
          return (
            <g
              key={pt.year}
              onClick={() => setSelectedIdx(idx)}
              role="button"
              style={{ cursor: "pointer" }}
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  setSelectedIdx(idx);
                }
              }}
            >
              <rect
                fill={over ? "#ff4b2b" : "#b8f04a"}
                height={h}
                rx="2"
                stroke="#1b1230"
                strokeWidth={isSel ? 2.4 : 1.3}
                width={barW}
                x={x}
                y={y}
              />
              {over && (
                <polygon
                  fill="#ffb000"
                  points={`${x + barW / 2},${Math.max(2, y - 7)} ${x + barW / 2 - 3},${Math.max(5, y - 2)} ${x + barW / 2 + 3},${Math.max(5, y - 2)}`}
                  stroke="#1b1230"
                  strokeWidth="1"
                />
              )}
              {(idx === 0 || idx === recent.length - 1 || idx % 5 === 0) && (
                <text
                  fill="#1b1230"
                  fontSize="8"
                  fontWeight="700"
                  textAnchor="middle"
                  x={x + barW / 2}
                  y={chartH - 5}
                >
                  {String(pt.year).slice(-2)}
                </text>
              )}
            </g>
          );
        })}
        <line
          stroke="#1b1230"
          strokeDasharray="4 3"
          strokeWidth="2"
          x1="6"
          x2={chartW - 6}
          y1={tolY}
          y2={tolY}
        />
        <text fill="#1b1230" fontSize="8.5" fontWeight="800" x="10" y={Math.max(9, tolY - 3)}>
          {tp.dryToleranceLine.replace("{days}", String(tol))}
        </text>
      </svg>
    </ChartCard>
  );
}

export function YieldTrendChart({
  block,
  district,
  fetchedAt,
  locale,
}: {
  block: YieldInsightsBlock | null | undefined;
  district: string;
  fetchedAt?: string | null;
  locale: Locale;
}) {
  const tp = I18N_COPY[locale].ux.breakdown.past;
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);
  const series = block?.series ?? [];

  if (!block || (block.status !== "ok" && block.status !== "partial") || series.length === 0) {
    return (
      <ChartCard
        locale={locale}
        provenanceFetchedAt={fetchedAt}
        provenanceSource="Government Official APY Crop Yield Statistics"
        provenanceUnavailable
        tableHeaders={[tp.yearCol, tp.valueCol, tp.statusCol]}
        tableRows={[]}
        takeaway={tp.yieldNoData
          .replace("{district}", district)
          .replace("{reason}", block?.fallback_reason || block?.detail || tp.noData)}
        title={tp.yieldTitle}
      >
        <p className="chart-empty-msg">
          {tp.yieldNoData
            .replace("{district}", district)
            .replace("{reason}", block?.fallback_reason || block?.detail || tp.noData)}
        </p>
      </ChartCard>
    );
  }

  const pts = series.slice(-16);
  const activeIdx = selectedIdx !== null ? Math.min(selectedIdx, pts.length - 1) : pts.length - 1;
  const activePt = pts[activeIdx];
  const maxY = Math.max(...pts.map((p) => p.yield_kg_ha), 500);
  const chartW = 320;
  const chartH = 126;
  const plotH = chartH - 28;
  const stepX = pts.length > 1 ? (chartW - 32) / (pts.length - 1) : 1;

  const polylinePts = pts
    .map((p, idx) => `${16 + idx * stepX},${12 + plotH - (p.yield_kg_ha / maxY) * plotH}`)
    .join(" ");

  const maVal = block.moving_avg_5y_kg_ha ?? null;
  const maY = maVal != null ? 12 + plotH - (maVal / maxY) * plotH : null;

  const sign = (block.linear_trend_pct_per_year ?? 0) > 0 ? "+" : "";
  const takeaway = tp.yieldTakeaway
    .replace(
      "{avg}",
      String(Math.round(block.moving_avg_5y_kg_ha ?? pts[pts.length - 1].yield_kg_ha)),
    )
    .replace("{trend}", `${sign}${(block.linear_trend_pct_per_year ?? 0).toFixed(1)}%`)
    .replace("{cv}", String(Math.round(block.variability_cv_pct ?? 0)))
    .replace("{n}", String(block.n_years ?? pts.length));

  const spear = block.spearman_vs_rain;
  const assocText =
    spear && spear.rho != null
      ? tp.yieldAssociation
          .replace("{rho}", spear.rho.toFixed(2))
          .replace("{n}", String(spear.n ?? 0))
      : spear?.note || "";

  return (
    <ChartCard
      locale={locale}
      provenanceFetchedAt={fetchedAt}
      provenanceSource="Government Official APY Crop Yield Statistics"
      tableHeaders={[tp.yearCol, `${tp.valueCol} (kg/ha)`, tp.statusCol]}
      tableRows={pts.map((p) => ({
        col1: String(p.year),
        col2: `${Math.round(p.yield_kg_ha)} kg/ha`,
        col3: block.scope || "district",
      }))}
      takeaway={takeaway}
      title={`${tp.yieldTitle} (${block.normalized_district || block.normalized_state || district})`}
    >
      <div className="chart-inspect-bar">
        <span>{tp.tapHint}</span>
        {activePt && (
          <strong>
            {activePt.year}: {Math.round(activePt.yield_kg_ha)} kg/ha
          </strong>
        )}
      </div>

      <svg
        aria-label={tp.yieldTitle}
        className="insight-svg-chart"
        role="img"
        viewBox={`0 0 ${chartW} ${chartH}`}
      >
        {maY !== null && (
          <line
            stroke="#3a2fd8"
            strokeDasharray="5 3"
            strokeWidth="2"
            x1="12"
            x2={chartW - 12}
            y1={maY}
            y2={maY}
          />
        )}
        <polyline fill="none" stroke="#1b1230" strokeWidth="3" points={polylinePts} />
        {pts.map((p, idx) => {
          const cx = 16 + idx * stepX;
          const cy = 12 + plotH - (p.yield_kg_ha / maxY) * plotH;
          const isSel = idx === activeIdx;
          return (
            <g
              key={p.year}
              onClick={() => setSelectedIdx(idx)}
              role="button"
              style={{ cursor: "pointer" }}
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  setSelectedIdx(idx);
                }
              }}
            >
              <circle
                cx={cx}
                cy={cy}
                fill={isSel ? "#ffb000" : "#b8f04a"}
                r={isSel ? 5.2 : 3.6}
                stroke="#1b1230"
                strokeWidth="2"
              />
              {(idx === 0 || idx === pts.length - 1 || idx % 4 === 0) && (
                <text
                  fill="#1b1230"
                  fontSize="8"
                  fontWeight="700"
                  textAnchor="middle"
                  x={cx}
                  y={chartH - 5}
                >
                  {String(p.year).slice(-2)}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      {assocText && <small className="chart-association-note">{assocText}</small>}
    </ChartCard>
  );
}

export function MspAndMandiChart({
  block,
  fetchedAt,
  locale,
}: {
  block: PriceInsightsBlock | null | undefined;
  fetchedAt?: string | null;
  locale: Locale;
}) {
  const tp = I18N_COPY[locale].ux.breakdown.past;
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);
  const mspPts = block?.msp_history ?? [];
  const mandi = block?.latest_mandi;

  if (!block || (mspPts.length === 0 && !mandi)) {
    return (
      <ChartCard
        locale={locale}
        provenanceFetchedAt={fetchedAt}
        provenanceSource="Official Government MSP Notifications"
        provenanceUnavailable
        tableHeaders={[tp.yearCol, tp.valueCol, tp.statusCol]}
        tableRows={[]}
        takeaway={block?.detail || tp.noData}
        title={tp.priceTitle}
      >
        <p className="chart-empty-msg">{block?.detail || tp.noData}</p>
      </ChartCard>
    );
  }

  const activeIdx =
    selectedIdx !== null
      ? Math.min(selectedIdx, Math.max(0, mspPts.length - 1))
      : Math.max(0, mspPts.length - 1);
  const activePt = mspPts[activeIdx];
  const latestMsp = mspPts[mspPts.length - 1];
  const maxVal = Math.max(...mspPts.map((m) => m.price), mandi?.modal_price ?? 0, 1000);
  const chartW = 320;
  const chartH = 114;
  const plotH = chartH - 26;
  const stepX = mspPts.length > 1 ? (chartW - 40) / (mspPts.length - 1) : 1;

  const linePts = mspPts
    .map((m, idx) => `${20 + idx * stepX},${10 + plotH - (m.price / maxVal) * plotH}`)
    .join(" ");

  const takeaway =
    mandi && mandi.modal_price != null
      ? tp.priceTakeaway
          .replace("{latest}", latestMsp ? `₹${latestMsp.price}/q` : "--")
          .replace("{mandi}", `₹${mandi.modal_price}/q`)
          .replace("{date}", mandi.arrival_date || "--")
      : tp.mspOnlyTakeaway.replace("{latest}", latestMsp ? `₹${latestMsp.price}/q` : "--");

  return (
    <ChartCard
      locale={locale}
      provenanceFetchedAt={mandi?.fetched_at || fetchedAt}
      provenanceNote={block.msp_verification}
      provenanceSource="Official Government MSP + Agmarknet Live Mandi"
      tableHeaders={[tp.yearCol, `${tp.valueCol} (₹/q)`, tp.statusCol]}
      tableRows={[
        ...mspPts.map((m) => {
          const shortUnit = !m.unit || /quintal/i.test(m.unit) ? "q" : m.unit;
          return {
            col1: m.year,
            col2: `₹${m.price}/${shortUnit}`,
            col3: block.msp_verification || "TODO-VERIFY",
          };
        }),
        ...(mandi?.modal_price != null
          ? [
              {
                col1: mandi.arrival_date || "Latest",
                col2: `₹${mandi.modal_price}/q`,
                col3: mandi.market || "Mandi",
              },
            ]
          : []),
      ]}
      takeaway={takeaway}
      title={tp.priceTitle}
    >
      <div className="chart-inspect-bar">
        <span>{tp.tapHint}</span>
        {activePt && (
          <strong>
            {activePt.year}: ₹{activePt.price}/q
          </strong>
        )}
      </div>

      {mspPts.length > 0 && (
        <svg
          aria-label={tp.priceTitle}
          className="insight-svg-chart"
          role="img"
          viewBox={`0 0 ${chartW} ${chartH}`}
        >
          <polyline fill="none" stroke="#c21555" strokeWidth="3" points={linePts} />
          {mspPts.map((m, idx) => {
            const cx = 20 + idx * stepX;
            const cy = 10 + plotH - (m.price / maxVal) * plotH;
            const isSel = idx === activeIdx;
            return (
              <g
                key={m.year}
                onClick={() => setSelectedIdx(idx)}
                role="button"
                style={{ cursor: "pointer" }}
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSelectedIdx(idx);
                  }
                }}
              >
                <rect
                  fill={isSel ? "#ffb000" : "#ffffff"}
                  height="8"
                  stroke="#1b1230"
                  strokeWidth="2"
                  width="8"
                  x={cx - 4}
                  y={cy - 4}
                />
                <text
                  fill="#1b1230"
                  fontSize="7.5"
                  fontWeight="700"
                  textAnchor="middle"
                  x={cx}
                  y={chartH - 5}
                >
                  {m.year.slice(0, 4)}
                </text>
              </g>
            );
          })}
        </svg>
      )}
    </ChartCard>
  );
}

export function ForecastRainStripChart({
  daily,
  fetchedAt,
  cached,
  locale,
}: {
  daily: DailyWeatherSummary[];
  fetchedAt?: string | null;
  cached?: boolean;
  locale: Locale;
}) {
  const tn = I18N_COPY[locale].ux.breakdown.next;
  const tp = I18N_COPY[locale].ux.breakdown.past;
  const tnow = I18N_COPY[locale].ux.breakdown.now;
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);
  const days = daily.slice(0, 7);

  if (days.length === 0) {
    return (
      <ChartCard
        locale={locale}
        provenanceFetchedAt={fetchedAt}
        provenanceSource="Open-Meteo Weather & Soil Telemetry"
        provenanceUnavailable
        tableHeaders={[tp.yearCol, tp.valueCol, tp.statusCol]}
        tableRows={[]}
        takeaway={tp.noData}
        title={tn.rainTitle}
      >
        <p className="chart-empty-msg">{tp.noData}</p>
      </ChartCard>
    );
  }

  const totalMm = Math.round(days.reduce((sum, d) => sum + (d.precipitation_sum_mm ?? 0), 0));
  const activeIdx = selectedIdx !== null ? Math.min(selectedIdx, days.length - 1) : 0;
  const activeDay = days[activeIdx];
  const maxMm = Math.max(20, ...days.map((d) => d.precipitation_sum_mm ?? 0));
  const chartW = 320;
  const chartH = 112;
  const plotH = chartH - 26;
  const gap = (chartW - 28) / days.length;
  const barW = Math.max(16, Math.floor(gap) - 6);

  return (
    <ChartCard
      locale={locale}
      provenanceCached={cached}
      provenanceFetchedAt={fetchedAt}
      provenanceSource="Open-Meteo Weather & Soil Telemetry"
      tableHeaders={[tp.yearCol, `${tp.valueCol} (mm)`, tnow.tempMax]}
      tableRows={days.map((d) => ({
        col1: d.date,
        col2: `${d.precipitation_sum_mm ?? 0} mm`,
        col3: `${d.temp_max_c ?? "--"}°C`,
      }))}
      takeaway={tn.rainTotal.replace("{mm}", String(totalMm))}
      title={tn.rainTitle}
    >
      <div className="chart-inspect-bar">
        <span>{tp.tapHint}</span>
        {activeDay && (
          <strong>
            {activeDay.date}: {activeDay.precipitation_sum_mm ?? 0} mm ·{" "}
            {activeDay.temp_max_c ?? "--"}°C
          </strong>
        )}
      </div>

      <svg
        aria-label={tn.rainTitle}
        className="insight-svg-chart"
        role="img"
        viewBox={`0 0 ${chartW} ${chartH}`}
      >
        {days.map((d, idx) => {
          const val = d.precipitation_sum_mm ?? 0;
          const h = Math.max(4, (val / maxMm) * plotH);
          const x = 14 + idx * gap;
          const y = 10 + plotH - h;
          const isSel = idx === activeIdx;
          return (
            <g
              key={d.date}
              onClick={() => setSelectedIdx(idx)}
              role="button"
              style={{ cursor: "pointer" }}
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  setSelectedIdx(idx);
                }
              }}
            >
              <rect
                fill={val >= 25 ? "#3a2fd8" : "#19c7d9"}
                height={h}
                rx="3"
                stroke="#1b1230"
                strokeWidth={isSel ? 2.5 : 1.5}
                width={barW}
                x={x}
                y={y}
              />
              <text
                fill="#1b1230"
                fontSize="8"
                fontWeight="750"
                textAnchor="middle"
                x={x + barW / 2}
                y={chartH - 5}
              >
                {d.date.slice(5)}
              </text>
            </g>
          );
        })}
      </svg>
    </ChartCard>
  );
}
