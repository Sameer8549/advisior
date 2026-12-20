import type { UiCropResult } from "./advisor";

const WATER_RANK: Record<string, number> = {
  low: 1,
  medium: 2,
  high: 3,
};

const RISK_RANK: Record<string, number> = {
  low: 1,
  medium: 2,
  high: 3,
  higher: 3,
};

/**
 * Parses the minimum duration in days from strings like "160-190 d",
 * "120-150 days", "105 d", or "95–115d". Returns null if unparseable.
 */
export function parseDurationMin(raw?: string | null): number | null {
  if (!raw) return null;
  const match = String(raw).match(/\d+(?:\.\d+)?/);
  if (!match) return null;
  const value = Number(match[0]);
  return Number.isFinite(value) && value > 0 ? value : null;
}

/**
 * Maps canonical water need labels to an ordinal scale where lower is less water.
 */
export function rankWaterNeed(raw?: string | null): number | null {
  if (!raw) return null;
  const key = String(raw).trim().toLowerCase();
  return key in WATER_RANK ? WATER_RANK[key] : null;
}

/**
 * Maps canonical risk labels to an ordinal scale where lower is less risk.
 */
export function rankRiskLevel(raw?: string | null): number | null {
  if (!raw) return null;
  const key = String(raw).trim().toLowerCase();
  return key in RISK_RANK ? RISK_RANK[key] : null;
}

export function indicesAtMin(vals: Array<number | null>): number[] {
  const valid = vals.filter((v): v is number => v !== null && Number.isFinite(v));
  if (valid.length === 0) return [];
  const minVal = Math.min(...valid);
  return vals.flatMap((v, idx) => (v === minVal ? [idx] : []));
}

export function indicesAtMax(vals: Array<number | null>): number[] {
  const valid = vals.filter((v): v is number => v !== null && Number.isFinite(v));
  if (valid.length === 0) return [];
  const maxVal = Math.max(...valid);
  return vals.flatMap((v, idx) => (v === maxVal ? [idx] : []));
}

export type CompareRowDescriptor = {
  id: "fit" | "water" | "duration" | "risk";
  label: string;
  badgeLabel: string;
  key: "fit" | "water" | "duration" | "risk";
  highlightedIndices: number[];
};

export type CompareLabels = {
  rows: { fit: string; water: string; duration: string; risk: string };
  badges: { best: string; lowestWater: string; shortest: string; lowestRisk: string };
};

export function buildCompareRows(
  crops: Array<
    Pick<UiCropResult, "fit" | "water" | "duration" | "risk" | "score"> & {
      breakdown?: { final_score?: number | null } | null;
    }
  >,
  labels: CompareLabels,
): CompareRowDescriptor[] {
  const fitScores = crops.map((c) => {
    const raw = c.breakdown?.final_score ?? c.score;
    return typeof raw === "number" && Number.isFinite(raw) ? raw : null;
  });

  return [
    {
      id: "fit",
      label: labels.rows.fit,
      badgeLabel: labels.badges.best,
      key: "fit",
      highlightedIndices: indicesAtMax(fitScores),
    },
    {
      id: "water",
      label: labels.rows.water,
      badgeLabel: labels.badges.lowestWater,
      key: "water",
      highlightedIndices: indicesAtMin(crops.map((c) => rankWaterNeed(c.water))),
    },
    {
      id: "duration",
      label: labels.rows.duration,
      badgeLabel: labels.badges.shortest,
      key: "duration",
      highlightedIndices: indicesAtMin(crops.map((c) => parseDurationMin(c.duration))),
    },
    {
      id: "risk",
      label: labels.rows.risk,
      badgeLabel: labels.badges.lowestRisk,
      key: "risk",
      highlightedIndices: indicesAtMin(crops.map((c) => rankRiskLevel(c.risk))),
    },
  ];
}
