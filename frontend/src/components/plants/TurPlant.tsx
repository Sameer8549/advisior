import { PLANT_GROUND_Y, PlantSvgShell } from "./PlantSvgShell";
import type { CropStageRenderProps } from "./types";

function TrifoliateLeaf({ x, y, rotate = 0 }: { x: number; y: number; rotate?: number }) {
  return (
    <g transform={`translate(${x}, ${y}) rotate(${rotate})`}>
      <ellipse
        cx="0"
        cy="-16"
        fill="var(--lime)"
        rx="8"
        ry="16"
        stroke="var(--ink)"
        strokeWidth="3"
      />
      <ellipse
        cx="-13"
        cy="-3"
        fill="var(--lime)"
        rx="7.5"
        ry="13"
        stroke="var(--ink)"
        strokeWidth="3"
        transform="rotate(-48 -13 -3)"
      />
      <ellipse
        cx="13"
        cy="-3"
        fill="var(--lime)"
        rx="7.5"
        ry="13"
        stroke="var(--ink)"
        strokeWidth="3"
        transform="rotate(48 13 -3)"
      />
    </g>
  );
}

/** Tur / Pigeon Pea (Cajanus cajan): shrub branches, trifoliate leaves, yellow flowers, hanging pods. */
export function TurPlant({
  stageIndex,
  showRoots,
  soilType,
  animateTransition,
  ariaLabel,
  size,
  className,
}: CropStageRenderProps) {
  const podFill = stageIndex === 4 ? "var(--earth)" : "var(--paddy)";

  const roots = (
    <g className="plant-roots">
      <path
        d="M120 222v74M120 240c-22 6-40 16-50 28M120 256c22 6 40 16 50 28"
        fill="none"
        stroke="var(--ink)"
        strokeLinecap="round"
        strokeWidth="6.5"
      />
      <path
        d="M120 222v74M120 240c-22 6-40 16-50 28M120 256c22 6 40 16 50 28"
        fill="none"
        stroke="var(--mist)"
        strokeLinecap="round"
        strokeWidth="3"
      />
      {/* Rhizobial root nodules */}
      {[
        [100, 248],
        [142, 263],
        [82, 260],
        [156, 274],
      ].map(([cx, cy], idx) => (
        <circle
          cx={cx}
          cy={cy}
          fill="var(--marigold)"
          key={idx}
          r="4.2"
          stroke="var(--ink)"
          strokeWidth="2.2"
        />
      ))}
    </g>
  );

  return (
    <PlantSvgShell
      animateTransition={animateTransition}
      ariaLabel={ariaLabel}
      className={className}
      cropId="tur"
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
          <ellipse
            cx="108"
            cy={PLANT_GROUND_Y - 34}
            fill="var(--lime)"
            rx="12"
            ry="7"
            stroke="var(--ink)"
            strokeWidth="3.2"
            transform={`rotate(-22 108 ${PLANT_GROUND_Y - 34})`}
          />
          <ellipse
            cx="132"
            cy={PLANT_GROUND_Y - 34}
            fill="var(--lime)"
            rx="12"
            ry="7"
            stroke="var(--ink)"
            strokeWidth="3.2"
            transform={`rotate(22 132 ${PLANT_GROUND_Y - 34})`}
          />
        </g>
      ) : (
        <g>
          {/* Woody branched shrub */}
          <path
            d={`M120 ${PLANT_GROUND_Y}V74M120 170l-42-40M120 152l44-42M120 116l-34-34M120 104l34-34`}
            fill="none"
            stroke="var(--ink)"
            strokeLinecap="round"
            strokeWidth="7.5"
          />
          <path
            d={`M120 ${PLANT_GROUND_Y}V74M120 170l-42-40M120 152l44-42M120 116l-34-34M120 104l34-34`}
            fill="none"
            stroke="var(--earth)"
            strokeLinecap="round"
            strokeWidth="3"
          />

          {/* Signature Trifoliate leaves */}
          <TrifoliateLeaf rotate={-32} x={72} y={132} />
          <TrifoliateLeaf rotate={34} x={166} y={114} />
          <TrifoliateLeaf rotate={-18} x={84} y={82} />
          <TrifoliateLeaf rotate={22} x={156} y={72} />

          {/* Yellow legume flowers (flowering & fill) */}
          {(stageIndex === 2 || stageIndex === 3) && (
            <g>
              {[
                [120, 58],
                [102, 74],
                [140, 68],
                [64, 114],
                [174, 96],
              ].map(([cx, cy], idx) => (
                <g key={idx} transform={`translate(${cx}, ${cy})`}>
                  <circle
                    cx="0"
                    cy="0"
                    fill="var(--marigold)"
                    r="8.5"
                    stroke="var(--ink)"
                    strokeWidth="2.8"
                  />
                  <path
                    d="M-3-2c2-3 4-3 6 0"
                    fill="none"
                    stroke="var(--bougainvillea)"
                    strokeWidth="2.2"
                  />
                </g>
              ))}
            </g>
          )}

          {/* Constricted hanging multi-seed Tur pods (fill & maturity) */}
          {stageIndex >= 3 && (
            <g>
              {[
                { x: 76, y: 128, rot: 22 },
                { x: 162, y: 112, rot: -20 },
                { x: 108, y: 74, rot: 14 },
                { x: 134, y: 76, rot: -15 },
              ].map((pod, idx) => (
                <g key={idx} transform={`translate(${pod.x}, ${pod.y}) rotate(${pod.rot})`}>
                  <path
                    d="M0 0c9 8 9 26 0 36-9-10-9-28 0-36Z"
                    fill={podFill}
                    stroke="var(--ink)"
                    strokeLinejoin="round"
                    strokeWidth="3"
                  />
                  {[11, 19, 27].map((sy) => (
                    <circle
                      cx="0"
                      cy={sy}
                      fill="var(--marigold)"
                      key={sy}
                      r="3"
                      stroke="var(--ink)"
                      strokeWidth="1.8"
                    />
                  ))}
                </g>
              ))}
            </g>
          )}
        </g>
      )}
    </PlantSvgShell>
  );
}

export function TurIcon({ size = 20, className = "" }: { size?: number; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      height={size}
      viewBox="0 0 24 24"
      width={size}
    >
      <path d="M7 18c0-5 2-9 5-12" stroke="currentColor" strokeLinecap="round" strokeWidth="2.2" />
      <path
        d="M14 5c4 3 4 11 0 15-4-4-4-12 0-15Z"
        fill="currentColor"
        fillOpacity="0.25"
        stroke="currentColor"
        strokeWidth="2.1"
      />
      <circle cx="14" cy="9.5" fill="currentColor" r="1.4" />
      <circle cx="14" cy="13" fill="currentColor" r="1.4" />
      <circle cx="14" cy="16.5" fill="currentColor" r="1.4" />
    </svg>
  );
}
