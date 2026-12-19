/**
 * Device-only storage and geometry helpers for farmer-drawn field plot polygons.
 * Polygons are NEVER persisted to the backend database.
 */

export type LngLat = [number, number];

export type GeoJsonPolygon = {
  type: "Polygon";
  coordinates: [LngLat[]];
};

export type StoredPlotPolygon = {
  fieldId: string;
  polygon: GeoJsonPolygon;
  areaHa: number;
  areaAcres: number;
  updatedAt: string;
};

const STORAGE_PREFIX = "advisior:field-plot:v1:";
const EARTH_RADIUS_M = 6_378_137.0;
export const MIN_PLOT_AREA_HA = 0.01;
export const MAX_PLOT_AREA_HA = 25.0;
export const MAX_POLYGON_VERTICES = 50;

export function closeRing(points: LngLat[]): LngLat[] {
  if (points.length < 3) return [];
  const first = points[0];
  const last = points[points.length - 1];
  const closed =
    first[0] === last[0] && first[1] === last[1]
      ? [...points]
      : [...points, [first[0], first[1]] as LngLat];
  return closed;
}

export function computeRingAreaHa(ring: LngLat[]): number {
  const closed = closeRing(ring);
  if (closed.length < 4) return 0;
  let total = 0;
  const n = closed.length - 1;
  for (let i = 0; i < n; i += 1) {
    const lon1 = (closed[i][0] * Math.PI) / 180;
    const lat1 = (closed[i][1] * Math.PI) / 180;
    const lon2 = (closed[i + 1][0] * Math.PI) / 180;
    const lat2 = (closed[i + 1][1] * Math.PI) / 180;
    total += (lon2 - lon1) * (2 + Math.sin(lat1) + Math.sin(lat2));
  }
  const areaM2 = Math.abs((total * EARTH_RADIUS_M * EARTH_RADIUS_M) / 2);
  return Math.round((areaM2 / 10_000) * 10_000) / 10_000;
}

export function haToAcres(areaHa: number): number {
  return Math.round(areaHa * 2.47105 * 100) / 100;
}

export function validateDraftPoints(
  points: LngLat[],
  maxAreaHa = MAX_PLOT_AREA_HA,
): { ok: boolean; areaHa: number; reason: "need_points" | "too_small" | "too_large" | "too_many" | null } {
  if (points.length < 3) return { ok: false, areaHa: 0, reason: "need_points" };
  if (points.length >= MAX_POLYGON_VERTICES) {
    return { ok: false, areaHa: computeRingAreaHa(points), reason: "too_many" };
  }
  const areaHa = computeRingAreaHa(points);
  if (areaHa < MIN_PLOT_AREA_HA) return { ok: false, areaHa, reason: "too_small" };
  if (areaHa > maxAreaHa) return { ok: false, areaHa, reason: "too_large" };
  return { ok: true, areaHa, reason: null };
}

export function buildPolygonFromPoints(points: LngLat[]): GeoJsonPolygon | null {
  const closed = closeRing(points);
  if (closed.length < 4) return null;
  return {
    type: "Polygon",
    coordinates: [closed],
  };
}

export function savePlotPolygonLocal(fieldId: string, points: LngLat[]): StoredPlotPolygon | null {
  const polygon = buildPolygonFromPoints(points);
  if (!polygon) return null;
  const areaHa = computeRingAreaHa(points);
  const record: StoredPlotPolygon = {
    fieldId,
    polygon,
    areaHa,
    areaAcres: haToAcres(areaHa),
    updatedAt: new Date().toISOString(),
  };
  try {
    window.localStorage.setItem(`${STORAGE_PREFIX}${fieldId}`, JSON.stringify(record));
  } catch {
    // Ignore quota errors gracefully
  }
  return record;
}

export function loadPlotPolygonLocal(fieldId: string): StoredPlotPolygon | null {
  try {
    const raw = window.localStorage.getItem(`${STORAGE_PREFIX}${fieldId}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as StoredPlotPolygon;
    if (!parsed?.polygon?.coordinates?.[0]?.length) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function clearPlotPolygonLocal(fieldId: string): void {
  try {
    window.localStorage.removeItem(`${STORAGE_PREFIX}${fieldId}`);
  } catch {
    // Ignore
  }
}
