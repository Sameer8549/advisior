import { PLANT_GROUND_Y, PlantSvgShell } from "./PlantSvgShell";
import type { CropStageRenderProps } from "./types";

/** Ragi / Finger Millet (Eleusine coracana): tufted leaves with characteristic palmate finger ear heads. */
export function RagiPlant({
  stageIndex,
  showRoots,
  soilType,
  animateTransition,
  ariaLabel,
  size,
  className,
}: CropStageRenderProps) {
  const fingerFill =
    stageIndex === 4 ? "var(--marigold)" : stageIndex === 3 ? "#b7c93c" : "var(--paddy)";

  const roots = (
    <g className="plant-roots">
      <path
        d="M120 222c-20 14-42 32-52 54M120 222c-10 22-18 46-20 66M120 222v68M120 222c10 22 18 46 20 66M120 222c20 14 42 32 52 54"
        fill="none"
        stroke="var(--ink)"
        strokeLinecap="round"
        strokeWidth="6.5"
      />
      <path
        d="M120 222c-20 14-42 32-52 54M120 222c-10 22-18 46-20 66M120 222v68M120 222c10 22 18 46 20 66M120 222c20 14 42 32 52 54"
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
      cropId="ragi"
      roots={roots}
      showRoots={showRoots}
      size={size}
      soilType={soilType}
      stageIndex={stageIndex}
    >
      {stageIndex === 0 ? (
        <g>
          <path
            d={`M120 ${PLANT_GROUND_Y}c-4-18-8-34-14-44M120 ${PLANT_GROUND_Y}c4-18 8-34 14-44`}
            fill="none"
            stroke="var(--ink)"
            strokeLinecap="round"
            strokeWidth="5"
          />
          <circle
            cx="120"
            cy={PLANT_GROUND_Y - 6}
            fill="var(--earth)"
            r="6"
            stroke="var(--ink)"
            strokeWidth="3"
          />
        </g>
      ) : (
        <g>
          {/* Tufted culms */}
          <path
            d={`M120 ${PLANT_GROUND_Y}c-14-42-22-92-28-138M120 ${PLANT_GROUND_Y}V72M120 ${PLANT_GROUND_Y}c14-42 22-92 26-132`}
            fill="none"
            stroke="var(--ink)"
            strokeLinecap="round"
            strokeWidth="8"
          />
          <path
            d={`M120 ${PLANT_GROUND_Y}c-14-42-22-92-28-138M120 ${PLANT_GROUND_Y}V72M120 ${PLANT_GROUND_Y}c14-42 22-92 26-132`}
            fill="none"
            stroke="var(--paddy)"
            strokeLinecap="round"
            strokeWidth="3.5"
          />
          {/* Narrow ascending millet blades */}
          <path
            d="M110 190c-28-10-54-28-72-50 28 2 54 16 72 42Z"
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M130 184c28-12 52-30 68-54-26 4-50 18-68 46Z"
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M104 144c-24-16-44-36-56-62 24 8 44 26 56 54Z"
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />
          <path
            d="M136 138c24-16 44-36 54-62-24 8-42 26-54 54Z"
            fill="var(--lime)"
            stroke="var(--ink)"
            strokeLinejoin="round"
            strokeWidth="3.5"
          />

          {/* Signature Finger-Like Ear Heads (digitate spikes radiating in a palmate whorl) */}
          {stageIndex >= 2 && (
            <g>
              {[
                { cx: 120, cy: 70, scale: 1 },
                ...(stageIndex >= 3
                  ? [
                      { cx: 92, cy: 84, scale: 0.72 },
                      { cx: 146, cy: 90, scale: 0.72 },
                    ]
                  : []),
              ].map((head, hIdx) => (
                <g key={hIdx} transform={`translate(${head.cx}, ${head.cy}) scale(${head.scale})`}>
                  {[-55, -26, 0, 26, 55].map((angle, fIdx) => (
                    <path
                      d="M0 0c-5-16-3-34 5-46 6 12 7 30-5 46Z"
                      fill={fingerFill}
                      key={fIdx}
                      stroke="var(--ink)"
                      strokeLinejoin="round"
                      strokeWidth="3.5"
                      transform={`rotate(${angle})`}
                    />
                  ))}
                  {stageIndex >= 3 && (
                    <circle
                      cx="0"
                      cy="-2"
                      fill="var(--earth)"
                      r="4"
                      stroke="var(--ink)"
                      strokeWidth="2.5"
                    />
                  )}
                </g>
              ))}
            </g>
          )}
        </g>
      )}
    </PlantSvgShell>
  );
}

export function RagiIcon({ size = 20, className = "" }: { size?: number; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      height={size}
      viewBox="0 0 24 24"
      width={size}
    >
      <path d="M12 21v-9" stroke="currentColor" strokeLinecap="round" strokeWidth="2.3" />
      {[-48, -22, 0, 22, 48].map((deg) => (
        <path
          d="M12 12c-1.4-3.5-1.2-7 .8-9.2 1.6 2.5 1.4 6-.8 9.2Z"
          fill="currentColor"
          key={deg}
          transform={`rotate(${deg} 12 12)`}
        />
      ))}
    </svg>
  );
}
