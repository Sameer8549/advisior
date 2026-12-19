import { Suspense, lazy, useEffect, useMemo, useRef, useState } from "react";
import { fetchInsights, type InsightsResponse } from "../../api/client";
import type { Season, SoilTest, SoilType } from "../../api/types";
import { useCachedQuery } from "../../api/useCachedQuery";
import type { FieldLocation, SoilCardValues } from "../../engine/advisor";
import { normalizeCropId } from "../../engine/growthStages";
import { I18N_COPY, type Locale } from "../../i18n";
import { ProvenanceChip } from "../ProvenanceChip";
import type { CrossSectionCameraHandle } from "./FieldCrossSection3D";
import { FieldCrossSection2D } from "./FieldCrossSection2D";
import {
  buildHorizonViewModels,
  buildTopsoilMeasuredCallouts,
  detectEnvironmentCapabilities,
  formatMetricPair,
  resolveFallbackReason,
  type OverlayMode,
} from "./soilProfileUtils";

const LazyFieldCrossSection3D = lazy(() => import("./FieldCrossSection3D"));

export function FieldCrossSection({
  locale,
  cropName,
  cropDisplayName,
  soilType,
  seasonEnum,
  location,
  soilTest,
  soilCard,
  dataSaver = false,
}: {
  locale: Locale;
  cropName: string;
  cropDisplayName: string;
  soilType: SoilType;
  seasonEnum: Season;
  location: FieldLocation;
  soilTest?: SoilTest | null;
  soilCard?: SoilCardValues | null;
  dataSaver?: boolean;
}) {
  const t = I18N_COPY[locale];
  const cs = t.crossSection;
  const cropId = normalizeCropId(cropName);
  const cameraRef = useRef<CrossSectionCameraHandle | null>(null);

  const [overlay, setOverlay] = useState<OverlayMode>("moisture");
  const [selectedLayerIdx, setSelectedLayerIdx] = useState(0);
  const [force2d, setForce2d] = useState(false);
  const [webglLost, setWebglLost] = useState(false);
  const [showTable, setShowTable] = useState(false);

  const [caps, setCaps] = useState(() => detectEnvironmentCapabilities(dataSaver));
  useEffect(() => {
    setCaps(detectEnvironmentCapabilities(dataSaver));
  }, [dataSaver]);

  const effectiveCaps = useMemo(
    () => ({
      ...caps,
      webglSupported: caps.webglSupported && !webglLost,
    }),
    [caps, webglLost],
  );
  const fallbackReason = resolveFallbackReason(effectiveCaps, force2d);
  const using2D = fallbackReason !== null;

  const soilTestForApi: SoilTest | null = useMemo(() => {
    if (soilTest) return soilTest;
    if (soilCard) {
      return { ph: soilCard.ph, n: soilCard.n, p: soilCard.p, k: soilCard.k };
    }
    return null;
  }, [soilTest, soilCard]);

  const insightsQueryKey = `insights-soil:${cropId}:${location.lat.toFixed(2)}:${location.lon.toFixed(2)}:${soilType}:${seasonEnum}:${soilTestForApi ? JSON.stringify(soilTestForApi) : "none"}:${locale}`;
  const { data, isLoading, error, fromCache, updatedAt, cacheAgeSeconds } =
    useCachedQuery<InsightsResponse>(
      insightsQueryKey,
      (signal) =>
        fetchInsights(
          {
            crop_id: cropId,
            lat: location.lat,
            lon: location.lon,
            state: location.state,
            district: location.district,
            season: seasonEnum,
            soil: soilType,
            ...(soilTestForApi ? { soil_test: soilTestForApi } : {}),
            locale,
          },
          signal,
        ),
      { staleTimeMs: 5 * 60 * 1000 },
    );

  const profile = data?.soil_profile ?? null;
  const { rows, totalDepthCm, rootDepth } = useMemo(
    () => buildHorizonViewModels(profile),
    [profile],
  );

  const activeLayer = rows[Math.min(selectedLayerIdx, Math.max(0, rows.length - 1))] ?? null;
  const topsoilCallouts = useMemo(
    () => buildTopsoilMeasuredCallouts(soilTest, soilCard, profile?.soil_test_summary),
    [soilTest, soilCard, profile?.soil_test_summary],
  );

  const typicalRootCm = rootDepth?.typical ?? 80;
  const canvasAriaLabel = cs.canvasAria
    .replace("{crop}", cropDisplayName)
    .replace("{soil}", profile?.order_label || soilType)
    .replace("{rootCm}", String(typicalRootCm));

  const overlayChips: Array<{ id: OverlayMode; label: string }> = [
    { id: "moisture", label: cs.overlays.moisture },
    { id: "temperature", label: cs.overlays.temperature },
    { id: "soilTest", label: cs.overlays.soilTest },
    { id: "roots", label: cs.overlays.roots },
  ];

  const hasOpenMeteoProv = Boolean(
    data?.provenance?.some((p) => p.id.includes("openmeteo") || p.licence.includes("CC BY 4.0")),
  );
  const liveMetricsSource = hasOpenMeteoProv
    ? "Open-Meteo Soil Forecast (CC BY 4.0) + ICAR NBSS&LUP"
    : "ICAR NBSS&LUP Soil Profiles";

  return (
    <section
      aria-label={cs.title}
      className="field-cross-section-card"
      data-testid="field-cross-section"
    >
      <header className="cross-section-head">
        <div>
          <strong>{cs.title}</strong>
          <span className="cross-section-submeta">
            {profile?.order_label || soilType} · {cs.typicalTag}
            {profile?.profile_verification ? ` (${profile.profile_verification})` : ""}
          </span>
        </div>
        <button
          aria-pressed={using2D}
          className="cross-section-mode-btn"
          data-testid="toggle-2d-3d"
          onClick={() => setForce2d((v) => !v)}
          type="button"
        >
          {using2D && effectiveCaps.webglSupported && fallbackReason === "manual"
            ? cs.controls.view3d
            : cs.controls.view2d}
        </button>
      </header>

      <p className="cross-section-honesty-caption" data-testid="cross-section-honesty-caption">
        {cs.honestyCaption}
      </p>

      {/* Real-data overlay toggle chips */}
      <div className="cross-overlay-chips" role="group" aria-label={cs.title}>
        {overlayChips.map((chip) => (
          <button
            aria-pressed={overlay === chip.id}
            className={`cross-overlay-chip ${overlay === chip.id ? "is-active" : ""}`}
            data-overlay-chip={chip.id}
            key={chip.id}
            onClick={() => setOverlay(chip.id)}
            type="button"
          >
            {chip.label}
          </button>
        ))}
      </div>

      {/* Overlay real-data callout bar (moisture / temperature / soil test measured vs global-map estimate) */}
      <div className="cross-overlay-hud" data-testid="cross-overlay-hud">
        {overlay === "soilTest" && (
          <div className="cross-hud-row" data-testid="topsoil-test-callout">
            <span
              className={`cross-badge ${topsoilCallouts.measured ? "badge-measured" : "badge-typical"}`}
            >
              {topsoilCallouts.measured
                ? t.ux.soilAutoDetect.measuredTopsoilBadge
                : profile?.soilgrids_depths?.length
                  ? t.ux.soilAutoDetect.disclaimer
                  : cs.typicalTag}
            </span>
            {topsoilCallouts.measured ? (
              <div className="cross-hud-pills">
                {topsoilCallouts.items.map((it) => (
                  <strong key={it.label}>
                    {it.label}: {it.value}
                  </strong>
                ))}
              </div>
            ) : profile?.soilgrids_depths?.[0] ? (
              <div className="cross-hud-pills">
                {profile.soilgrids_depths[0].properties?.phh2o?.mean != null && (
                  <strong>
                    pH {profile.soilgrids_depths[0].properties.phh2o.mean.toFixed(1)} (
                    {profile.soilgrids_depths[0].properties.phh2o.q05?.toFixed(1)}–
                    {profile.soilgrids_depths[0].properties.phh2o.q95?.toFixed(1)})
                  </strong>
                )}
                {profile.soilgrids_depths[0].properties?.soc?.mean != null && (
                  <strong>SOC {profile.soilgrids_depths[0].properties.soc.mean} g/kg</strong>
                )}
                {profile.soilgrids_depths[0].properties?.clay?.mean != null && (
                  <strong>Clay {profile.soilgrids_depths[0].properties.clay.mean}%</strong>
                )}
              </div>
            ) : (
              <strong>{cs.typicalNotMeasured}</strong>
            )}
          </div>
        )}

        {overlay === "moisture" && (
          <div className="cross-hud-row" data-testid="moisture-hud">
            <span
              className={`cross-badge ${profile?.moisture_layers?.length ? "badge-forecast" : "badge-unavailable"}`}
            >
              {profile?.moisture_layers?.length ? cs.forecastTag : cs.unavailableTag}
            </span>
            {profile?.moisture_layers?.length ? (
              <div className="cross-hud-pills">
                {profile.moisture_layers.map((m) => (
                  <small key={m.depth_cm}>
                    {m.depth_cm} cm: <b>{formatMetricPair(m, cs.unavailableTag)}</b>
                  </small>
                ))}
              </div>
            ) : (
              <small>{isLoading ? cs.loading : cs.unavailableTag}</small>
            )}
          </div>
        )}

        {overlay === "temperature" && (
          <div className="cross-hud-row" data-testid="temperature-hud">
            <span
              className={`cross-badge ${profile?.temperature_layers?.length ? "badge-forecast" : "badge-unavailable"}`}
            >
              {profile?.temperature_layers?.length ? cs.forecastTag : cs.unavailableTag}
            </span>
            {profile?.temperature_layers?.length ? (
              <div className="cross-hud-pills">
                {profile.temperature_layers.map((temp) => (
                  <small key={temp.depth_cm}>
                    {temp.depth_cm} cm: <b>{formatMetricPair(temp, cs.unavailableTag)}</b>
                  </small>
                ))}
              </div>
            ) : (
              <small>{isLoading ? cs.loading : cs.unavailableTag}</small>
            )}
          </div>
        )}

        {overlay === "roots" && (
          <div className="cross-hud-row" data-testid="roots-hud">
            <span className="cross-badge badge-typical">{cs.typicalTag}</span>
            <strong>
              {cropDisplayName}: ~{typicalRootCm} cm ({rootDepth?.min ?? "--"}–
              {rootDepth?.max ?? "--"} cm {rootDepth?.verification || "TODO-VERIFY"})
            </strong>
          </div>
        )}
      </div>

      {/* Viewport: Lazy Three.js Canvas OR Automatic 2D SVG Fallback (non-blocking skeleton while loading) */}
      <div className="cross-section-stage">
        {isLoading && !profile && (
          <div aria-live="polite" className="cross-section-skeleton" role="status">
            <span>{cs.loading}</span>
          </div>
        )}

        {using2D ? (
          <>
            <FieldCrossSection2D
              ariaLabel={canvasAriaLabel}
              cropId={cropId}
              onSelectLayer={setSelectedLayerIdx}
              overlay={overlay}
              profile={profile}
              rows={rows}
              selectedLayerIdx={selectedLayerIdx}
              showRoots
              soilType={soilType}
              totalDepthCm={totalDepthCm}
            />
            {fallbackReason && (
              <small className="cross-fallback-note" data-testid="cross-fallback-reason">
                {cs.fallbackReason[fallbackReason]}
              </small>
            )}
          </>
        ) : (
          <Suspense
            fallback={
              <div aria-live="polite" className="cross-section-skeleton" role="status">
                <span>{cs.loading}</span>
              </div>
            }
          >
            <LazyFieldCrossSection3D
              ariaLabel={canvasAriaLabel}
              cropId={cropId}
              measuredTopsoil={topsoilCallouts.measured}
              onSelectLayer={setSelectedLayerIdx}
              onWebglError={() => setWebglLost(true)}
              overlay={overlay}
              profile={profile}
              ref={cameraRef}
              rows={rows}
              selectedLayerIdx={selectedLayerIdx}
              showRoots
              soilType={soilType}
              totalDepthCm={totalDepthCm}
            />
          </Suspense>
        )}
      </div>

      {/* Accessible Button Alternatives for Every Camera Gesture + Layer Buttons */}
      <div className="cross-camera-controls">
        {!using2D && (
          <div className="cross-gesture-buttons" role="group" aria-label={cs.title}>
            <button
              aria-label={cs.controls.rotateLeft}
              onClick={() => cameraRef.current?.rotateBy(-0.28)}
              type="button"
            >
              ↺ {cs.controls.rotateLeft}
            </button>
            <button
              aria-label={cs.controls.rotateRight}
              onClick={() => cameraRef.current?.rotateBy(0.28)}
              type="button"
            >
              ↻ {cs.controls.rotateRight}
            </button>
            <button
              aria-label={cs.controls.tiltUp}
              onClick={() => cameraRef.current?.tiltBy(-0.14)}
              type="button"
            >
              ↑ {cs.controls.tiltUp}
            </button>
            <button
              aria-label={cs.controls.tiltDown}
              onClick={() => cameraRef.current?.tiltBy(0.14)}
              type="button"
            >
              ↓ {cs.controls.tiltDown}
            </button>
            <button
              aria-label={cs.controls.zoomIn}
              onClick={() => cameraRef.current?.zoomBy(0.85)}
              type="button"
            >
              + {cs.controls.zoomIn}
            </button>
            <button
              aria-label={cs.controls.zoomOut}
              onClick={() => cameraRef.current?.zoomBy(1.18)}
              type="button"
            >
              − {cs.controls.zoomOut}
            </button>
            <button
              aria-label={cs.controls.resetView}
              onClick={() => cameraRef.current?.resetView()}
              type="button"
            >
              ⟲ {cs.controls.resetView}
            </button>
          </div>
        )}

        <div className="cross-layer-buttons" role="group" aria-label={cs.table.horizon}>
          {rows.map((row) => (
            <button
              aria-pressed={selectedLayerIdx === row.index}
              className={`cross-layer-pill ${selectedLayerIdx === row.index ? "is-active" : ""}`}
              data-horizon-btn={row.horizon.horizon}
              key={`${row.horizon.horizon}-${row.index}`}
              onClick={() => setSelectedLayerIdx(row.index)}
              type="button"
            >
              {row.horizon.horizon} ({row.horizon.depth_cm} cm)
            </button>
          ))}
          <button
            aria-expanded={showTable}
            className="cross-table-toggle"
            data-testid="toggle-cross-table"
            onClick={() => setShowTable((prev) => !prev)}
            type="button"
          >
            {showTable ? cs.controls.hideTable : cs.controls.showTable}
          </button>
        </div>
      </div>

      {/* Selected Horizon Detail Panel */}
      {activeLayer && (
        <article
          aria-live="polite"
          className="cross-layer-detail-panel"
          data-testid="layer-detail-panel"
        >
          <header>
            <strong>
              {activeLayer.horizon.horizon} · {activeLayer.horizon.depth_cm} cm
            </strong>
            <span className="cross-badge badge-typical">{cs.typicalTag}</span>
          </header>
          <dl className="cross-layer-specs">
            <div>
              <dt>{cs.layerPanel.texture}</dt>
              <dd>{activeLayer.horizon.texture}</dd>
            </div>
            <div>
              <dt>{cs.layerPanel.drainage}</dt>
              <dd>{activeLayer.horizon.drainage}</dd>
            </div>
            <div>
              <dt>
                {cs.layerPanel.moisture} ({cs.forecastTag})
              </dt>
              <dd>{formatMetricPair(activeLayer.moisture, cs.unavailableTag)}</dd>
            </div>
            <div>
              <dt>
                {cs.layerPanel.temperature} ({cs.forecastTag})
              </dt>
              <dd>{formatMetricPair(activeLayer.temperature, cs.unavailableTag)}</dd>
            </div>
          </dl>
          <p className="cross-root-meaning">
            <strong>{cs.layerPanel.rootMeaning.replace("{crop}", cropDisplayName)}:</strong>{" "}
            {activeLayer.reachesRoot
              ? cs.layerPanel.rootZoneActive
                  .replace("{typical}", String(typicalRootCm))
                  .replace("{min}", String(rootDepth?.min ?? "--"))
                  .replace("{max}", String(rootDepth?.max ?? "--"))
              : cs.layerPanel.belowRootZone
                  .replace("{crop}", cropDisplayName)
                  .replace("{typical}", String(typicalRootCm))}
          </p>
        </article>
      )}

      {/* Accessible Data Table Alternative with 100% numeric parity */}
      {showTable && (
        <div className="cross-table-scroll" data-testid="cross-section-table-wrap">
          <table className="cross-section-table">
            <caption>{cs.table.caption}</caption>
            <thead>
              <tr>
                <th>{cs.table.horizon}</th>
                <th>{cs.table.depthCm}</th>
                <th>{cs.table.texture}</th>
                <th>{cs.table.moisture}</th>
                <th>{cs.table.temperature}</th>
                <th>{cs.table.status}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={`${row.horizon.horizon}-${row.index}`}>
                  <td>{row.horizon.horizon}</td>
                  <td>{row.horizon.depth_cm}</td>
                  <td>{row.horizon.texture}</td>
                  <td>{formatMetricPair(row.moisture, cs.unavailableTag)}</td>
                  <td>{formatMetricPair(row.temperature, cs.unavailableTag)}</td>
                  <td>
                    {cs.typicalTag} + {cs.forecastTag}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* SoilGrids 6-depth estimates (replaced cleanly by measured topsoil values when provided) */}
      {profile?.soilgrids_depths && profile.soilgrids_depths.length > 0 && (
        <div className="soil-depth-estimates-box" data-testid="soilgrids-depth-panel">
          <div className="soil-depth-head">
            <strong>{t.ux.soilAutoDetect.depthEstimatesTitle}</strong>
            <span className="soil-est-disclaimer">{t.ux.soilAutoDetect.disclaimer}</span>
          </div>
          <div className="cross-table-scroll">
            <table className="cross-section-table">
              <thead>
                <tr>
                  <th>{t.ux.soilAutoDetect.depthCol}</th>
                  <th>{t.ux.soilAutoDetect.phCol}</th>
                  <th>{t.ux.soilAutoDetect.socCol}</th>
                  <th>{t.ux.soilAutoDetect.claySandCol}</th>
                  <th>{t.ux.soilAutoDetect.sourceTypeCol}</th>
                </tr>
              </thead>
              <tbody>
                {profile.soilgrids_depths.map((d) => {
                  const ph = d.properties?.phh2o;
                  const soc = d.properties?.soc;
                  const clay = d.properties?.clay;
                  const sand = d.properties?.sand;
                  const hasMeasured = Boolean(ph?.measured || soc?.measured);
                  return (
                    <tr key={d.depth_cm}>
                      <td>{d.depth_cm}</td>
                      <td>
                        {ph?.mean != null
                          ? `${ph.mean.toFixed(1)}${!ph.measured && ph.q05 != null && ph.q95 != null ? ` (${ph.q05.toFixed(1)}–${ph.q95.toFixed(1)})` : ""}`
                          : "--"}
                      </td>
                      <td>{soc?.mean != null ? soc.mean.toFixed(1) : "--"}</td>
                      <td>
                        {clay?.mean != null && sand?.mean != null
                          ? `${Math.round(clay.mean)}% / ${Math.round(sand.mean)}%`
                          : "--"}
                      </td>
                      <td>
                        {hasMeasured
                          ? t.ux.soilAutoDetect.measuredTopsoilBadge
                          : t.ux.soilAutoDetect.disclaimer}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <ProvenanceChip
        cacheAgeSeconds={cacheAgeSeconds}
        cached={fromCache}
        fetchedAt={data?.fetched_at || updatedAt}
        locale={locale}
        note={profile?.profile_verification || "TODO-VERIFY"}
        source={liveMetricsSource}
        unavailable={Boolean(error && !profile)}
      />
    </section>
  );
}
