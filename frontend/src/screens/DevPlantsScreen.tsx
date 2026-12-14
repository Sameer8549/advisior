import { useState } from "react";
import type { SoilType } from "../api/types";
import cropsData from "../data/crops.json";
import type { Locale } from "../i18n";
import { getCropGrowthMeta, getLocalizedStageLabel, normalizeCropId } from "../engine/growthStages";
import { CropIcon } from "../components/plants/CropIcon";
import { CropPlant } from "../components/plants/CropPlant";
import { SIZE_DIMENSIONS } from "../components/plants/PlantSvgShell";
import type { CropId, PlantSize } from "../components/plants/types";

const SIZES: readonly PlantSize[] = ["sm", "md", "lg"] as const;
const SOILS: readonly SoilType[] = [
  "black",
  "red",
  "alluvial",
  "sandy",
  "laterite",
  "clay",
] as const;

export function DevPlantsScreen({
  locale = "en",
  onBack,
}: {
  locale?: Locale;
  onBack?: () => void;
}) {
  const [soilType, setSoilType] = useState<SoilType>("red");
  const [showRoots, setShowRoots] = useState(false);

  return (
    <section className="dev-plants-screen screen" data-testid="dev-plants-screen">
      <header className="dev-plants-header">
        <div>
          <span className="dev-plants-badge">DEV ONLY · /dev/plants</span>
          <h1 tabIndex={-1}>Botanical Folk-Print Crops Showcase</h1>
          <p>
            8 crops × 5 growth stages × 3 sizes (sm, md, lg) + soil root cutaway. Stage day splits
            marked TODO-VERIFY (ICAR/TNAU).
          </p>
        </div>
        <div className="dev-plants-controls">
          <label className="dev-soil-select">
            <span>Soil block</span>
            <select
              aria-label="Soil block type"
              onChange={(ev) => setSoilType(ev.target.value as SoilType)}
              value={soilType}
            >
              {SOILS.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <button
            aria-pressed={showRoots}
            className="dev-roots-toggle"
            onClick={() => setShowRoots((prev) => !prev)}
            type="button"
          >
            {showRoots ? "Hide deep roots" : "Show deep roots"}
          </button>
          {onBack && (
            <button className="dev-back-btn" onClick={onBack} type="button">
              Exit dev route
            </button>
          )}
        </div>
      </header>

      <div className="dev-crops-list">
        {cropsData.crops.map((cropRaw) => {
          const cropId: CropId = normalizeCropId(cropRaw.id);
          const meta = getCropGrowthMeta(cropId);
          const midFloweringDay = Math.floor(
            ((meta.stages.find((s) => s.id === "flowering")?.start_day ?? 50) +
              (meta.stages.find((s) => s.id === "flowering")?.end_day ?? 80)) /
              2,
          );

          return (
            <article
              className={`dev-crop-card ${cropRaw.tone}`}
              data-crop-card={cropId}
              key={cropId}
            >
              <header className="dev-crop-card-head">
                <div className="dev-crop-title-row">
                  <span className="dev-crop-icon-chip">
                    <CropIcon cropId={cropId} size={22} />
                  </span>
                  <div>
                    <h2>
                      {cropRaw.name} ({cropRaw.names.en})
                    </h2>
                    <small>
                      ID: {cropId} · Duration: {cropRaw.duration_days.display} ·{" "}
                      {cropRaw.growth_stages.verification}
                    </small>
                  </div>
                </div>
                <div className="dev-crop-root-preview">
                  <CropPlant
                    cropId={cropId}
                    day={midFloweringDay}
                    locale={locale}
                    showRoots
                    size="sm"
                    soilType={soilType}
                    stage="flowering"
                  />
                  <span>Roots ({soilType})</span>
                </div>
              </header>

              <div className="dev-stages-grid">
                {meta.stages.map((span) => {
                  const sampleDay = Math.floor((span.start_day + span.end_day) / 2);
                  const stageLabel = getLocalizedStageLabel(cropId, span.id, locale);
                  return (
                    <div
                      className="dev-stage-column"
                      data-crop-stage={`${cropId}-${span.id}`}
                      key={span.id}
                    >
                      <div className="dev-stage-meta">
                        <strong>{stageLabel}</strong>
                        <span>
                          Day {sampleDay} ({span.start_day}–{span.end_day}d)
                        </span>
                      </div>
                      <div className="dev-sizes-row">
                        {SIZES.map((sz) => {
                          const dims = SIZE_DIMENSIONS[sz];
                          return (
                            <div
                              className={`dev-size-slot size-slot-${sz}`}
                              data-size-slot={`${cropId}-${span.id}-${sz}`}
                              key={sz}
                            >
                              <div
                                className="dev-plant-frame"
                                style={{ width: dims.width, height: dims.height }}
                              >
                                <CropPlant
                                  cropId={cropId}
                                  day={sampleDay}
                                  locale={locale}
                                  showRoots={showRoots}
                                  size={sz}
                                  soilType={soilType}
                                  stage={span.id}
                                />
                              </div>
                              <small>
                                {sz.toUpperCase()} ({dims.width}×{dims.height})
                              </small>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  );
                })}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
