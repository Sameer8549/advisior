import { useId, useMemo, useState } from "react";
import { I18N_COPY, type Locale } from "../../i18n";
import type {
  InsightsResponse,
  RainLevel,
  Season,
  SoilTest,
  SoilType,
  WaterSource,
  WeatherResponse,
} from "../../api/types";
import {
  type Answers,
  RAIN_UI_TO_ENUM,
  SEASON_UI_TO_ENUM,
  SOIL_UI_TO_ENUM,
  type UiCropResult,
  WATER_UI_TO_ENUM,
} from "../../engine/advisor";
import { recommendCropsOffline } from "../../engine/offlineRecommend";
import { localizeOptionValue } from "../../engine/whyAnalysis";
import { ProvenanceChip } from "../ProvenanceChip";

type GraphMetric = "fit" | "rainfall" | "yield" | "price";
type TimeWindow = "all" | "10y" | "5y";
type MonthFilter = "all" | number; // "all" (Jan-Dec) or 1..12

interface LinePoint {
  key: string;
  xLabel: string;
  fullLabel: string;
  value: number;
  unit: string;
  note?: string;
  inSeason?: boolean;
}

const SEASON_FOR_MONTH: Record<number, Season> = {
  1: "rabi",
  2: "rabi",
  3: "zaid",
  4: "zaid",
  5: "zaid",
  6: "kharif",
  7: "kharif",
  8: "kharif",
  9: "kharif",
  10: "kharif",
  11: "rabi",
  12: "rabi",
};

function formatTickValue(val: number, unit: string): string {
  if (unit === "₹") return `₹${Math.round(val)}`;
  if (unit === "%") return `${Math.round(val)}%`;
  return `${Math.round(val)}`;
}

function SingleLineChart({
  ariaLabel,
  points,
  unit,
  selectedIndex,
  onSelectPoint,
  refValue,
  refLabel,
  minBound,
  maxBound,
}: {
  ariaLabel: string;
  points: LinePoint[];
  unit: string;
  selectedIndex: number;
  onSelectPoint: (idx: number) => void;
  refValue?: number | null;
  refLabel?: string;
  minBound?: number;
  maxBound?: number;
}) {
  const gradId = useId().replace(/:/g, "");
  const chartW = 340;
  const chartH = 194;
  const padL = 44;
  const padR = 16;
  const padT = 26;
  const padB = 28;
  const plotW = chartW - padL - padR;
  const plotH = chartH - padT - padB;

  const rawMax = Math.max(
    maxBound ?? 0,
    ...points.map((p) => p.value),
    refValue ?? 0,
    unit === "%" ? 100 : 10,
  );
  const rawMin = minBound != null ? minBound : 0;
  const ceiling = unit === "%" ? 100 : Math.ceil((rawMax * 1.15) / 10) * 10;
  const span = Math.max(1, ceiling - rawMin);

  const yFor = (v: number) => padT + plotH - ((v - rawMin) / span) * plotH;
  const stepX = points.length > 1 ? plotW / (points.length - 1) : 0;
  const xFor = (idx: number) => (points.length > 1 ? padL + idx * stepX : padL + plotW / 2);

  const polyPoints = points
    .map((p, idx) => `${xFor(idx).toFixed(1)},${yFor(p.value).toFixed(1)}`)
    .join(" ");
  const areaPath =
    points.length > 1
      ? `M ${xFor(0).toFixed(1)},${(padT + plotH).toFixed(1)} ` +
        points.map((p, idx) => `L ${xFor(idx).toFixed(1)},${yFor(p.value).toFixed(1)}`).join(" ") +
        ` L ${xFor(points.length - 1).toFixed(1)},${(padT + plotH).toFixed(1)} Z`
      : "";

  // Group contiguous in-season months for gentle background band
  const seasonBands: Array<{ startIdx: number; endIdx: number }> = [];
  points.forEach((p, idx) => {
    if (p.inSeason) {
      const last = seasonBands[seasonBands.length - 1];
      if (last && last.endIdx === idx - 1) {
        last.endIdx = idx;
      } else {
        seasonBands.push({ startIdx: idx, endIdx: idx });
      }
    }
  });

  const safeIdx = Math.max(0, Math.min(selectedIndex, Math.max(0, points.length - 1)));
  const activePt = points[safeIdx];
  const activeX = xFor(safeIdx);
  const activeY = activePt ? yFor(activePt.value) : padT + plotH / 2;

  const badgeText = activePt
    ? `${activePt.xLabel}: ${unit === "₹" ? `₹${Math.round(activePt.value)}/q` : `${Math.round(activePt.value)}${unit === "%" ? "%" : ` ${unit}`}`}`
    : "";
  const badgeW = Math.min(132, Math.max(66, badgeText.length * 6.4 + 14));
  const badgeX = Math.max(padL, Math.min(chartW - padR - badgeW, activeX - badgeW / 2));
  const badgeY = Math.max(4, activeY - 24);

  const showEveryN = points.length <= 12 ? 1 : Math.max(1, Math.ceil(points.length / 5));

  return (
    <svg
      aria-label={ariaLabel}
      className="insight-svg-chart"
      data-testid="dynamic-breakdown-svg"
      role="img"
      viewBox={`0 0 ${chartW} ${chartH}`}
    >
      <defs>
        <linearGradient id={gradId} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor="#25148d" stopOpacity="0.24" />
          <stop offset="100%" stopColor="#25148d" stopOpacity="0.02" />
        </linearGradient>
      </defs>

      {/* Plot container */}
      <rect
        fill="#ffffff"
        height={plotH}
        rx="8"
        stroke="#e3dccb"
        strokeWidth="1"
        width={plotW}
        x={padL}
        y={padT}
      />

      {/* Highlight active crop season months softly */}
      {seasonBands.map((band, bi) => {
        const bx = Math.max(padL, xFor(band.startIdx) - (stepX || 12) * 0.45);
        const bxEnd = Math.min(padL + plotW, xFor(band.endIdx) + (stepX || 12) * 0.45);
        return (
          <rect
            fill="#a9e81f"
            height={plotH}
            key={bi}
            opacity="0.16"
            width={Math.max(4, bxEnd - bx)}
            x={bx}
            y={padT}
          />
        );
      })}

      {/* 3 clean horizontal grid lines + Y-axis labels */}
      {[0, 0.5, 1].map((frac) => {
        const val = rawMin + span * frac;
        const y = yFor(val);
        return (
          <g key={frac}>
            <line
              stroke="#e5dfd0"
              strokeDasharray={frac === 0 ? undefined : "3 3"}
              strokeWidth="1"
              x1={padL}
              x2={padL + plotW}
              y1={y}
              y2={y}
            />
            <text
              fill="#4b425c"
              fontSize="8.5"
              fontWeight="750"
              textAnchor="end"
              x={padL - 5}
              y={y + 3}
            >
              {formatTickValue(val, unit)}
            </text>
          </g>
        );
      })}

      {/* Unit tag top-left */}
      <text fill="#4b425c" fontSize="8" fontWeight="850" textAnchor="end" x={padL - 5} y={padT - 8}>
        {unit === "₹" ? "₹/q" : unit}
      </text>

      {/* Reference dashed target/average line */}
      {refValue != null && refValue >= rawMin && refValue <= ceiling && (
        <g>
          <line
            stroke="#127a43"
            strokeDasharray="5 3"
            strokeWidth="1.6"
            x1={padL}
            x2={padL + plotW}
            y1={yFor(refValue)}
            y2={yFor(refValue)}
          />
          {refLabel && (
            <text
              fill="#127a43"
              fontSize="8"
              fontWeight="850"
              textAnchor="end"
              x={padL + plotW - 4}
              y={Math.max(padT + 10, yFor(refValue) - 4)}
            >
              {refLabel}
            </text>
          )}
        </g>
      )}

      {/* Soft gradient area + single clean line */}
      {areaPath && <path d={areaPath} fill={`url(#${gradId})`} />}
      {points.length > 1 && (
        <polyline
          fill="none"
          points={polyPoints}
          stroke="#25148d"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="2.8"
        />
      )}

      {/* Interactive markers + X-axis labels */}
      {points.map((p, idx) => {
        const cx = xFor(idx);
        const cy = yFor(p.value);
        const isSel = idx === safeIdx;
        const showX =
          idx % showEveryN === 0 || idx === points.length - 1 || (points.length <= 12 && isSel);
        return (
          <g
            aria-label={`${p.fullLabel}: ${p.value} ${unit}`}
            key={p.key}
            onClick={() => onSelectPoint(idx)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onSelectPoint(idx);
              }
            }}
            role="button"
            style={{ cursor: "pointer" }}
            tabIndex={0}
          >
            {/* Large invisible hit target for easy farmer finger tapping */}
            <circle cx={cx} cy={cy} fill="transparent" r="13" />
            <circle
              cx={cx}
              cy={cy}
              fill={isSel ? "#ffb000" : p.inSeason ? "#a9e81f" : "#ffffff"}
              r={isSel ? 6 : 3.8}
              stroke="#1b1230"
              strokeWidth={isSel ? "2.2" : "1.8"}
            />
            {showX && (
              <text
                fill={isSel ? "#25148d" : "#1b1230"}
                fontSize={points.length <= 12 ? "8" : "8.2"}
                fontWeight={isSel ? "900" : "750"}
                textAnchor="middle"
                x={cx}
                y={chartH - 10}
              >
                {p.xLabel}
              </text>
            )}
          </g>
        );
      })}

      {/* Floating callout pill for active point */}
      {activePt && (
        <g pointerEvents="none">
          <rect fill="#1b1230" height="17" rx="8.5" width={badgeW} x={badgeX} y={badgeY} />
          <text
            fill="#ffffff"
            fontSize="8.5"
            fontWeight="850"
            textAnchor="middle"
            x={badgeX + badgeW / 2}
            y={badgeY + 11.5}
          >
            {badgeText}
          </text>
        </g>
      )}
    </svg>
  );
}

export function DynamicBreakdownGraph({
  crop,
  cropId,
  answers,
  soilTest,
  insights,
  weather,
  district,
  locale,
}: {
  crop: UiCropResult;
  cropId: string;
  answers: Answers;
  soilTest?: SoilTest | null;
  insights?: InsightsResponse | null;
  weather?: WeatherResponse | null;
  district: string;
  locale: Locale;
}) {
  const t = I18N_COPY[locale];
  const tb = t.ux.breakdownDynamic;
  const tp = t.ux.breakdown.past;

  const baseSoil = (SOIL_UI_TO_ENUM[answers.soil] || "black") as SoilType;
  const baseSeason = (SEASON_UI_TO_ENUM[answers.season] || "kharif") as Season;
  const baseRain = (RAIN_UI_TO_ENUM[answers.rain] || "medium") as RainLevel;
  const baseWater = (WATER_UI_TO_ENUM[answers.water] || "rainfed") as WaterSource;

  const [metric, setMetric] = useState<GraphMetric>("fit");
  const [monthFilter, setMonthFilter] = useState<MonthFilter>("all");
  const [windowFilter, setWindowFilter] = useState<TimeWindow>("all");
  const [filterRain, setFilterRain] = useState<RainLevel>(baseRain);
  const [filterWater, setFilterWater] = useState<WaterSource>(baseWater);
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);
  const [tableOpen, setTableOpen] = useState(false);

  const cropDisplay = crop.local[locale] || crop.name;
  const monthsShort = t.months;

  const switchMetric = (nextMetric: GraphMetric) => {
    setMetric(nextMetric);
    setSelectedIdx(null);
    if (nextMetric === "price" && windowFilter === "10y") {
      setWindowFilter("5y");
    }
  };

  // Precompute all 3 seasonal scores cleanly so any of the 12 calendar months maps cleanly
  const baseOffline = useMemo(
    () =>
      recommendCropsOffline({
        soil: baseSoil,
        season: baseSeason,
        rain: baseRain,
        water: baseWater,
        ...(soilTest ? { soil_test: soilTest } : {}),
        locale,
      }),
    [baseSoil, baseSeason, baseRain, baseWater, soilTest, locale],
  );

  const offlineBySeason = useMemo(() => {
    const compute = (season: Season) =>
      recommendCropsOffline({
        soil: baseSoil,
        season,
        rain: filterRain,
        water: filterWater,
        ...(soilTest ? { soil_test: soilTest } : {}),
        locale,
      });
    return {
      kharif: compute("kharif"),
      rabi: compute("rabi"),
      zaid: compute("zaid"),
    };
  }, [baseSoil, filterRain, filterWater, soilTest, locale]);

  // View 1: Crop Suitability by Month (Jan-Dec single line chart)
  const fitView = useMemo(() => {
    const targetNameLower = crop.name.toLowerCase();
    const baseMatch = baseOffline.recommendations.find(
      (r) => r.name.toLowerCase() === targetNameLower || r.name.toLowerCase() === cropId,
    );
    const baseScore = Math.round(
      baseMatch?.breakdown?.final_score ?? crop.breakdown?.final_score ?? crop.score * 20,
    );

    const points: LinePoint[] = Array.from({ length: 12 }, (_, idx) => {
      const monthNum = idx + 1;
      const mSeason = SEASON_FOR_MONTH[monthNum];
      const recSet = offlineBySeason[mSeason];
      const found = recSet.recommendations.find(
        (r) => r.name.toLowerCase() === targetNameLower || r.name.toLowerCase() === cropId,
      );
      const pct = Math.round(found?.breakdown?.final_score ?? (found ? found.score * 20 : 0));
      const mName = monthsShort[idx] ?? String(monthNum);
      return {
        key: `m-${monthNum}`,
        xLabel: mName,
        fullLabel: `${mName} (${localizeOptionValue("season", mSeason, locale)})`,
        value: pct,
        unit: "%",
        note: found?.fit || crop.fit,
        inSeason: mSeason === baseSeason,
      };
    });

    // Peak across 12 months vs active filtered month
    const focusSeason: Season = monthFilter === "all" ? baseSeason : SEASON_FOR_MONTH[monthFilter];
    const focusRecs = offlineBySeason[focusSeason];
    const rankIdx = focusRecs.recommendations.findIndex(
      (r) => r.name.toLowerCase() === targetNameLower || r.name.toLowerCase() === cropId,
    );
    const activeMatch = rankIdx >= 0 ? focusRecs.recommendations[rankIdx] : undefined;

    const bestPoint = [...points].sort((a, b) => b.value - a.value)[0];
    const activeMonthIdx =
      monthFilter !== "all"
        ? monthFilter - 1
        : points.findIndex((p) => p.value === bestPoint?.value);
    const focusPt = points[Math.max(0, activeMonthIdx)];

    const factors = activeMatch?.breakdown?.factors ?? [];
    const sortedByRatio = [...factors].sort(
      (a, b) =>
        b.score_points / Math.max(1, b.max_points) - a.score_points / Math.max(1, a.max_points),
    );
    const strongest = sortedByRatio[0];
    const weakest = sortedByRatio[sortedByRatio.length - 1];

    const sLabel = localizeOptionValue("soil", baseSoil, locale);
    const rLabel = localizeOptionValue("rain", filterRain, locale);
    const wLabel = localizeOptionValue("water", filterWater, locale);
    const seLabel = localizeOptionValue("season", focusSeason, locale);

    let analysis =
      monthFilter === "all"
        ? tb.fitAnalysisSummary
            .replace("{soil}", sLabel)
            .replace("{rain}", rLabel)
            .replace("{water}", wLabel)
            .replace("{crop}", cropDisplay)
            .replace("{pct}", String(bestPoint?.value ?? 0))
            .replace("{fit}", bestPoint?.note || crop.fit)
            .replace(
              "{rank}",
              String(rankIdx >= 0 ? rankIdx + 1 : focusRecs.recommendations.length + 1),
            )
            .replace("{total}", String(focusRecs.recommendations.length))
        : tb.fitMonthSummary
            .replace("{month}", monthsShort[monthFilter - 1] ?? String(monthFilter))
            .replace("{season}", seLabel)
            .replace("{soil}", sLabel)
            .replace("{rain}", rLabel)
            .replace("{water}", wLabel)
            .replace("{crop}", cropDisplay)
            .replace("{pct}", String(focusPt?.value ?? 0))
            .replace("{fit}", focusPt?.note || crop.fit);

    if (strongest) {
      const fName =
        t.ux.furrowFactors[strongest.factor as keyof typeof t.ux.furrowFactors] || strongest.factor;
      analysis += tb.fitAnalysisStrongest
        .replace("{factor}", fName)
        .replace("{pts}", String(strongest.score_points))
        .replace("{max}", String(strongest.max_points));
    }
    if (weakest && weakest.factor !== strongest?.factor) {
      const fName =
        t.ux.furrowFactors[weakest.factor as keyof typeof t.ux.furrowFactors] || weakest.factor;
      analysis += tb.fitAnalysisWeakest
        .replace("{factor}", fName)
        .replace("{pts}", String(weakest.score_points))
        .replace("{max}", String(weakest.max_points));
    }
    if (filterRain !== baseRain || filterWater !== baseWater) {
      const delta = (focusPt?.value ?? 0) - baseScore;
      analysis += tb.fitAnalysisDelta
        .replace("{crop}", cropDisplay)
        .replace("{delta}", `${delta >= 0 ? "+" : ""}${delta}`);
    }

    return {
      points,
      defaultIdx: Math.max(0, activeMonthIdx),
      analysis,
    };
  }, [
    crop,
    cropId,
    cropDisplay,
    baseOffline,
    offlineBySeason,
    monthsShort,
    baseSoil,
    baseSeason,
    baseRain,
    baseWater,
    filterRain,
    filterWater,
    monthFilter,
    locale,
    t.ux.furrowFactors,
    tb,
  ]);

  // Present 7-day forecast total
  const presentRain7dMm = useMemo(() => {
    const daily = weather?.daily ?? [];
    if (weather?.status !== "ok" || daily.length === 0) return null;
    return Math.round(daily.reduce((sum, d) => sum + (d.precipitation_sum_mm ?? 0), 0));
  }, [weather]);

  // View 2: Rainfall Single Line (All Months Jan-Dec OR Single Month Year-by-Year)
  const rainView = useMemo(() => {
    const block = insights?.rain_history;
    const monthly = block?.monthly ?? [];
    const seasonMonthsSet = new Set(block?.season_months ?? []);
    const minNeed = block?.crop_need_mm?.min_mm ?? 0;
    const maxNeed = block?.crop_need_mm?.max_mm ?? 0;
    const fcText = presentRain7dMm != null ? String(presentRain7dMm) : "--";

    // Case A: Month filter is specific (1..12) AND monthly per-year archive exists
    if (monthFilter !== "all" && monthly.length === 12) {
      const entry = monthly.find((m) => m.month === monthFilter);
      const allYears = entry?.years ?? [];
      const filteredYears =
        windowFilter === "5y"
          ? allYears.slice(-5)
          : windowFilter === "10y"
            ? allYears.slice(-10)
            : allYears;

      const pts: LinePoint[] = filteredYears.map((yr) => ({
        key: `${monthFilter}-${yr.year}`,
        xLabel: String(yr.year),
        fullLabel: `${monthsShort[monthFilter - 1]} ${yr.year}`,
        value: Math.round(yr.total_mm),
        unit: "mm",
        inSeason: seasonMonthsSet.has(monthFilter),
      }));

      const meanMm =
        pts.length > 0 ? Math.round(pts.reduce((s, p) => s + p.value, 0) / pts.length) : 0;
      const wettest = pts.length > 0 ? [...pts].sort((a, b) => b.value - a.value)[0] : null;
      const driest = pts.length > 0 ? [...pts].sort((a, b) => a.value - b.value)[0] : null;
      const latest = pts[pts.length - 1];

      const analysis =
        pts.length > 0
          ? tb.rainMonthSummary
              .replace("{month}", monthsShort[monthFilter - 1] ?? String(monthFilter))
              .replace("{count}", String(pts.length))
              .replace("{mean}", String(meanMm))
              .replace("{max}", String(wettest?.value ?? 0))
              .replace("{maxYr}", wettest?.xLabel ?? "--")
              .replace("{min}", String(driest?.value ?? 0))
              .replace("{minYr}", driest?.xLabel ?? "--")
              .replace("{latestYr}", latest?.xLabel ?? "--")
              .replace("{latest}", String(latest?.value ?? 0))
              .replace("{fc}", fcText)
          : block?.detail || tb.historyUnavailable;

      return {
        points: pts,
        refValue: meanMm > 0 ? meanMm : null,
        refLabel: meanMm > 0 ? `Avg ${meanMm} mm` : undefined,
        analysis,
        cached: Boolean(block?.cached),
        verification: block?.crop_need_mm?.verification,
      };
    }

    // Case B: "All months" -> Jan-Dec Monthly Average Curve (recomputed over All/10y/5y window)
    if (monthly.length === 12) {
      const pts: LinePoint[] = monthly.map((m) => {
        const yrs = m.years ?? [];
        const sliced =
          windowFilter === "5y" ? yrs.slice(-5) : windowFilter === "10y" ? yrs.slice(-10) : yrs;
        const meanVal =
          sliced.length > 0
            ? Math.round(sliced.reduce((s, y) => s + y.total_mm, 0) / sliced.length)
            : Math.round(m.mean_mm);
        const mLabel = monthsShort[m.month - 1] ?? String(m.month);
        return {
          key: `rain-m-${m.month}`,
          xLabel: mLabel,
          fullLabel: mLabel,
          value: meanVal,
          unit: "mm",
          note: m.total_years ? `${m.wet_years ?? 0}/${m.total_years} yrs ≥5mm` : "",
          inSeason: seasonMonthsSet.has(m.month),
        };
      });

      const peakPt = [...pts].sort((a, b) => b.value - a.value)[0];
      const lowPt = [...pts].sort((a, b) => a.value - b.value)[0];
      const adequate = block?.adequacy?.adequate_seasons ?? 0;
      const totalSeasons = block?.adequacy?.total_seasons ?? block?.seasons?.length ?? 0;

      const analysis = tb.rainAnalysisSummary
        .replace("{peakMonth}", peakPt?.xLabel ?? "--")
        .replace("{peakMm}", String(peakPt?.value ?? 0))
        .replace("{lowMonth}", lowPt?.xLabel ?? "--")
        .replace("{lowMm}", String(lowPt?.value ?? 0))
        .replace("{min}", String(minNeed || "--"))
        .replace("{max}", String(maxNeed || "--"))
        .replace("{adequate}", String(adequate))
        .replace("{total}", String(totalSeasons))
        .replace("{fc}", fcText);

      return {
        points: pts,
        refValue: null,
        refLabel: undefined,
        analysis,
        cached: Boolean(block?.cached),
        verification: block?.crop_need_mm?.verification,
      };
    }

    // Fallback when only seasonal rain totals exist (legacy / mocked fixtures without monthly[])
    const rawSeasons = block?.seasons ?? [];
    const slicedSeasons =
      windowFilter === "5y"
        ? rawSeasons.slice(-5)
        : windowFilter === "10y"
          ? rawSeasons.slice(-10)
          : rawSeasons;
    const pts: LinePoint[] = slicedSeasons.map((s) => ({
      key: `yr-${s.year}`,
      xLabel: String(s.year),
      fullLabel: `${s.year} (${s.adequacy})`,
      value: Math.round(s.total_mm),
      unit: "mm",
      note: s.adequacy,
    }));
    const meanMm =
      pts.length > 0 ? Math.round(pts.reduce((sum, p) => sum + p.value, 0) / pts.length) : 0;
      const analysis =
        pts.length > 0
          ? tp.rainTakeaway
              .replace("{adequate}", String(block?.adequacy?.adequate_seasons ?? 0))
              .replace("{total}", String(block?.adequacy?.total_seasons ?? pts.length))
              .replace("{mean}", String(meanMm))
          : block?.status === "rate_limited"
            ? `Rate limited — try again in ${block.retry_after_seconds ?? 15} seconds.`
            : block?.detail || tb.historyUnavailable;

    return {
      points: pts,
      refValue: meanMm > 0 ? meanMm : null,
      refLabel: meanMm > 0 ? `Avg ${meanMm} mm` : undefined,
      analysis,
      cached: Boolean(block?.cached),
      verification: block?.crop_need_mm?.verification,
    };
  }, [insights?.rain_history, monthFilter, windowFilter, monthsShort, presentRain7dMm, tb, tp]);

  // View 3: Yield Trend (Single Line)
  const yieldView = useMemo(() => {
    const block = insights?.yield;
    const raw = block?.series ?? [];
    const filtered =
      windowFilter === "5y" ? raw.slice(-5) : windowFilter === "10y" ? raw.slice(-10) : raw;

    const points: LinePoint[] = filtered.map((s) => ({
      key: `yld-${s.year}`,
      xLabel: String(s.year),
      fullLabel: String(s.year),
      value: Math.round(s.yield_kg_ha),
      unit: "kg/ha",
      note: `${Math.round(s.area_ha)} ha`,
    }));

    const trend = block?.linear_trend_pct_per_year;
    const trendStr = trend != null ? `${trend > 0 ? "+" : ""}${trend.toFixed(1)}` : "--";
    const latest = filtered[filtered.length - 1];
    const ma5 = block?.moving_avg_5y_kg_ha != null ? Math.round(block.moving_avg_5y_kg_ha) : null;
    const scopeText = block?.scope
      ? `${block.scope} (${block.normalized_district || district})`
      : district;

    const analysis =
      points.length > 0
        ? tb.yieldAnalysisSummary
            .replace("{count}", String(points.length))
            .replace("{scope}", scopeText)
            .replace("{latestYear}", String(latest?.year ?? "--"))
            .replace("{latestVal}", String(latest ? Math.round(latest.yield_kg_ha) : "--"))
            .replace("{ma5}", ma5 != null ? String(ma5) : "--")
            .replace("{trend}", trendStr)
        : block?.fallback_reason ||
          block?.detail ||
          tp.yieldNoData.replace("{district}", district).replace("{reason}", tp.noData);

    return {
      points,
      ma5,
      analysis,
    };
  }, [insights?.yield, windowFilter, district, tb, tp]);

  // View 4: MSP & Present Mandi (Single Line)
  const priceView = useMemo(() => {
    const block = insights?.price;
    const rawMsp = block?.msp_history ?? [];
    const filtered = windowFilter === "5y" ? rawMsp.slice(-5) : rawMsp;
    const mandi = block?.latest_mandi;

    const points: LinePoint[] = filtered.map((m) => ({
      key: `msp-${m.year}`,
      xLabel: m.year.slice(-5),
      fullLabel: `MSP ${m.year}`,
      value: Math.round(m.price),
      unit: "₹",
      note: block?.msp_verification || "TODO-VERIFY",
    }));

    if (mandi?.modal_price != null) {
      points.push({
        key: "mandi-now",
        xLabel: "Mandi",
        fullLabel: `${mandi.market || district} (${mandi.arrival_date || "Latest"})`,
        value: Math.round(mandi.modal_price),
        unit: "₹",
        note: mandi.market || district,
        inSeason: true,
      });
    }

    const mandiStr =
      mandi?.modal_price != null
        ? `₹${mandi.modal_price}/q (${mandi.market || district}, ${mandi.arrival_date || "--"})`
        : "--";

    const firstP = filtered[0]?.price ?? "--";
    const lastP = filtered[filtered.length - 1]?.price ?? "--";

    const analysis =
      filtered.length > 0
        ? tb.priceAnalysisSummary
            .replace("{first}", String(firstP))
            .replace("{last}", String(lastP))
            .replace("{count}", String(filtered.length))
            .replace("{mandi}", mandiStr)
        : block?.detail || tp.noData;

    return {
      points,
      mandi,
      verification: block?.msp_verification,
      analysis,
    };
  }, [insights?.price, windowFilter, district, tb, tp]);

  // Resolve active points & provenance per selected metric
  let activePoints: LinePoint[] = [];
  let activeUnit = "%";
  let activeAnalysis = "";
  let refValue: number | null = null;
  let refLabel: string | undefined;
  let defaultIdx = 0;
  let provenanceSource = "Crop Advisor Offline Agronomy Rules";
  let provenanceCached = false;
  let provenanceFetchedAt: string | null = null;
  let provenanceNote: string | undefined;
  let provenanceUnavailable = false;
  let tableHeaders: [string, string, string] = ["Month", "Value", "Note"];

  if (metric === "fit") {
    activePoints = fitView.points;
    activeUnit = "%";
    activeAnalysis = fitView.analysis;
    refValue = 70;
    refLabel = "70% Good fit";
    defaultIdx = fitView.defaultIdx;
    tableHeaders = ["Month", "Score", "Fit"];
  } else if (metric === "rainfall") {
    activePoints = rainView.points;
    activeUnit = "mm";
    activeAnalysis = rainView.analysis;
    refValue = rainView.refValue;
    refLabel = rainView.refLabel;
    defaultIdx = activePoints.length > 0 ? Math.min(activePoints.length - 1, 6) : 0;
    provenanceSource = "Open-Meteo 30-Year Rainfall Archive";
    provenanceCached = rainView.cached;
    provenanceNote = rainView.verification;
    provenanceUnavailable = activePoints.length === 0;
    tableHeaders = [monthFilter === "all" ? "Month" : tp.yearCol, "Rain", tp.statusCol];
  } else if (metric === "yield") {
    activePoints = yieldView.points;
    activeUnit = "kg/ha";
    activeAnalysis = yieldView.analysis;
    refValue = yieldView.ma5;
    refLabel = yieldView.ma5 != null ? `5y avg ${yieldView.ma5}` : undefined;
    defaultIdx = Math.max(0, activePoints.length - 1);
    provenanceSource = "Government Official APY Crop Yield Statistics";
    provenanceUnavailable = activePoints.length === 0;
    tableHeaders = [tp.yearCol, tp.valueCol, "Area"];
  } else {
    activePoints = priceView.points;
    activeUnit = "₹";
    activeAnalysis = priceView.analysis;
    defaultIdx = Math.max(0, activePoints.length - 1);
    provenanceSource = "Official Government MSP + Agmarknet Live Mandi";
    provenanceFetchedAt = priceView.mandi?.fetched_at || insights?.fetched_at || null;
    provenanceNote = priceView.verification;
    provenanceUnavailable = activePoints.length === 0;
    tableHeaders = [tp.yearCol, "Price", tp.statusCol];
  }

  const safeIdx =
    selectedIdx != null
      ? Math.max(0, Math.min(selectedIdx, Math.max(0, activePoints.length - 1)))
      : defaultIdx;
  const selPoint = activePoints[safeIdx];
  const seasonMonthNums = new Set(insights?.rain_history?.season_months ?? []);

  return (
    <article className="insight-chart-card dynamic-graph-card" data-testid="breakdown-graph-card">
      <header className="insight-chart-head">
        <strong>{tb.graphTitle}</strong>
        {activePoints.length > 0 && (
          <button
            aria-expanded={tableOpen}
            className="chart-table-btn"
            data-testid="graph-table-toggle"
            onClick={() => setTableOpen((v) => !v)}
            type="button"
          >
            {tableOpen ? tp.hideTable : tp.showTable}
          </button>
        )}
      </header>

      {/* Primary Metric Filter Pills */}
      <div aria-label={tb.metricLabel} className="graph-filter-row" role="group">
        {(["fit", "rainfall", "yield", "price"] as const).map((mId) => (
          <button
            aria-pressed={metric === mId}
            className={`graph-filter-chip ${metric === mId ? "is-active" : ""}`}
            data-graph-metric={mId}
            key={mId}
            onClick={() => switchMetric(mId)}
            type="button"
          >
            {tb.metrics[mId]}
          </button>
        ))}
      </div>

      {/* Month Filter Pills (Fit & Rainfall views) */}
      {(metric === "fit" || metric === "rainfall") && (
        <div className="graph-month-section">
          <span className="graph-filter-caption">{tb.monthFilterLabel}</span>
          <div
            aria-label={tb.monthFilterLabel}
            className="graph-month-row"
            data-testid="graph-month-filters"
            role="group"
          >
            <button
              aria-pressed={monthFilter === "all"}
              className={`graph-month-chip ${monthFilter === "all" ? "is-active" : ""}`}
              data-filter-month="all"
              onClick={() => {
                setMonthFilter("all");
                setSelectedIdx(null);
              }}
              type="button"
            >
              {tb.allMonths}
            </button>
            {monthsShort.map((mName, idx) => {
              const mNum = idx + 1;
              const isSeason = seasonMonthNums.has(mNum) || SEASON_FOR_MONTH[mNum] === baseSeason;
              const isSel = monthFilter === mNum;
              return (
                <button
                  aria-pressed={isSel}
                  className={`graph-month-chip ${isSel ? "is-active" : ""} ${isSeason ? "is-season" : ""}`}
                  data-filter-month={String(mNum)}
                  key={mNum}
                  onClick={() => {
                    setMonthFilter(mNum);
                    setSelectedIdx(metric === "fit" ? idx : null);
                  }}
                  type="button"
                >
                  {mName}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Contextual Entry Filters (Fit) or Year Window (Rainfall/Yield/Price) */}
      {metric === "fit" ? (
        <div
          aria-label={tb.entryFiltersTitle}
          className="graph-entry-filters"
          data-testid="graph-entry-filters"
        >
          <div className="entry-filter-group">
            <span>{t.ux.furrowFactors.rain}</span>
            <div className="entry-filter-pills">
              {(["low", "medium", "high"] as const).map((r) => (
                <button
                  aria-pressed={filterRain === r}
                  className={filterRain === r ? "is-active" : ""}
                  data-filter-rain={r}
                  key={r}
                  onClick={() => setFilterRain(r)}
                  type="button"
                >
                  {localizeOptionValue("rain", r, locale)}
                </button>
              ))}
            </div>
          </div>

          <div className="entry-filter-group">
            <span>{t.ux.furrowFactors.water}</span>
            <div className="entry-filter-pills">
              {(["rainfed", "borewell", "canal", "drip"] as const).map((w) => (
                <button
                  aria-pressed={filterWater === w}
                  className={filterWater === w ? "is-active" : ""}
                  data-filter-water={w}
                  key={w}
                  onClick={() => setFilterWater(w)}
                  type="button"
                >
                  {localizeOptionValue("water", w, locale)}
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : (
        <div aria-label={tb.periodLabel} className="graph-window-row" role="group">
          {(metric === "price" ? (["all", "5y"] as const) : (["all", "10y", "5y"] as const)).map(
            (wId) => (
              <button
                aria-pressed={windowFilter === wId}
                className={`graph-window-chip ${windowFilter === wId ? "is-active" : ""}`}
                data-graph-window={wId}
                key={wId}
                onClick={() => {
                  setWindowFilter(wId);
                  setSelectedIdx(null);
                }}
                type="button"
              >
                {tb.periods[wId]}
              </button>
            ),
          )}
          {metric === "rainfall" && presentRain7dMm != null && (
            <span className="soil-rating-chip">
              {tb.presentForecastChip.replace("{mm}", String(presentRain7dMm))}
            </span>
          )}
        </div>
      )}

      {/* Tapped point summary bar */}
      {selPoint && (
        <div className="chart-inspect-bar">
          <span>{tb.tapAnyPoint}</span>
          <strong>
            {selPoint.fullLabel}:{" "}
            {activeUnit === "₹"
              ? `₹${selPoint.value}/q`
              : `${selPoint.value}${activeUnit === "%" ? "%" : ` ${activeUnit}`}`}
            {selPoint.note ? ` · ${selPoint.note}` : ""}
          </strong>
        </div>
      )}

      {/* Unified Crisp Single-Line Chart */}
      {activePoints.length > 0 ? (
        <SingleLineChart
          ariaLabel={tb.metrics[metric]}
          onSelectPoint={(idx) => {
            setSelectedIdx(idx);
            if (
              metric === "fit" ||
              (metric === "rainfall" && monthFilter === "all" && activePoints.length === 12)
            ) {
              // Selecting a month directly on the Jan-Dec line highlights or focuses smoothly
              if (metric === "fit") setMonthFilter(idx + 1);
            }
          }}
          points={activePoints}
          refLabel={refLabel}
          refValue={refValue}
          selectedIndex={safeIdx}
          unit={activeUnit}
        />
      ) : (
        <p className="chart-empty-msg" data-testid="graph-empty-state">
          {activeAnalysis}
        </p>
      )}

      {/* Farmer Analysis & Explanation Box */}
      <div className="graph-analysis-box" data-testid="breakdown-graph-analysis">
        <strong>{tb.analysisHeading}</strong>
        <p>{activeAnalysis}</p>
      </div>

      {/* Expandable Exact Numbers Table */}
      {tableOpen && activePoints.length > 0 && (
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
              {activePoints.map((pt) => (
                <tr key={pt.key}>
                  <td>{pt.fullLabel}</td>
                  <td>
                    {activeUnit === "₹"
                      ? `₹${pt.value}/q`
                      : `${pt.value}${activeUnit === "%" ? "%" : ` ${activeUnit}`}`}
                  </td>
                  <td>{pt.note || "--"}</td>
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
