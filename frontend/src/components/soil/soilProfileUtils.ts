import type {
  CropRootDepth,
  SoilDepthMetric,
  SoilHorizonItem,
  SoilProfileBlock,
  SoilTest,
  SoilType,
} from "../../api/types";
import type { SoilCardValues } from "../../engine/advisor";

export type OverlayMode = "moisture" | "temperature" | "soilTest" | "roots";

export type FallbackReason =
  | "noWebgl"
  | "saveData"
  | "lowMemory"
  | "reducedMotion"
  | "manual"
  | null;

export type EnvironmentCapabilities = {
  webglSupported: boolean;
  saveData: boolean;
  deviceMemoryGb: number | null;
  reducedMotion: boolean;
};

export function parseDepthSpanCm(depthStr: string): [number, number] {
  const nums = depthStr.match(/\d+(?:\.\d+)?/g)?.map(Number) ?? [];
  if (nums.length >= 2) return [nums[0], nums[1]];
  if (nums.length === 1) return [nums[0], nums[0] + 6];
  return [0, 30];
}

export function isWebGLAvailable(): boolean {
  if (typeof document === "undefined") return false;
  try {
    const canvas = document.createElement("canvas");
    const gl =
      canvas.getContext("webgl2", { failIfMajorPerformanceCaveat: false }) ||
      canvas.getContext("webgl", { failIfMajorPerformanceCaveat: false }) ||
      canvas.getContext("experimental-webgl");
    return Boolean(gl);
  } catch {
    return false;
  }
}

export function detectEnvironmentCapabilities(forceDataSaver = false): EnvironmentCapabilities {
  if (typeof window === "undefined") {
    return {
      webglSupported: false,
      saveData: forceDataSaver,
      deviceMemoryGb: null,
      reducedMotion: false,
    };
  }
  const nav = navigator as Navigator & {
    connection?: { saveData?: boolean };
    deviceMemory?: number;
  };
  const reducedMotion = Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches);
  return {
    webglSupported: isWebGLAvailable(),
    saveData: forceDataSaver || Boolean(nav.connection?.saveData),
    deviceMemoryGb: typeof nav.deviceMemory === "number" ? nav.deviceMemory : null,
    reducedMotion,
  };
}

export function resolveFallbackReason(
  caps: EnvironmentCapabilities,
  force2d: boolean,
): FallbackReason {
  if (force2d) return "manual";
  if (!caps.webglSupported) return "noWebgl";
  if (caps.saveData) return "saveData";
  if (caps.deviceMemoryGb !== null && caps.deviceMemoryGb <= 2) return "lowMemory";
  if (caps.reducedMotion) return "reducedMotion";
  return null;
}

export function metricOverlapsSpan(
  metric: SoilDepthMetric,
  spanMin: number,
  spanMax: number,
): boolean {
  const [mMin, mMax] = parseDepthSpanCm(metric.depth_cm);
  const mid = (mMin + mMax) / 2;
  return mid >= spanMin && mid <= spanMax;
}

export function pickMetricForHorizon(
  metrics: SoilDepthMetric[] | undefined,
  horizon: SoilHorizonItem,
): SoilDepthMetric | null {
  if (!metrics || metrics.length === 0) return null;
  const [hMin, hMax] = parseDepthSpanCm(horizon.depth_cm);
  const direct = metrics.find((m) => metricOverlapsSpan(m, hMin, hMax));
  if (direct) return direct;
  const hMid = (hMin + hMax) / 2;
  let best = metrics[0];
  let bestDist = Infinity;
  for (const m of metrics) {
    const [mMin, mMax] = parseDepthSpanCm(m.depth_cm);
    const dist = Math.abs((mMin + mMax) / 2 - hMid);
    if (dist < bestDist) {
      best = m;
      bestDist = dist;
    }
  }
  return best;
}

/** Smooth dry-to-wet moisture ramp for m³/m³ (0.05..0.48). */
export function moistureToColorHex(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "#8f85a3";
  if (value < 0.14) return "#e59a28";
  if (value < 0.24) return "#8ac940";
  if (value < 0.34) return "#19c7d9";
  return "#3a2fd8";
}

/** Thermal ramp for soil temperature (°C). */
export function temperatureToColorHex(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "#8f85a3";
  if (value < 20) return "#4cb8ff";
  if (value < 27) return "#b8f04a";
  if (value < 33) return "#ffb000";
  return "#ff4b2b";
}

export const BASE_SOIL_PALETTES: Record<
  SoilType,
  {
    layers: [string, string, string];
    crackColor?: string;
    pebbleColor?: string;
    speckColor: string;
  }
> = {
  black: {
    layers: ["#2b2622", "#39332d", "#5c5044"],
    crackColor: "#14110f",
    speckColor: "#756a5d",
  },
  red: {
    layers: ["#a4442b", "#8a3622", "#6e3828"],
    speckColor: "#d97a54",
  },
  alluvial: {
    layers: ["#b79a6b", "#a18556", "#8c744e"],
    speckColor: "#e6d4ad",
  },
  sandy: {
    layers: ["#d9c08a", "#e4cf9f", "#c9ab72"],
    speckColor: "#f8ecd0",
  },
  laterite: {
    layers: ["#8e4a32", "#753520", "#5f2f21"],
    pebbleColor: "#c96f40",
    speckColor: "#d99d6c",
  },
  clay: {
    layers: ["#6f5b4a", "#5d4c3e", "#4e4338"],
    speckColor: "#a28d79",
  },
};

export type HorizonRowVM = {
  horizon: SoilHorizonItem;
  index: number;
  minCm: number;
  maxCm: number;
  moisture: SoilDepthMetric | null;
  temperature: SoilDepthMetric | null;
  reachesRoot: boolean;
};

export function buildHorizonViewModels(profile: SoilProfileBlock | null): {
  rows: HorizonRowVM[];
  totalDepthCm: number;
  rootDepth: CropRootDepth | null;
} {
  const horizons = profile?.horizons ?? [];
  const rootDepth = profile?.crop_root_depth_cm ?? null;
  const typicalRoot = rootDepth?.typical ?? 0;

  let maxDepth = 0;
  const rows: HorizonRowVM[] = horizons.map((horizon, index) => {
    const [minCm, maxCm] = parseDepthSpanCm(horizon.depth_cm);
    maxDepth = Math.max(maxDepth, maxCm);
    const moisture = pickMetricForHorizon(profile?.moisture_layers, horizon);
    const temperature = pickMetricForHorizon(profile?.temperature_layers, horizon);
    return {
      horizon,
      index,
      minCm,
      maxCm,
      moisture,
      temperature,
      reachesRoot: typicalRoot > minCm,
    };
  });

  return {
    rows,
    totalDepthCm: Math.max(maxDepth, 120),
    rootDepth,
  };
}

export function buildTopsoilMeasuredCallouts(
  soilTest?: SoilTest | null,
  soilCard?: SoilCardValues | null,
  apiSummary?: Record<string, unknown> | null,
): { measured: boolean; items: Array<{ label: string; value: string }> } {
  const src = soilTest ?? (apiSummary as SoilTest | null | undefined);
  const items: Array<{ label: string; value: string }> = [];

  if (src) {
    if (typeof src.ph === "number") items.push({ label: "pH", value: src.ph.toFixed(1) });
    if (src.n_rating) items.push({ label: "N", value: String(src.n_rating).toUpperCase() });
    else if (typeof src.n === "number") items.push({ label: "N", value: `${src.n}` });
    if (src.p_rating) items.push({ label: "P", value: String(src.p_rating).toUpperCase() });
    else if (typeof src.p === "number") items.push({ label: "P", value: `${src.p}` });
    if (src.k_rating) items.push({ label: "K", value: String(src.k_rating).toUpperCase() });
    else if (typeof src.k === "number") items.push({ label: "K", value: `${src.k}` });
    if (typeof src.ec === "number") items.push({ label: "EC", value: `${src.ec}` });
  } else if (soilCard) {
    items.push({ label: "pH", value: soilCard.ph.toFixed(1) });
    items.push({ label: "N", value: String(soilCard.n) });
    items.push({ label: "P", value: String(soilCard.p) });
    items.push({ label: "K", value: String(soilCard.k) });
  }

  return {
    measured: items.length > 0,
    items,
  };
}

export function formatMetricPair(metric: SoilDepthMetric | null, unavailableLabel: string): string {
  if (!metric) return unavailableLabel;
  const cur =
    metric.current !== null && metric.current !== undefined
      ? `${Number(metric.current).toFixed(metric.unit.includes("°") || metric.unit === "°C" ? 1 : 2)}`
      : "--";
  const mean =
    metric.mean_7d !== null && metric.mean_7d !== undefined
      ? `${Number(metric.mean_7d).toFixed(metric.unit.includes("°") || metric.unit === "°C" ? 1 : 2)}`
      : "--";
  if (cur === "--" && mean === "--") return unavailableLabel;
  return `${cur} / ${mean} ${metric.unit}`;
}
