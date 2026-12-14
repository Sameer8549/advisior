import { PLANT_GROUND_Y, PlantSvgShell } from "./PlantSvgShell";
import type { CropStageRenderProps } from "./types";

/** Rice (Oryza sativa): slender arching grass leaves, tillers & drooping beaded grain panicle. */
export function RicePlant({
  stageIndex,
  showRoots,
  soilType,
  animateTransition,
  ariaLabel,
  size,
  className,
}: CropStageRenderProps) {
  const matureGrain = stageIndex === 4;
  const grainFill = matureGrain ? "var(--marigold)" : "var(--lime)";
  const foliageFill = matureGrain ? "#c8d948" : "var(--lime)";
  const culmStroke = matureGrain ? "#9a7a16" : "var(--paddy)";

  const roots = (
    <g className="plant-roots">
      <path
        d="M120 222c-16 14-36 32-44 54M120 222c-8 20-16 42-18 62M120 222v64M120 222c10 20 18 42 20 60M120 222c18 14 38 30 46 52"
        fill="none"
        stroke="var(--ink)"
        strokeLinecap="round"
        strokeWidth="6.5"
      />
      <path
        d="M120 222c-16 14-36 32-44 54M120 222c-8 20-16 42-18 62M120 222v64M120 222c10 20 18 42 20 60M120 222c18 14 38 30 46 52"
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
      cropId="rice"
      roots={roots}
      showRoots={showRoots}
      size={size}
      soilType={soilType}
      stageIndex={stageIndex}
    >
      {stageIndex === 0 ? (
        <g>
          <ellipse
            cx="120"
            cy={PLANT_GROUND_Y - 8}
            fill="var(--marigold)"
            rx="10"
            ry="6"
            stroke="var(--ink)"
            strokeWidth="3.5"
          />
          <path
            d={`M120 ${PLANT_GROUND_Y - 13}c-2-22 2-44 12-62-14 14-20 36-18 62Z`}
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d={`M116 ${PLANT_GROUND_Y - 12}c-10-16-22-26-30-32 14 2 24 12 30 32Z`}
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
        </g>
      ) : (
        <g>
          {/* Multi-tiller culm clump */}
          <path
            d={`M120 ${PLANT_GROUND_Y}c-12-38-18-72-24-112M120 ${PLANT_GROUND_Y}V72M120 ${PLANT_GROUND_Y}c10-36 16-70 20-108`}
            fill="none"
            stroke="var(--ink)"
            strokeLinecap="round"
            strokeWidth="8"
          />
          <path
            d={`M120 ${PLANT_GROUND_Y}c-12-38-18-72-24-112M120 ${PLANT_GROUND_Y}V72M120 ${PLANT_GROUND_Y}c10-36 16-70 20-108`}
            fill="none"
            stroke={culmStroke}
            strokeLinecap="round"
            strokeWidth="3.5"
          />
          {/* Slender arching rice blades */}
          <path
            d="M113 185c-24-18-52-38-78-30 22-18 54-8 78 24Z"
            fill={foliageFill}
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M126 178c28-22 58-40 82-26-22-20-56-12-82 20Z"
            fill={foliageFill}
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M108 148c-26-24-54-56-74-52 24-14 54 12 74 48Z"
            fill={foliageFill}
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M132 140c24-28 50-56 76-48-24-18-54 8-76 44Z"
            fill={foliageFill}
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M116 112c-10-32-24-66-46-72 24-4 40 28 46 72Z"
            fill={foliageFill}
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />

          {/* Flowering: upright slender panicle */}
          {stageIndex === 2 && (
            <g>
              <path
                d="M120 80c6-26 16-44 28-54M124 62c12-6 22-16 28-24M128 46c10-2 20-10 26-16"
                fill="none"
                stroke="var(--ink)"
                strokeLinecap="round"
                strokeWidth="3.5"
              />
              {[
                [148, 26],
                [140, 36],
                [154, 38],
                [134, 48],
                [148, 50],
              ].map(([cx, cy], idx) => (
                <circle
                  cx={cx}
                  cy={cy}
                  fill="var(--mist)"
                  key={idx}
                  r="4"
                  stroke="var(--ink)"
                  strokeWidth="2.5"
                />
              ))}
            </g>
          )}

          {/* Grain fill & Maturity: drooping beaded panicles from tiller tops */}
          {stageIndex >= 3 && (
            <g>
              <path
                d="M96 110c-8-38-18-54-46-42M120 72c10-38 38-48 64-20M140 114c18-32 42-34 56-10"
                fill="none"
                stroke="var(--ink)"
                strokeLinecap="round"
                strokeWidth="4"
              />
              {[
                [50, 68],
                [58, 60],
                [68, 58],
                [78, 64],
                [142, 42],
                [154, 38],
                [166, 42],
                [176, 50],
                [184, 58],
                [162, 92],
                [174, 88],
                [186, 94],
                [195, 104],
              ].map(([cx, cy], idx) => (
                <ellipse
                  cx={cx}
                  cy={cy}
                  fill={grainFill}
                  key={idx}
                  rx="5.5"
                  ry="3.6"
                  stroke="var(--ink)"
                  strokeWidth="2.6"
                  transform={`rotate(24 ${cx} ${cy})`}
                />
              ))}
            </g>
          )}
        </g>
      )}
    </PlantSvgShell>
  );
}

export function RiceIcon({ size = 20, className = "" }: { size?: number; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      height={size}
      viewBox="0 0 24 24"
      width={size}
    >
      <path
        d="M8 21c0-7 2-12 7-15 3-1.8 5 0 6 3"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="2.2"
      />
      <ellipse cx="14" cy="7" fill="currentColor" rx="2.1" ry="1.3" transform="rotate(-25 14 7)" />
      <ellipse
        cx="18"
        cy="6.5"
        fill="currentColor"
        rx="2.1"
        ry="1.3"
        transform="rotate(20 18 6.5)"
      />
      <ellipse
        cx="20.5"
        cy="10"
        fill="currentColor"
        rx="2"
        ry="1.3"
        transform="rotate(55 20.5 10)"
      />
      <path d="M8 16c-3-1-4.5-3.5-5-6 3 0 4.5 2 5 6Z" fill="currentColor" />
    </svg>
  );
}
