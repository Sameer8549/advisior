import { lazy, Suspense, useEffect, useState } from "react";
import { API_BASE } from "../../api/client";
import { I18N_COPY, type Locale } from "../../i18n";
import type { SavedField } from "../../engine/advisor";
import { BottomSheet } from "../BottomSheet";
import { PrimaryButton } from "../Chrome";
import { NdviTimelineChart, type NdviApiResponse } from "./NdviTimelineChart";
import {
  buildPolygonFromPoints,
  clearPlotPolygonLocal,
  haToAcres,
  loadPlotPolygonLocal,
  MAX_PLOT_AREA_HA,
  savePlotPolygonLocal,
  validateDraftPoints,
  type LngLat,
} from "./plotPolygonStorage";

const LazyFieldPlotMap = lazy(() => import("./FieldPlotMap"));

export function SatelliteNdviSheet({
  locale,
  field,
  onClose,
}: {
  locale: Locale;
  field: SavedField;
  onClose: () => void;
}) {
  const t = I18N_COPY[locale].ux.satelliteNdvi;
  const [points, setPoints] = useState<LngLat[]>([]);
  const [seasons, setSeasons] = useState<1 | 2 | 3>(2);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ndviData, setNdviData] = useState<NdviApiResponse | null>(null);

  const fieldKey = String(field.id);

  useEffect(() => {
    const saved = loadPlotPolygonLocal(fieldKey);
    if (saved?.polygon?.coordinates?.[0]?.length) {
      const ring = saved.polygon.coordinates[0];
      // Drop duplicate closing point for editing
      const draft = ring.length > 3 ? ring.slice(0, ring.length - 1) : ring;
      setPoints(draft);
    }
  }, [fieldKey]);

  const check = validateDraftPoints(points, MAX_PLOT_AREA_HA);

  const handleAddPoint = (pt: LngLat) => {
    setError(null);
    setPoints((prev) => (prev.length >= 49 ? prev : [...prev, pt]));
  };

  const handleUndo = () => {
    setError(null);
    setPoints((prev) => prev.slice(0, -1));
  };

  const handleClear = () => {
    setError(null);
    setNdviData(null);
    setPoints([]);
    clearPlotPolygonLocal(fieldKey);
  };

  const handleFetch = async () => {
    if (!check.ok) return;
    const poly = buildPolygonFromPoints(points);
    if (!poly) return;
    savePlotPolygonLocal(fieldKey, points);
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch(`${API_BASE}/v1/field/ndvi`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ polygon: poly, seasons }),
      });
      if (!resp.ok) {
        const body = await resp.json().catch(() => ({}));
        setError(body?.detail || t.unavailable);
        setNdviData(null);
        return;
      }
      const data = (await resp.json()) as NdviApiResponse;
      setNdviData(data);
    } catch {
      setError(t.unavailable);
    } finally {
      setLoading(false);
    }
  };

  return (
    <BottomSheet
      icon="field"
      locale={locale}
      onClose={onClose}
      sheetClass="ndvi-sheet"
      title={`${t.title} · ${field.name}`}
    >
      <p className="ndvi-privacy-note">{t.deviceOnlyNote}</p>
      <p className="ndvi-honesty-banner">{t.satelliteLabel}</p>

      <Suspense
        fallback={
          <div aria-busy="true" className="plot-map-skeleton">
            {t.mapLoading}
          </div>
        }
      >
        <LazyFieldPlotMap ariaLabel={t.mapAria} onAddPoint={handleAddPoint} points={points} />
      </Suspense>

      <div className="plot-map-controls">
        <span className="plot-area-readout">
          {points.length < 3
            ? t.tapCornersHint
            : `${check.areaHa.toFixed(2)} ha (${haToAcres(check.areaHa).toFixed(2)} ac)`}
        </span>
        <div className="plot-map-btns">
          <button
            className="filter-chip"
            disabled={points.length === 0}
            onClick={handleUndo}
            type="button"
          >
            {t.undo}
          </button>
          <button
            className="filter-chip"
            disabled={points.length === 0}
            onClick={handleClear}
            type="button"
          >
            {t.clear}
          </button>
        </div>
      </div>

      {check.reason === "too_large" && (
        <p className="ndvi-error" role="alert">
          {t.areaLimitExceeded.replace("{max}", String(MAX_PLOT_AREA_HA))}
        </p>
      )}
      {check.reason === "too_small" && (
        <p className="ndvi-error" role="alert">
          {t.areaTooSmall}
        </p>
      )}

      <div className="ndvi-season-row" role="group" aria-label={t.seasonsLabel}>
        {([1, 2, 3] as const).map((n) => (
          <button
            aria-pressed={seasons === n}
            className="voice-chip"
            key={n}
            onClick={() => setSeasons(n)}
            type="button"
          >
            {t.seasonOption.replace("{n}", String(n))}
          </button>
        ))}
      </div>

      <PrimaryButton disabled={!check.ok || loading} icon="sprout" onClick={() => void handleFetch()}>
        {loading ? t.loading : t.checkNdvi}
      </PrimaryButton>

      {error && (
        <p className="ndvi-error" role="alert">
          {error}
        </p>
      )}

      {ndviData && (
        <NdviTimelineChart data={ndviData} locale={locale} sowingDate={field.sowingDate} />
      )}
    </BottomSheet>
  );
}
