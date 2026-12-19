import { useEffect, useState } from "react";
import { fetchInsights, type InsightsResponse } from "../api/client";
import type { IncomeBand, IncomeHistoryBlock, Season, SoilTest, SoilType } from "../api/types";
import { useCachedQuery } from "../api/useCachedQuery";
import {
  type Answers,
  type FieldLocation,
  SOIL_UI_TO_ENUM,
  type UiCropResult,
} from "../engine/advisor";
import { normalizeCropId } from "../engine/growthStages";
import { I18N_COPY, type Locale } from "../i18n";
import { ProvenanceChip } from "./ProvenanceChip";

type AreaUnit = "acre" | "ha";

function formatInr(val: number): string {
  return `₹${val.toLocaleString("en-IN")}`;
}

function getUnavailableReasonText(block: IncomeHistoryBlock, locale: Locale): string {
  const ti = I18N_COPY[locale].ux.incomeHistory;
  if (block.reason === "price_basis_mismatch_rice_vs_paddy") return ti.unavailableRice;
  if (block.reason === "price_basis_mismatch_lint_vs_kapas") return ti.unavailableCotton;
  return ti.unavailableGeneric;
}

export function IncomeHistoryCard({
  block,
  locale,
  fetchedAt,
}: {
  block: IncomeHistoryBlock;
  locale: Locale;
  fetchedAt?: string;
}) {
  const t = I18N_COPY[locale];
  const ti = t.ux.incomeHistory;
  const [unit, setUnit] = useState<AreaUnit>("acre");
  const [showTable, setShowTable] = useState(false);

  const unitLabel = unit === "acre" ? ti.unitAcre : ti.unitHa;
  const band: IncomeBand | null =
    unit === "acre"
      ? (block.costs_included ? block.net_band_per_acre : block.gross_band_per_acre) ?? null
      : (block.costs_included ? block.net_band_per_ha : block.gross_band_per_ha) ?? null;

  const series = block.series ?? [];
  const hasRealCols = series.some((s) => s.real_gross_inr_per_acre != null);
  const maxForBar = band && band.max_inr > 0 ? band.max_inr : 1;

  return (
    <div className="income-history-card" data-testid="breakdown-income-history">
      <div className="income-card-head">
        <div>
          <strong>{ti.title}</strong>
          <small className="income-subtitle">
            {block.costs_included ? ti.subtitleAfterCosts : ti.subtitleBeforeCosts}
          </small>
        </div>
        <div aria-label={ti.title} className="income-unit-toggle" role="group">
          <button
            aria-pressed={unit === "acre"}
            data-testid="income-unit-acre"
            onClick={() => setUnit("acre")}
            type="button"
          >
            {ti.perAcre}
          </button>
          <button
            aria-pressed={unit === "ha"}
            data-testid="income-unit-ha"
            onClick={() => setUnit("ha")}
            type="button"
          >
            {ti.perHectare}
          </button>
        </div>
      </div>

      {block.verification === "TODO-VERIFY" && (
        <span className="income-review-pill">{t.ux.sourcesSheet.expertReviewPending}</span>
      )}

      {block.status !== "ok" && (
        <p className="income-empty-note" data-testid="income-unavailable-reason">
          {getUnavailableReasonText(block, locale)}
        </p>
      )}

      {block.status === "ok" && block.band_available && band && (
        <div className="income-band-wrap" data-testid="income-band-bar">
          <div className="income-band-meta">
            <span>
              {ti.seasonsUsed
                .replace("{n}", String(block.seasons_used ?? 0))
                .replace("{range}", block.year_range || "")}
            </span>
            <strong>
              {ti.constantRupees.replace("{year}", block.base_year_label || "")} · {unitLabel}
            </strong>
          </div>
          <div className="income-band-track">
            <div
              className="income-band-fill"
              style={{
                left: `${Math.max(0, Math.min(96, (band.min_inr / maxForBar) * 100))}%`,
                width: `${Math.max(4, Math.min(100, ((band.max_inr - band.min_inr) / maxForBar) * 100))}%`,
              }}
            />
            <span
              className="income-band-median-tick"
              style={{
                left: `${Math.max(1, Math.min(99, (band.median_inr / maxForBar) * 100))}%`,
              }}
              title={`${ti.medianLabel}: ${formatInr(band.median_inr)} ${unitLabel}`}
            />
          </div>
          <div className="income-band-values">
            <span>
              {ti.rangeLabel}: {formatInr(band.min_inr)} – {formatInr(band.max_inr)} {unitLabel}
            </span>
            <strong>
              {ti.medianLabel}: {formatInr(band.median_inr)} {unitLabel}
            </strong>
          </div>
        </div>
      )}

      {block.status === "ok" && !block.band_available && (
        <p className="income-empty-note" data-testid="income-no-band-note">
          {ti.tooFewSeasons.replace("{n}", String(block.seasons_used))}
        </p>
      )}

      {block.status === "ok" && (
        <div className="income-notices">
          <p className="income-costs-line" data-testid="income-costs-line">
            {block.costs_included
              ? ti.costAverageLine
                  .replace("{concept}", block.cost_concept || "")
                  .replace("{year}", String(block.cost_year ?? ""))
                  .replace("{value}", unitLabel)
              : ti.costsNotIncluded}
          </p>
          <p className="income-meta-line">{ti.fieldMayDiffer}</p>
          {block.latest_official_yield_year_label && (
            <p className="income-meta-line" data-testid="income-data-age-line">
              {ti.dataAgeLine.replace("{year}", block.latest_official_yield_year_label)}
            </p>
          )}
          {block.price_basis_note && <p className="income-meta-line">{block.price_basis_note}</p>}
        </div>
      )}

      {block.latest_reference_msp_price != null && block.latest_reference_msp_year && (
        <p className="income-today-msp" data-testid="income-today-msp-ref">
          {ti.todayMspRef
            .replace("{type}", block.latest_reference_msp_type || "MSP")
            .replace("{year}", block.latest_reference_msp_year)
            .replace("{price}", String(block.latest_reference_msp_price))}
        </p>
      )}

      {block.status === "ok" && series.length > 0 && (
        <div className="income-table-wrap">
          <button
            aria-expanded={showTable}
            className="income-table-toggle"
            data-testid="income-table-toggle"
            onClick={() => setShowTable((v) => !v)}
            type="button"
          >
            {showTable ? ti.hideTable : ti.showTable}
          </button>
          {showTable && (
            <div className="cross-table-scroll">
              <table className="cross-section-table" data-testid="income-data-table">
                <thead>
                  <tr>
                    <th>{ti.seasonCol}</th>
                    <th>{ti.yieldCol}</th>
                    <th>{ti.priceCol}</th>
                    <th>
                      {ti.nominalCol} ({unitLabel})
                    </th>
                    {hasRealCols && (
                      <th>{ti.realCol.replace("{year}", block.base_year_label || "")}</th>
                    )}
                  </tr>
                </thead>
                <tbody>
                  {series.map((row) => {
                    const nom =
                      unit === "acre"
                        ? row.nominal_gross_inr_per_acre
                        : row.nominal_gross_inr_per_ha;
                    const real =
                      unit === "acre" ? row.real_gross_inr_per_acre : row.real_gross_inr_per_ha;
                    return (
                      <tr key={row.season_label}>
                        <td>{row.season_label}</td>
                        <td>{row.yield_kg_ha}</td>
                        <td>{row.price_inr_per_q}</td>
                        <td>{formatInr(nom)}</td>
                        {hasRealCols && <td>{real != null ? formatInr(real) : "--"}</td>}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      <ProvenanceChip
        fetchedAt={fetchedAt}
        locale={locale}
        source={
          block.status === "ok"
            ? "DES APY × GoI MSP/SMP/FRP (WPI)"
            : "DES APY / GoI MSP"
        }
        unavailable={block.status !== "ok"}
      />
    </div>
  );
}

function CompareCropIncomeFetcher({
  crop,
  location,
  seasonEnum,
  soilEnum,
  soilTest,
  locale,
  preloaded,
  onLoaded,
}: {
  crop: UiCropResult;
  location: FieldLocation;
  seasonEnum: Season;
  soilEnum: SoilType;
  soilTest?: SoilTest | null;
  locale: Locale;
  preloaded?: IncomeHistoryBlock | null;
  onLoaded: (cropName: string, block: IncomeHistoryBlock | null, fetchedAt?: string) => void;
}) {
  const cropId = normalizeCropId(crop.name);
  const query = useCachedQuery<InsightsResponse>(
    preloaded !== undefined
      ? null
      : `insights-compare:${cropId}:${location.lat.toFixed(2)}:${location.lon.toFixed(2)}:${soilEnum}:${seasonEnum}:${locale}`,
    (signal) =>
      fetchInsights(
        {
          crop_id: cropId,
          lat: location.lat,
          lon: location.lon,
          state: location.state,
          district: location.district,
          season: seasonEnum,
          soil: soilEnum,
          ...(soilTest ? { soil_test: soilTest } : {}),
          locale,
        },
        signal,
      ),
    { staleTimeMs: 5 * 60 * 1000 },
  );

  const block = preloaded !== undefined ? preloaded : query.data?.income_history ?? null;
  const fetchedAt = query.data?.fetched_at;
  useEffect(() => {
    if (preloaded === undefined && !query.isLoading && query.data) {
      onLoaded(crop.name, block, fetchedAt);
    }
  }, [preloaded, query.isLoading, query.data, crop.name, block, fetchedAt, onLoaded]);
  return null;
}

export function CompareIncomeBars({
  crops,
  locale,
  location,
  answers,
  seasonEnum,
  soilTest,
  preloadedByCrop,
}: {
  crops: UiCropResult[];
  locale: Locale;
  location?: FieldLocation;
  answers?: Answers;
  seasonEnum?: Season;
  soilTest?: SoilTest | null;
  preloadedByCrop?: Record<string, IncomeHistoryBlock | null>;
}) {
  const t = I18N_COPY[locale];
  const ti = t.ux.incomeHistory;
  const top3 = crops.slice(0, 3);
  const [unit, setUnit] = useState<AreaUnit>("acre");
  const [showTable, setShowTable] = useState(false);
  const [loadedMap, setLoadedMap] = useState<
    Record<string, { block: IncomeHistoryBlock | null; fetchedAt?: string }>
  >({});

  const resolvedLoc: FieldLocation = location ?? {
    state: "Karnataka",
    district: "Bengaluru",
    lat: 12.9716,
    lon: 77.5946,
  };
  const soilEnum = (SOIL_UI_TO_ENUM[answers?.soil ?? "Black"] || "black") as SoilType;
  const resolvedSeason: Season = seasonEnum ?? "kharif";

  const handleLoaded = (cropName: string, block: IncomeHistoryBlock | null, fetchedAt?: string) => {
    setLoadedMap((prev) => {
      if (prev[cropName]?.block === block) return prev;
      return { ...prev, [cropName]: { block, fetchedAt } };
    });
  };

  const rows = top3.map((crop) => {
    const block =
      preloadedByCrop !== undefined
        ? preloadedByCrop[crop.name] ?? null
        : loadedMap[crop.name]?.block ?? null;
    const band =
      block && block.status === "ok" && block.band_available
        ? unit === "acre"
          ? block.gross_band_per_acre
          : block.gross_band_per_ha
        : null;
    return { crop, block, band };
  });

  // Strict single shared scale across all 3 crops (zero per-crop autoscaling!)
  const globalMax = Math.max(1, ...rows.map((r) => r.band?.max_inr ?? 0));
  const anyBand = rows.some((r) => r.band != null);
  const baseYearLabel = rows.find((r) => r.block?.base_year_label)?.block?.base_year_label ?? "";
  const unitLabel = unit === "acre" ? ti.unitAcre : ti.unitHa;

  return (
    <div className="compare-income-section" data-testid="compare-income-section">
      {top3.map((crop) => (
        <CompareCropIncomeFetcher
          crop={crop}
          key={crop.name}
          locale={locale}
          location={resolvedLoc}
          onLoaded={handleLoaded}
          preloaded={preloadedByCrop ? preloadedByCrop[crop.name] ?? null : undefined}
          seasonEnum={resolvedSeason}
          soilEnum={soilEnum}
          soilTest={soilTest}
        />
      ))}

      <div className="income-card-head">
        <div>
          <strong>{ti.compareTitle}</strong>
          <small className="income-subtitle">
            {ti.subtitleBeforeCosts}
            {baseYearLabel ? ` · ${ti.constantRupees.replace("{year}", baseYearLabel)}` : ""}
          </small>
        </div>
        <div className="income-unit-toggle" role="group">
          <button
            aria-pressed={unit === "acre"}
            data-testid="compare-income-unit-acre"
            onClick={() => setUnit("acre")}
            type="button"
          >
            {ti.perAcre}
          </button>
          <button
            aria-pressed={unit === "ha"}
            data-testid="compare-income-unit-ha"
            onClick={() => setUnit("ha")}
            type="button"
          >
            {ti.perHectare}
          </button>
        </div>
      </div>

      <span className="income-review-pill">{t.ux.sourcesSheet.expertReviewPending}</span>

      <div className="compare-income-bars" data-shared-max={globalMax}>
        {rows.map(({ crop, block, band }) => {
          const displayName = crop.local[locale] || crop.name;
          if (!block) {
            return (
              <div className="compare-income-row" key={crop.name}>
                <strong>{displayName}</strong>
                <small>{ti.loadingCompare}</small>
              </div>
            );
          }
          if (!band) {
            return (
              <div className="compare-income-row" key={crop.name}>
                <strong>{displayName}</strong>
                <small>
                  {block.status === "ok"
                    ? ti.tooFewSeasons.replace("{n}", String(block.seasons_used))
                    : getUnavailableReasonText(block, locale)}
                </small>
              </div>
            );
          }
          const leftPct = (band.min_inr / globalMax) * 100;
          const widthPct = Math.max(3, ((band.max_inr - band.min_inr) / globalMax) * 100);
          const medPct = (band.median_inr / globalMax) * 100;
          return (
            <div className="compare-income-row" data-crop={crop.name} key={crop.name}>
              <div className="compare-income-row-head">
                <strong>{displayName}</strong>
                <span>
                  {formatInr(band.median_inr)} {unitLabel} ({ti.medianLabel})
                </span>
              </div>
              <div className="income-band-track">
                <div
                  className="income-band-fill"
                  data-bar-width-pct={widthPct.toFixed(1)}
                  style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                />
                <span className="income-band-median-tick" style={{ left: `${medPct}%` }} />
              </div>
              <small>
                {formatInr(band.min_inr)} – {formatInr(band.max_inr)} {unitLabel} · n=
                {block.seasons_used}
              </small>
            </div>
          );
        })}
      </div>

      {anyBand && (
        <div className="compare-income-scale-axis">
          <span>₹0</span>
          <span>
            {formatInr(globalMax)} {unitLabel}
          </span>
        </div>
      )}

      <p className="income-costs-line">{ti.costsNotIncluded}</p>
      <p className="income-meta-line">{ti.fieldMayDiffer}</p>

      <div className="income-table-wrap">
        <button
          aria-expanded={showTable}
          className="income-table-toggle"
          data-testid="compare-income-table-toggle"
          onClick={() => setShowTable((v) => !v)}
          type="button"
        >
          {showTable ? ti.hideTable : ti.showTable}
        </button>
        {showTable && (
          <div className="cross-table-scroll">
            <table className="cross-section-table" data-testid="compare-income-table">
              <thead>
                <tr>
                  <th>Crop</th>
                  <th>n</th>
                  <th>Min ({unitLabel})</th>
                  <th>
                    {ti.medianLabel} ({unitLabel})
                  </th>
                  <th>Max ({unitLabel})</th>
                </tr>
              </thead>
              <tbody>
                {rows.map(({ crop, block, band }) => (
                  <tr key={crop.name}>
                    <td>{crop.local[locale] || crop.name}</td>
                    <td>{block?.seasons_used ?? 0}</td>
                    <td>{band ? formatInr(band.raw_min_inr) : "--"}</td>
                    <td>{band ? formatInr(band.raw_median_inr) : "--"}</td>
                    <td>{band ? formatInr(band.raw_max_inr) : "--"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ProvenanceChip
        locale={locale}
        source="DES APY × GoI MSP/SMP/FRP (WPI)"
        unavailable={!anyBand}
      />
    </div>
  );
}
