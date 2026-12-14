import { PLANT_GROUND_Y, PlantSvgShell } from "./PlantSvgShell";
import type { CropStageRenderProps } from "./types";

/** Jowar / Sorghum (Sorghum bicolor): stout cane stem with broad leaves and erect compact panicle. */
export function JowarPlant({
  stageIndex,
  showRoots,
  soilType,
  animateTransition,
  ariaLabel,
  size,
  className,
}: CropStageRenderProps) {
  const headFill =
    stageIndex === 4 ? "var(--marigold)" : stageIndex === 3 ? "#e5c34a" : "var(--lime)";

  const roots = (
    <g className="plant-roots">
      <path
        d="M120 222v70M120 222c-18 18-32 42-40 62M120 222c18 18 32 42 40 62M120 236c-28 8-50 22-62 40M120 236c28 8 50 22 62 40"
        fill="none"
        stroke="var(--ink)"
        strokeLinecap="round"
        strokeWidth="6.5"
      />
      <path
        d="M120 222v70M120 222c-18 18-32 42-40 62M120 222c18 18 32 42 40 62M120 236c-28 8-50 22-62 40M120 236c28 8 50 22 62 40"
        fill="none"
        stroke="var(--mist)"
        strokeLinecap="round"
        strokeWidth="3"
      />
    </g>
  );

  return (
    <PlantSvgShell
      animateTransition={animateTransition}
      ariaLabel={ariaLabel}
      className={className}
      cropId="jowar"
      roots={roots}
      showRoots={showRoots}
      size={size}
      soilType={soilType}
      stageIndex={stageIndex}
    >
      {stageIndex === 0 ? (
        <g>
          <path
            d={`M120 ${PLANT_GROUND_Y}v-34`}
            stroke="var(--ink)"
            strokeLinecap="round"
            strokeWidth="6"
          />
          <path
            d={`M118 ${PLANT_GROUND_Y - 16}c-16-4-22-18-16-32 14 4 20 16 16 32Z`}
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d={`M122 ${PLANT_GROUND_Y - 24}c16-4 22-18 16-32-14 4-20 16-16 32Z`}
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
        </g>
      ) : (
        <g>
          {/* Erect stout sorghum cane */}
          <rect
            fill="var(--paddy)"
            height={stageIndex >= 2 ? 142 : 120}
            rx="4"
            stroke="var(--ink)"
            strokeWidth="3.5"
            width="10"
            x="115"
            y={stageIndex >= 2 ? 80 : 102}
          />
          {/* Broad waxy alternate leaves */}
          <path
            d="M115 192c-34 0-58-16-66-46 28-4 54 12 66 46Z"
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M125 170c36 0 60-16 68-46-28-4-56 12-68 46Z"
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M115 142c-34-2-56-20-62-48 28-2 52 14 62 48Z"
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M125 118c34-4 54-20 58-46-26 0-48 14-58 46Z"
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />

          {/* Compact erect Jowar grain panicle / head */}
          {stageIndex >= 2 && (
            <g>
              <path
                d="M120 16c-28 10-30 50 0 68 30-18 28-58 0-68Z"
                fill={headFill}
                stroke="var(--ink)"
                strokeLinejoin="round"
                strokeWidth="4"
              />
              {/* Tight grain clusters inside compact panicle */}
              {[
                [120, 30],
                [110, 42],
                [130, 42],
                [120, 48],
                [108, 56],
                [132, 56],
                [120, 62],
              ].map(([cx, cy], idx) => (
                <circle
                  cx={cx}
                  cy={cy}
                  fill={stageIndex >= 3 ? "var(--earth)" : "var(--mist)"}
                  key={idx}
                  r="4.2"
                  stroke="var(--ink)"
                  strokeWidth="2.2"
                />
              ))}
            </g>
          )}
        </g>
      )}
    </PlantSvgShell>
  );
}

export function JowarIcon({ size = 20, className = "" }: { size?: number; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      height={size}
      viewBox="0 0 24 24"
      width={size}
    >
      <path d="M12 22v-9" stroke="currentColor" strokeLinecap="round" strokeWidth="2.4" />
      <path
        d="M12 2.5c-5.2 2-5.5 8.5 0 11.2 5.5-2.7 5.2-9.2 0-11.2Z"
        fill="currentColor"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      <path d="M11 19c-3.5 0-5.5-2-6-4.5 2.8 0 5 1.5 6 4.5Z" fill="currentColor" />
    </svg>
  );
}
