import { PLANT_GROUND_Y, PlantSvgShell } from "./PlantSvgShell";
import type { CropStageRenderProps } from "./types";

/** Maize (Zea mays): sturdy stalk with broad leaves, terminal male tassel & silk cob. */
export function MaizePlant({
  stageIndex,
  showRoots,
  soilType,
  animateTransition,
  ariaLabel,
  size,
  className,
}: CropStageRenderProps) {
  const cobGold = stageIndex === 4 ? "var(--marigold)" : "#f3dc6b";
  const leafFill = stageIndex === 4 ? "#c7cf3c" : "var(--lime)";

  const roots = (
    <g className="plant-roots">
      <path
        d="M120 222v68M120 222c-16 12-30 34-36 58M120 222c16 12 30 34 36 58M112 222c-26 10-46 22-56 38M128 222c26 10 46 22 56 38"
        fill="none"
        stroke="var(--ink)"
        strokeLinecap="round"
        strokeWidth="6.5"
      />
      <path
        d="M120 222v68M120 222c-16 12-30 34-36 58M120 222c16 12 30 34 36 58M112 222c-26 10-46 22-56 38M128 222c26 10 46 22 56 38"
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
      cropId="maize"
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
            strokeWidth="7"
          />
          <path
            d={`M117 ${PLANT_GROUND_Y - 18}c-18-2-28-14-26-28 16 0 26 10 26 28Z`}
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d={`M123 ${PLANT_GROUND_Y - 26}c18-2 28-14 26-28-16 0-26 10-26 28Z`}
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
        </g>
      ) : (
        <g>
          {/* Brace roots just above soil */}
          <path
            d={`M114 ${PLANT_GROUND_Y - 14}l-14 14M126 ${PLANT_GROUND_Y - 14}l14 14`}
            fill="none"
            stroke="var(--ink)"
            strokeLinecap="round"
            strokeWidth="4.5"
          />
          {/* Broad maize stalk */}
          <rect
            fill="var(--paddy)"
            height={stageIndex >= 2 ? 170 : 136}
            rx="5"
            stroke="var(--ink)"
            strokeWidth="3.8"
            width="12"
            x="114"
            y={stageIndex >= 2 ? 52 : 86}
          />
          {/* Broad undulating maize leaves */}
          <path
            d="M114 190c-38-2-64-18-76-46 32-10 60 8 76 34Z"
            fill={leafFill}
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M126 168c40-2 66-18 76-48-34-10-62 8-76 36Z"
            fill={leafFill}
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M114 134c-38-4-62-24-70-50 32-8 58 10 70 38Z"
            fill={leafFill}
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M126 108c36-6 58-24 64-48-30-6-52 10-64 36Z"
            fill={leafFill}
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />

          {/* Terminal male tassel */}
          {stageIndex >= 2 && (
            <g stroke="var(--ink)" strokeLinecap="round" strokeWidth="3.8">
              <path d="M120 52V18" stroke={stageIndex === 4 ? "var(--earth)" : "var(--marigold)"} />
              <path
                d="M120 34 94 20M120 26 98 14M120 34l26-14M120 26l22-12"
                fill="none"
                stroke="var(--ink)"
              />
              <path
                d="M120 34 94 20M120 26 98 14M120 34l26-14M120 26l22-12"
                fill="none"
                stroke="var(--marigold)"
                strokeWidth="2"
              />
            </g>
          )}

          {/* Cob with husk and silk at stage >= flowering */}
          {stageIndex >= 2 && (
            <g transform="translate(126, 128) rotate(22)">
              {stageIndex >= 3 ? (
                <>
                  <rect
                    fill={cobGold}
                    height="46"
                    rx="11"
                    stroke="var(--ink)"
                    strokeWidth="3.5"
                    width="22"
                    x="0"
                    y="0"
                  />
                  {/* Kernel cross-grid */}
                  <path d="M7 10v28M14 10v28M4 18h14M4 28h14" stroke="var(--ink)" strokeWidth="2" />
                  {/* Outer open husk leaf */}
                  <path
                    d="M-2 18c-8 14-4 28 13 30 17-2 21-16 13-30-4 14-22 14-26 0Z"
                    fill="var(--paddy)"
                    stroke="var(--ink)"
                    strokeLinejoin="round"
                    strokeWidth="3"
                  />
                </>
              ) : (
                <path
                  d="M2 36c-5-16 0-30 9-34 9 4 14 18 9 34Z"
                  fill="var(--paddy)"
                  stroke="var(--ink)"
                  strokeWidth="3.2"
                />
              )}
              {/* Golden/bronze corn silk */}
              <path
                d="M8 2c-4-12-10-16-14-14M11 1c0-13 2-18 6-18M15 2c5-10 11-12 15-8"
                fill="none"
                stroke="var(--bougainvillea)"
                strokeLinecap="round"
                strokeWidth="2.8"
              />
            </g>
          )}
        </g>
      )}
    </PlantSvgShell>
  );
}

export function MaizeIcon({ size = 20, className = "" }: { size?: number; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      height={size}
      viewBox="0 0 24 24"
      width={size}
    >
      <path d="M12 3v3M9 4l3 2 3-2" stroke="currentColor" strokeLinecap="round" strokeWidth="2" />
      <rect x="8.5" y="7" width="7" height="12" rx="3.5" stroke="currentColor" strokeWidth="2.2" />
      <path d="M9 12h6M12 8v10" stroke="currentColor" strokeWidth="1.6" />
      <path
        d="M7 13c0 5 2 8 5 8s5-3 5-8"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="2.2"
      />
    </svg>
  );
}
