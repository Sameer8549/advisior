import type { SoilProfileBlock, SoilType } from "../../api/types";
import type { CropId } from "../plants/types";
import {
  BASE_SOIL_PALETTES,
  type HorizonRowVM,
  type OverlayMode,
  moistureToColorHex,
  temperatureToColorHex,
} from "./soilProfileUtils";

export function FieldCrossSection2D({
  cropId,
  soilType,
  profile,
  rows,
  totalDepthCm,
  selectedLayerIdx,
  overlay,
  showRoots,
  ariaLabel,
  onSelectLayer,
}: {
  cropId: CropId;
  soilType: SoilType;
  profile: SoilProfileBlock | null;
  rows: HorizonRowVM[];
  totalDepthCm: number;
  selectedLayerIdx: number;
  overlay: OverlayMode;
  showRoots: boolean;
  ariaLabel: string;
  onSelectLayer: (idx: number) => void;
}) {
  const palette = BASE_SOIL_PALETTES[soilType] || BASE_SOIL_PALETTES.black;
  const typicalRootCm = profile?.crop_root_depth_cm?.typical ?? 80;
  const rootRatio = Math.max(0.22, Math.min(1, typicalRootCm / Math.max(totalDepthCm, 1)));
  const columnTop = 76;
  const columnHeight = 166;
  const rootEndY = columnTop + rootRatio * columnHeight;

  const effectiveRows =
    rows.length > 0
      ? rows
      : [
          {
            horizon: {
              horizon: "Ap",
              depth_cm: "0-30",
              texture: "Typical topsoil",
              colour: "",
              drainage: "Typical",
            },
            index: 0,
            minCm: 0,
            maxCm: 30,
            moisture: null,
            temperature: null,
            reachesRoot: true,
          },
        ];

  let yCursor = columnTop;
  const layerRects = effectiveRows.map((row, idx) => {
    const span = Math.max(15, row.maxCm - row.minCm);
    const h = (span / Math.max(totalDepthCm, 1)) * columnHeight;
    const rect = {
      row,
      idx,
      y: yCursor,
      h,
      baseColor: palette.layers[Math.min(idx, palette.layers.length - 1)],
      overlayColor:
        overlay === "moisture"
          ? moistureToColorHex(row.moisture?.current)
          : overlay === "temperature"
            ? temperatureToColorHex(row.temperature?.current)
            : null,
    };
    yCursor += h;
    return rect;
  });

  return (
    <svg
      aria-label={ariaLabel}
      className="field-cross-section-2d-svg"
      data-soil={soilType}
      data-testid="soil-2d-svg"
      role="img"
      viewBox="0 0 360 264"
    >
      <defs>
        <pattern id={`soil-tex-${soilType}`} width="24" height="24" patternUnits="userSpaceOnUse">
          <circle cx="5" cy="7" r="1.4" fill={palette.speckColor} opacity="0.55" />
          <circle cx="17" cy="18" r="1.2" fill={palette.speckColor} opacity="0.45" />
          {soilType === "black" && (
            <path
              d="M4 2l4 10-3 10M18 0l-3 12 4 10"
              stroke="#14110f"
              strokeWidth="1.6"
              fill="none"
            />
          )}
          {soilType === "laterite" && (
            <ellipse
              cx="14"
              cy="9"
              rx="3.4"
              ry="2.4"
              fill="#c96f40"
              stroke="#1b1230"
              strokeWidth="1"
            />
          )}
          {soilType === "sandy" && (
            <>
              <circle cx="11" cy="5" r="1" fill="#fff6dc" opacity="0.85" />
              <circle cx="20" cy="11" r="1.1" fill="#fff6dc" opacity="0.85" />
            </>
          )}
          {(soilType === "alluvial" || soilType === "clay") && (
            <path d="M0 12h24" stroke="rgba(255,255,255,0.22)" strokeWidth="1.4" />
          )}
        </pattern>
      </defs>

      {/* Folk-print simplified above-ground crop silhouette rising above horizon surface */}
      <g className="cross-2d-plant" transform="translate(180, 76)">
        <path d="M0 0V-52" stroke="#1b1230" strokeLinecap="round" strokeWidth="6" />
        <path
          d="M-3-22c-22 0-32-12-30-26 18 0 28 10 30 26Z"
          fill="#b8f04a"
          stroke="#1b1230"
          strokeLinejoin="round"
          strokeWidth="3"
        />
        <path
          d="M3-30c22 0 32-12 30-26-18 0-28 10-30 26Z"
          fill="#b8f04a"
          stroke="#1b1230"
          strokeLinejoin="round"
          strokeWidth="3"
        />
        <circle
          cx={cropId === "maize" ? 12 : 0}
          cy={cropId === "maize" ? -34 : -54}
          fill={cropId === "cotton" ? "#ffffff" : "#ffb000"}
          r="9"
          stroke="#1b1230"
          strokeWidth="3"
        />
      </g>

      {/* Cutaway horizon layers */}
      {layerRects.map((layer) => {
        const isSel = layer.idx === selectedLayerIdx;
        return (
          <g
            key={`${layer.row.horizon.horizon}-${layer.idx}`}
            onClick={() => onSelectLayer(layer.idx)}
            role="button"
            style={{ cursor: "pointer" }}
            tabIndex={0}
            onKeyDown={(ev) => {
              if (ev.key === "Enter" || ev.key === " ") {
                ev.preventDefault();
                onSelectLayer(layer.idx);
              }
            }}
          >
            <rect
              fill={layer.baseColor}
              height={layer.h}
              stroke="#1b1230"
              strokeWidth={isSel ? 4.5 : 3}
              width="284"
              x="38"
              y={layer.y}
            />
            <rect
              fill={`url(#soil-tex-${soilType})`}
              height={layer.h}
              pointerEvents="none"
              width="284"
              x="38"
              y={layer.y}
            />
            {layer.overlayColor && (
              <rect
                fill={layer.overlayColor}
                height={layer.h}
                opacity="0.46"
                pointerEvents="none"
                width="284"
                x="38"
                y={layer.y}
              />
            )}
            <rect
              fill="#f6f4ff"
              height="20"
              rx="6"
              stroke="#1b1230"
              strokeWidth="2"
              width="86"
              x="46"
              y={layer.y + 6}
            />
            <text fill="#1b1230" fontSize="10" fontWeight="800" x="52" y={layer.y + 19}>
              {layer.row.horizon.horizon} · {layer.row.horizon.depth_cm}cm
            </text>
          </g>
        );
      })}

      {/* Underground crop roots drawn proportionally to crop root depth */}
      {(showRoots || overlay === "roots") && (
        <g className="cross-2d-roots" pointerEvents="none">
          {cropId === "tur" || cropId === "cotton" || cropId === "groundnut" ? (
            <>
              <path
                d={`M180 ${columnTop} L180 ${rootEndY} M180 ${columnTop + 18} Q156 ${columnTop + 34} 144 ${columnTop + 44} M180 ${columnTop + 26} Q204 ${columnTop + 42} 216 ${columnTop + 54}`}
                fill="none"
                stroke="#1b1230"
                strokeLinecap="round"
                strokeWidth="6.5"
              />
              <path
                d={`M180 ${columnTop} L180 ${rootEndY} M180 ${columnTop + 18} Q156 ${columnTop + 34} 144 ${columnTop + 44} M180 ${columnTop + 26} Q204 ${columnTop + 42} 216 ${columnTop + 54}`}
                fill="none"
                stroke="#fff5d6"
                strokeLinecap="round"
                strokeWidth="3"
              />
              {cropId === "groundnut" && (
                <>
                  <ellipse
                    cx="144"
                    cy={columnTop + 22}
                    rx="10"
                    ry="6"
                    fill="#c9773a"
                    stroke="#1b1230"
                    strokeWidth="2.5"
                  />
                  <ellipse
                    cx="216"
                    cy={columnTop + 24}
                    rx="10"
                    ry="6"
                    fill="#c9773a"
                    stroke="#1b1230"
                    strokeWidth="2.5"
                  />
                </>
              )}
            </>
          ) : (
            <>
              <path
                d={`M180 ${columnTop} L180 ${rootEndY} M180 ${columnTop} Q152 ${columnTop + 40} 138 ${rootEndY - 12} M180 ${columnTop} Q208 ${columnTop + 40} 222 ${rootEndY - 12}`}
                fill="none"
                stroke="#1b1230"
                strokeLinecap="round"
                strokeWidth="6"
              />
              <path
                d={`M180 ${columnTop} L180 ${rootEndY} M180 ${columnTop} Q152 ${columnTop + 40} 138 ${rootEndY - 12} M180 ${columnTop} Q208 ${columnTop + 40} 222 ${rootEndY - 12}`}
                fill="none"
                stroke="#fff5d6"
                strokeLinecap="round"
                strokeWidth="2.8"
              />
            </>
          )}
          <line
            stroke="#ffb000"
            strokeDasharray="4 3"
            strokeWidth="2.2"
            x1="38"
            x2="322"
            y1={rootEndY}
            y2={rootEndY}
          />
          <text fill="#ffffff" fontSize="10" fontWeight="800" x="230" y={rootEndY - 5}>
            ~{typicalRootCm} cm
          </text>
        </g>
      )}
    </svg>
  );
}
