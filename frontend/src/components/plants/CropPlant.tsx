import { GROWTH_STAGE_ORDER, getPlantAccessibleName } from "../../engine/growthStages";
import { getCropVisual } from "./cropVisual";
import type { CropPlantProps } from "./types";

export function CropPlant({
  cropId,
  stage,
  day,
  size = "md",
  showRoots = false,
  soilType = "black",
  locale = "en",
  animateTransition = false,
  ariaLabel,
  className = "",
}: CropPlantProps) {
  const entry = getCropVisual(cropId);
  const stageIndex = Math.max(0, GROWTH_STAGE_ORDER.indexOf(stage));
  const resolvedAriaLabel = ariaLabel ?? getPlantAccessibleName(cropId, stage, day, locale);
  const PlantComponent = entry.Plant;

  return (
    <PlantComponent
      animateTransition={animateTransition}
      ariaLabel={resolvedAriaLabel}
      className={className}
      day={day}
      showRoots={showRoots}
      size={size}
      soilType={soilType}
      stage={stage}
      stageIndex={stageIndex}
    />
  );
}
