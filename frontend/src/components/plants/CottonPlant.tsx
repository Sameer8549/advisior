import { PLANT_GROUND_Y, PlantSvgShell } from "./PlantSvgShell";
import type { CropStageRenderProps } from "./types";

function LobedLeaf({
  x,
  y,
  scale = 1,
  flip = false,
}: {
  x: number;
  y: number;
  scale?: number;
  flip?: boolean;
}) {
  return (
    <path
      d="M0 0c-12-4-22-14-24-26 9-1 16 2 20 8-1-12 4-22 14-28 8 6 12 16 10 28 6-6 14-9 22-6-2 12-12 20-26 24Z"
      fill="var(--lime)"
      stroke="var(--ink)"
      strokeLinejoin="round"
      strokeWidth="3.2"
      transform={`translate(${x}, ${y}) scale(${flip ? -scale : scale}, ${scale})`}
    />
  );
}

/** Cotton (Gossypium spp.): woody branches, palmately lobed leaves, creamy blossoms, open white bolls. */
export function CottonPlant({
  stageIndex,
  showRoots,
  soilType,
  animateTransition,
  ariaLabel,
  size,
  className,
}: CropStageRenderProps) {
  const roots = (
    <g className="plant-roots">
      <path
        d="M120 222v74M120 242c-20 4-36 12-46 24M120 256c20 4 36 12 46 24M120 272c-16 4-28 10-34 18"
        fill="none"
        stroke="var(--ink)"
        strokeLinecap="round"
        strokeWidth="6.5"
      />
      <path
        d="M120 222v74M120 242c-20 4-36 12-46 24M120 256c20 4 36 12 46 24M120 272c-16 4-28 10-34 18"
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
      cropId="cotton"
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
            cx="106"
            cy={PLANT_GROUND_Y - 34}
            fill="var(--lime)"
            rx="14"
            ry="9"
            stroke="var(--ink)"
            strokeWidth="3.5"
            transform={`rotate(-18 106 ${PLANT_GROUND_Y - 34})`}
          />
          <ellipse
            cx="134"
            cy={PLANT_GROUND_Y - 34}
            fill="var(--lime)"
            rx="14"
            ry="9"
            stroke="var(--ink)"
            strokeWidth="3.5"
            transform={`rotate(18 134 ${PLANT_GROUND_Y - 34})`}
          />
        </g>
      ) : (
        <g>
          {/* Sympodial woody stem & branches */}
          <path
            d={`M120 ${PLANT_GROUND_Y}V84M120 174l-42-32M120 144l46-32M120 112l-38-28`}
            fill="none"
            stroke="var(--ink)"
            strokeLinecap="round"
            strokeWidth="7.5"
          />
          <path
            d={`M120 ${PLANT_GROUND_Y}V84M120 174l-42-32M120 144l46-32M120 112l-38-28`}
            fill="none"
            stroke="var(--earth)"
            strokeLinecap="round"
            strokeWidth="3"
          />

          {/* Signature 3-lobed palmate cotton leaves */}
          <LobedLeaf flip scale={0.95} x={82} y={156} />
          <LobedLeaf scale={1.0} x={156} y={132} />
          <LobedLeaf flip scale={0.85} x={84} y={100} />

          {/* Flowering stage: creamy-marigold / pink-flushed cotton flowers */}
          {stageIndex === 2 && (
            <g>
              {[
                { x: 120, y: 66 },
                { x: 76, y: 128 },
                { x: 166, y: 102 },
              ].map((fl, idx) => (
                <g key={idx} transform={`translate(${fl.x}, ${fl.y})`}>
                  <path
                    d="M-12 10c-8-14 0-26 12-26s20 12 12 26Z"
                    fill={idx === 1 ? "#f7b5d0" : "#fff5cc"}
                    stroke="var(--ink)"
                    strokeLinejoin="round"
                    strokeWidth="3.2"
                  />
                  <circle cx="0" cy="4" fill="var(--bougainvillea)" r="4.5" />
                </g>
              ))}
            </g>
          )}

          {/* Boll fill: plump pointed green cotton bolls + one burst boll */}
          {stageIndex === 3 && (
            <g>
              {[
                { x: 74, y: 134 },
                { x: 166, y: 106 },
                { x: 120, y: 68 },
              ].map((b, idx) => (
                <path
                  d="M0-18c12 8 14 22 0 32-14-10-12-24 0-32Z"
                  fill="var(--paddy)"
                  key={idx}
                  stroke="var(--ink)"
                  strokeLinejoin="round"
                  strokeWidth="3.5"
                  transform={`translate(${b.x}, ${b.y})`}
                />
              ))}
            </g>
          )}

          {/* Maturity: open fluffy white cotton bolls inside brown split carpels */}
          {stageIndex === 4 && (
            <g>
              {[
                { x: 120, y: 60, r: 22 },
                { x: 74, y: 132, r: 17 },
                { x: 168, y: 104, r: 18 },
              ].map((b, idx) => (
                <g key={idx} transform={`translate(${b.x}, ${b.y})`}>
                  {/* Split brown burrs/carpels underneath */}
                  <path
                    d={`M-${b.r * 0.95} 8c4 10 14 15 ${b.r * 0.95} 15s${b.r * 0.95 * 0.9}-5 ${b.r * 0.95}-15Z`}
                    fill="var(--earth)"
                    stroke="var(--ink)"
                    strokeWidth="3"
                  />
                  {/* Fluffy multi-lobe white cotton lint */}
                  <circle
                    cx={-b.r * 0.35}
                    cy="2"
                    fill="var(--mist)"
                    r={b.r * 0.56}
                    stroke="var(--ink)"
                    strokeWidth="3.2"
                  />
                  <circle
                    cx={b.r * 0.35}
                    cy="2"
                    fill="var(--mist)"
                    r={b.r * 0.56}
                    stroke="var(--ink)"
                    strokeWidth="3.2"
                  />
                  <circle
                    cx="0"
                    cy={-b.r * 0.28}
                    fill="var(--white)"
                    r={b.r * 0.62}
                    stroke="var(--ink)"
                    strokeWidth="3.2"
                  />
                </g>
              ))}
            </g>
          )}
        </g>
      )}
    </PlantSvgShell>
  );
}

export function CottonIcon({ size = 20, className = "" }: { size?: number; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      height={size}
      viewBox="0 0 24 24"
      width={size}
    >
      <circle
        cx="8.5"
        cy="11.5"
        fill="currentColor"
        fillOpacity="0.22"
        r="4"
        stroke="currentColor"
        strokeWidth="2.1"
      />
      <circle
        cx="15.5"
        cy="11.5"
        fill="currentColor"
        fillOpacity="0.22"
        r="4"
        stroke="currentColor"
        strokeWidth="2.1"
      />
      <circle
        cx="12"
        cy="7.5"
        fill="currentColor"
        fillOpacity="0.25"
        r="4.2"
        stroke="currentColor"
        strokeWidth="2.1"
      />
      <path
        d="M7 15.5c2.2 2.2 7.8 2.2 10 0M12 17v4"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="2.2"
      />
    </svg>
  );
}
