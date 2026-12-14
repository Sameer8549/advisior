import { PLANT_GROUND_Y, PlantSvgShell } from "./PlantSvgShell";
import type { CropStageRenderProps } from "./types";

function FourLeafletLeaf({ x, y, rotate = 0 }: { x: number; y: number; rotate?: number }) {
  return (
    <g transform={`translate(${x}, ${y}) rotate(${rotate})`}>
      <path d="M0 0V-24" stroke="var(--ink)" strokeLinecap="round" strokeWidth="3" />
      <ellipse
        cx="-10"
        cy="-11"
        fill="var(--lime)"
        rx="7.5"
        ry="11"
        stroke="var(--ink)"
        strokeWidth="3"
        transform="rotate(-38 -10 -11)"
      />
      <ellipse
        cx="10"
        cy="-11"
        fill="var(--lime)"
        rx="7.5"
        ry="11"
        stroke="var(--ink)"
        strokeWidth="3"
        transform="rotate(38 10 -11)"
      />
      <ellipse
        cx="-9"
        cy="-24"
        fill="var(--lime)"
        rx="7"
        ry="10.5"
        stroke="var(--ink)"
        strokeWidth="3"
        transform="rotate(-24 -9 -24)"
      />
      <ellipse
        cx="9"
        cy="-24"
        fill="var(--lime)"
        rx="7"
        ry="10.5"
        stroke="var(--ink)"
        strokeWidth="3"
        transform="rotate(24 9 -24)"
      />
    </g>
  );
}

/** Groundnut (Arachis hypogaea): bushy crown with 4-leaflet leaves, pegs entering soil, underground pods. */
export function GroundnutPlant({
  stageIndex,
  showRoots,
  soilType,
  animateTransition,
  ariaLabel,
  size,
  className,
}: CropStageRenderProps) {
  const podFill = stageIndex === 4 ? "var(--earth)" : "#dfbe85";

  const roots = (
    <g className="plant-roots">
      {/* Main taproot + lateral roots */}
      {showRoots && (
        <>
          <path
            d="M120 222v70M120 244c-20 6-38 14-48 26M120 256c20 6 38 14 48 26"
            fill="none"
            stroke="var(--ink)"
            strokeLinecap="round"
            strokeWidth="6"
          />
          <path
            d="M120 222v70M120 244c-20 6-38 14-48 26M120 256c20 6 38 14 48 26"
            fill="none"
            stroke="var(--mist)"
            strokeLinecap="round"
            strokeWidth="2.8"
          />
        </>
      )}

      {/* Elongating pegs entering soil -> underground reticulated peanut pods */}
      {stageIndex >= 2 && (
        <g>
          <path
            d="M94 202c-8 10-10 22-8 38M146 202c8 10 10 22 8 38M104 208c-4 12-4 24-2 36"
            fill="none"
            stroke="var(--ink)"
            strokeLinecap="round"
            strokeWidth="3.5"
          />
          <path
            d="M94 202c-8 10-10 22-8 38M146 202c8 10 10 22 8 38M104 208c-4 12-4 24-2 36"
            fill="none"
            stroke="var(--earth)"
            strokeLinecap="round"
            strokeWidth="1.6"
          />
        </g>
      )}
      {stageIndex >= 3 && (
        <g>
          {/* Classic constricted two-kernel underground groundnut pods */}
          <g transform="translate(82, 245) rotate(-14)">
            <path
              d="M-14 0c0-6 7-8 14-4 7-4 14-2 14 4s-7 8-14 4c-7 4-14 2-14-4Z"
              fill={podFill}
              stroke="var(--ink)"
              strokeWidth="3"
            />
            <path d="M-7-2l14 4M-7 2l14-4" stroke="var(--ink)" strokeWidth="1.5" />
          </g>
          <g transform="translate(156, 245) rotate(12)">
            <path
              d="M-14 0c0-6 7-8 14-4 7-4 14-2 14 4s-7 8-14 4c-7 4-14 2-14-4Z"
              fill={podFill}
              stroke="var(--ink)"
              strokeWidth="3"
            />
            <path d="M-7-2l14 4M-7 2l14-4" stroke="var(--ink)" strokeWidth="1.5" />
          </g>
          {stageIndex === 4 && (
            <g transform="translate(114, 250) rotate(4)">
              <path
                d="M-12 0c0-5 6-7 12-3 6-4 12-2 12 3s-6 7-12 3c-6 4-12 2-12-3Z"
                fill={podFill}
                stroke="var(--ink)"
                strokeWidth="3"
              />
            </g>
          )}
        </g>
      )}
    </g>
  );

  return (
    <PlantSvgShell
      animateTransition={animateTransition}
      ariaLabel={ariaLabel}
      className={className}
      cropId="groundnut"
      roots={roots}
      showRoots={showRoots}
      size={size}
      soilType={soilType}
      stageIndex={stageIndex}
      undergroundShallow={stageIndex >= 2}
    >
      {stageIndex === 0 ? (
        <g>
          <path
            d={`M120 ${PLANT_GROUND_Y}v-26`}
            stroke="var(--ink)"
            strokeLinecap="round"
            strokeWidth="5.5"
          />
          <ellipse
            cx="109"
            cy={PLANT_GROUND_Y - 27}
            fill="var(--lime)"
            rx="10"
            ry="6.5"
            stroke="var(--ink)"
            strokeWidth="3.2"
          />
          <ellipse
            cx="131"
            cy={PLANT_GROUND_Y - 27}
            fill="var(--lime)"
            rx="10"
            ry="6.5"
            stroke="var(--ink)"
            strokeWidth="3.2"
          />
        </g>
      ) : (
        <g>
          {/* Low spreading bushy branches */}
          <path
            d={`M120 ${PLANT_GROUND_Y}v-58M120 202c-22-14-42-32-56-56M120 202c22-14 42-32 56-56M120 184l-34-44M120 184l34-44`}
            fill="none"
            stroke="var(--ink)"
            strokeLinecap="round"
            strokeWidth="7"
          />
          <path
            d={`M120 ${PLANT_GROUND_Y}v-58M120 202c-22-14-42-32-56-56M120 202c22-14 42-32 56-56M120 184l-34-44M120 184l34-44`}
            fill="none"
            stroke="var(--paddy)"
            strokeLinecap="round"
            strokeWidth="3"
          />

          {/* Signature 4-leaflet (tetrafoliolate) paripinnate leaves */}
          <FourLeafletLeaf rotate={-42} x={72} y={162} />
          <FourLeafletLeaf rotate={42} x={168} y={162} />
          <FourLeafletLeaf rotate={-16} x={94} y={142} />
          <FourLeafletLeaf rotate={16} x={146} y={142} />
          <FourLeafletLeaf rotate={0} x={120} y={154} />

          {/* Bright yellow axillary flowers near crown (flowering) */}
          {stageIndex === 2 && (
            <g>
              {[
                [92, 194],
                [148, 194],
                [108, 184],
              ].map(([cx, cy], idx) => (
                <circle
                  cx={cx}
                  cy={cy}
                  fill="var(--marigold)"
                  key={idx}
                  r="7"
                  stroke="var(--ink)"
                  strokeWidth="2.8"
                />
              ))}
            </g>
          )}
        </g>
      )}
    </PlantSvgShell>
  );
}

export function GroundnutIcon({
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
      <path
        d="M5 13c0-3.5 3.6-4.5 7-2.2 3.4-2.3 7-1.3 7 2.2s-3.6 4.5-7 2.2C8.6 17.5 5 16.5 5 13Z"
        fill="currentColor"
        fillOpacity="0.25"
        stroke="currentColor"
        strokeWidth="2.2"
      />
      <path d="M8.5 11.5l7 3M8.5 14.5l7-3" stroke="currentColor" strokeWidth="1.7" />
    </svg>
  );
}
