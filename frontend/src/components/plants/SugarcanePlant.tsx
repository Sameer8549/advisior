import { PLANT_GROUND_Y, PlantSvgShell } from "./PlantSvgShell";
import type { CropStageRenderProps } from "./types";

/** Sugarcane (Saccharum officinarum): tall jointed culms with distinct nodes and long arching ribbon leaves. */
export function SugarcanePlant({
  stageIndex,
  showRoots,
  soilType,
  animateTransition,
  ariaLabel,
  size,
  className,
}: CropStageRenderProps) {
  const caneFill = stageIndex === 4 ? "#c98b55" : stageIndex >= 2 ? "#80b83a" : "var(--lime)";
  const topY = stageIndex >= 2 ? 56 : 102;
  const nodeYs = stageIndex >= 2 ? [196, 168, 140, 112, 84] : [196, 168, 140, 116];

  const roots = (
    <g className="plant-roots">
      <path
        d="M108 222c-16 14-34 32-44 54M120 222v68M132 222c16 14 34 32 44 54M112 222c-6 22-10 44-12 64M128 222c6 22 10 44 12 64"
        fill="none"
        stroke="var(--ink)"
        strokeLinecap="round"
        strokeWidth="6.5"
      />
      <path
        d="M108 222c-16 14-34 32-44 54M120 222v68M132 222c16 14 34 32 44 54M112 222c-6 22-10 44-12 64M128 222c6 22 10 44 12 64"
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
      cropId="sugarcane"
      roots={roots}
      showRoots={showRoots}
      size={size}
      soilType={soilType}
      stageIndex={stageIndex}
    >
      {stageIndex === 0 ? (
        <g>
          {/* Sprouting cane sett with twin shoots */}
          <rect
            fill="var(--earth)"
            height="12"
            rx="6"
            stroke="var(--ink)"
            strokeWidth="3.5"
            width="44"
            x="98"
            y={PLANT_GROUND_Y - 12}
          />
          <path
            d={`M120 ${PLANT_GROUND_Y - 12}c-6-22-4-42 6-58-14 10-20 32-16 58Z`}
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
        </g>
      ) : (
        <g>
          {/* Twin tall jointed cane stalks */}
          <rect
            fill={caneFill}
            height={PLANT_GROUND_Y - topY}
            rx="4"
            stroke="var(--ink)"
            strokeWidth="3.8"
            width="14"
            x="98"
            y={topY}
          />
          <rect
            fill={caneFill}
            height={PLANT_GROUND_Y - (topY + 14)}
            rx="4"
            stroke="var(--ink)"
            strokeWidth="3.8"
            width="14"
            x="128"
            y={topY + 14}
          />

          {/* Distinct jointed node rings across both stalks */}
          {nodeYs.map((ny) => (
            <g key={ny}>
              <line stroke="var(--ink)" strokeWidth="4" x1="96" x2="114" y1={ny} y2={ny} />
              <line stroke="var(--ink)" strokeWidth="4" x1="126" x2="144" y1={ny + 8} y2={ny + 8} />
            </g>
          ))}

          {/* Long arching ribbon leaves rising from upper leaf sheaths */}
          <path
            d={`M98 ${topY + 46}c-30-18-56-24-72-12 22-20 52-18 72 4Z`}
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d={`M142 ${topY + 42}c32-18 58-24 72-10-20-20-52-18-72 2Z`}
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d={`M102 ${topY + 18}c-26-26-48-44-68-36 22-16 52-4 68 28Z`}
            fill="var(--paddy)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d={`M136 ${topY + 26}c28-26 52-42 70-32-22-16-50-4-70 24Z`}
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />

          {/* Maturity: silky feathery terminal arrow plume */}
          {stageIndex === 4 && (
            <g>
              <path d="M105 56V20" stroke="var(--ink)" strokeLinecap="round" strokeWidth="3.5" />
              <path
                d="M105 14c-14 8-18 24-8 34h16c10-10 6-26-8-34Z"
                fill="var(--mist)"
                stroke="var(--ink)"
                strokeLinejoin="round"
                strokeWidth="3.2"
              />
              <path d="M98 28l7-8 7 8M96 36l9-8 9 8" stroke="var(--ink)" strokeWidth="2.2" />
            </g>
          )}
        </g>
      )}
    </PlantSvgShell>
  );
}

export function SugarcaneIcon({
  size = 20,
  className = "",
}: {
  size?: number;
  className?: string;
}) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      height={size}
      viewBox="0 0 24 24"
      width={size}
    >
      <rect x="8" y="4" width="4" height="17" rx="1.8" stroke="currentColor" strokeWidth="2.1" />
      <rect x="14" y="7" width="4" height="14" rx="1.8" stroke="currentColor" strokeWidth="2.1" />
      <path d="M7.5 10h5M7.5 15h5M13.5 12.5h5M13.5 17h5" stroke="currentColor" strokeWidth="2.1" />
      <path
        d="M8 7C5 5 3.5 5 2.5 6.5"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="2.1"
      />
    </svg>
  );
}
