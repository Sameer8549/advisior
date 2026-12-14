import type { ReactNode } from "react";
import type { SoilType } from "../../api/types";
import type { PlantSize } from "./types";

export const PLANT_GROUND_Y = 222;

const SOIL_FILL_BY_TYPE: Record<SoilType, string> = {
  black: "var(--soil-black)",
  red: "var(--soil-red)",
  alluvial: "var(--soil-alluvial)",
  sandy: "var(--soil-sandy)",
  laterite: "var(--soil-laterite)",
  clay: "var(--soil-clay)",
};

export const SIZE_DIMENSIONS: Record<PlantSize, { width: number; height: number }> = {
  sm: { width: 84, height: 96 },
  md: { width: 156, height: 178 },
  lg: { width: 220, height: 252 },
};

export function PlantSvgShell({
  cropId,
  stageIndex,
  size,
  showRoots,
  soilType,
  animateTransition,
  ariaLabel,
  className = "",
  undergroundShallow = false,
  roots,
  children,
}: {
  cropId: string;
  stageIndex: number;
  size: PlantSize;
  showRoots: boolean;
  soilType: SoilType;
  animateTransition: boolean;
  ariaLabel: string;
  className?: string;
  undergroundShallow?: boolean;
  roots: ReactNode;
  children: ReactNode;
}) {
  const showSoilCutaway = showRoots || undergroundShallow;
  const viewBox = showRoots ? "0 0 240 308" : undergroundShallow ? "0 0 240 272" : "0 0 240 244";
  const soilFill = SOIL_FILL_BY_TYPE[soilType] || "var(--soil-black)";

  return (
    <svg
      aria-label={ariaLabel}
      className={`folk-plant-svg plant-${cropId} stage-idx-${stageIndex} size-${size} ${
        showRoots ? "has-roots" : ""
      } ${animateTransition ? "is-scrubbed" : ""} ${className}`.trim()}
      data-crop={cropId}
      data-size={size}
      data-stage-index={stageIndex}
      role="img"
      viewBox={viewBox}
    >
      {showSoilCutaway && (
        <g className="plant-soil-cutaway">
          <rect
            fill={soilFill}
            height={showRoots ? 78 : 42}
            rx="12"
            stroke="var(--ink)"
            strokeWidth="4"
            width="212"
            x="14"
            y={PLANT_GROUND_Y}
          />
          <path
            d="M28 240h18M82 246h24M148 238h32M190 250h22"
            opacity="0.32"
            stroke="var(--mist)"
            strokeLinecap="round"
            strokeWidth="3"
          />
          {showRoots && (
            <path
              d="M36 270h26M118 282h34M176 268h20"
              opacity="0.28"
              stroke="var(--mist)"
              strokeLinecap="round"
              strokeWidth="3"
            />
          )}
          {roots}
        </g>
      )}
      {!showSoilCutaway && (
        <path
          className="plant-ground-stroke"
          d={`M38 ${PLANT_GROUND_Y}h164`}
          fill="none"
          stroke="var(--ink)"
          strokeLinecap="round"
          strokeWidth="5"
        />
      )}
      <g className="plant-shoot-group">{children}</g>
    </svg>
  );
}
