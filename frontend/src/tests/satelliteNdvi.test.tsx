import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { I18N_COPY, type Locale } from "../i18n";
import {
  clearPlotPolygonLocal,
  computeRingAreaHa,
  loadPlotPolygonLocal,
  savePlotPolygonLocal,
  validateDraftPoints,
  type LngLat,
} from "../components/map/plotPolygonStorage";
import {
  NdviTimelineChart,
  splitIntoContiguousSegments,
  type NdviApiResponse,
} from "../components/map/NdviTimelineChart";

const VALID_PLOT: LngLat[] = [
  [77.594, 12.971],
  [77.595, 12.971],
  [77.595, 12.972],
  [77.594, 12.972],
];

const SAMPLE_NDVI: NdviApiResponse = {
  status: "ok",
  area_ha: 1.21,
  area_acres: 2.99,
  from_date: "2026-07-01",
  to_date: "2026-07-21",
  seasons: 1,
  total_observations: 4,
  cloud_gap_count: 1,
  observations: [
    {
      date: "2026-07-01",
      interval_end: "2026-07-06",
      ndvi_mean: 0.32,
      ndvi_min: 0.18,
      ndvi_max: 0.48,
      ndvi_stdev: 0.06,
      valid_pixels: 90,
      no_data_pixels: 10,
      valid_pixel_ratio: 0.9,
      cloud_gap: false,
    },
    {
      date: "2026-07-06",
      interval_end: "2026-07-11",
      ndvi_mean: 0.41,
      ndvi_min: 0.25,
      ndvi_max: 0.56,
      ndvi_stdev: 0.07,
      valid_pixels: 85,
      no_data_pixels: 15,
      valid_pixel_ratio: 0.85,
      cloud_gap: false,
    },
    {
      date: "2026-07-11",
      interval_end: "2026-07-16",
      ndvi_mean: null,
      ndvi_min: null,
      ndvi_max: null,
      ndvi_stdev: null,
      valid_pixels: 12,
      no_data_pixels: 88,
      valid_pixel_ratio: 0.12,
      cloud_gap: true,
    },
    {
      date: "2026-07-16",
      interval_end: "2026-07-21",
      ndvi_mean: 0.55,
      ndvi_min: 0.38,
      ndvi_max: 0.72,
      ndvi_stdev: 0.08,
      valid_pixels: 92,
      no_data_pixels: 8,
      valid_pixel_ratio: 0.92,
      cloud_gap: false,
    },
  ],
  provenance: {
    provider: "Copernicus Data Space Ecosystem (CDSE)",
    dataset: "Sentinel-2 L2A",
    resolution_m: 10,
    cloud_mask: "SCL pixel mask",
    label: "Satellite estimate, 10 m, cloud gaps shown",
    licence: "Copernicus Sentinel open data (attribution required)",
    url: "https://dataspace.copernicus.eu/",
    cached: false,
    fetched_at: "2026-12-19T12:00:00Z",
  },
};

describe("Satellite NDVI plot polygon storage & chart", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("computes geodesic plot area and enforces limits", () => {
    const areaHa = computeRingAreaHa(VALID_PLOT);
    expect(areaHa).toBeGreaterThan(1.0);
    expect(areaHa).toBeLessThan(1.5);
    expect(validateDraftPoints(VALID_PLOT).ok).toBe(true);

    const tooSmall = validateDraftPoints([
      [77.594, 12.971],
      [77.59405, 12.971],
      [77.59405, 12.97105],
    ]);
    expect(tooSmall.ok).toBe(false);
    expect(tooSmall.reason).toBe("too_small");

    const tooLarge = validateDraftPoints([
      [77.5, 12.9],
      [77.52, 12.9],
      [77.52, 12.92],
      [77.5, 12.92],
    ]);
    expect(tooLarge.ok).toBe(false);
    expect(tooLarge.reason).toBe("too_large");
  });

  it("persists and clears polygons on-device only", () => {
    const saved = savePlotPolygonLocal("field-42", VALID_PLOT);
    expect(saved?.polygon.type).toBe("Polygon");
    expect(saved?.polygon.coordinates[0].length).toBe(5);

    const loaded = loadPlotPolygonLocal("field-42");
    expect(loaded?.fieldId).toBe("field-42");
    expect(loaded?.areaHa).toBe(saved?.areaHa);

    clearPlotPolygonLocal("field-42");
    expect(loadPlotPolygonLocal("field-42")).toBeNull();
  });

  it("splits contiguous segments across cloud gaps without interpolation", () => {
    const segments = splitIntoContiguousSegments(SAMPLE_NDVI.observations);
    expect(segments).toHaveLength(2);
    expect(segments[0]).toHaveLength(2);
    expect(segments[1]).toHaveLength(1);
  });

  it("renders gap markers, honesty badge, stage overlay, and data table toggle", () => {
    const { container } = render(
      <NdviTimelineChart
        data={SAMPLE_NDVI}
        locale="en"
        sowingDate="2026-07-01"
        stages={[{ id: "germination", start_day: 0, end_day: 12 }]}
      />,
    );
    expect(screen.getByText(/Satellite estimate, 10 m, cloud gaps shown/i)).toBeTruthy();
    expect(container.querySelector('[data-cloud-gap="2026-07-11"]')).toBeTruthy();
    expect(container.querySelector('[data-stage="germination"]')).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /Show data table/i }));
    expect(screen.getByText("2026-07-11")).toBeTruthy();
    expect(screen.getByText("—")).toBeTruthy();
  });

  it("provides satelliteNdvi copy in all five supported languages", () => {
    const locales: Locale[] = ["en", "kn", "hi", "te", "ta"];
    for (const loc of locales) {
      const s = I18N_COPY[loc].ux.satelliteNdvi;
      expect(s.openButton.length).toBeGreaterThan(2);
      expect(s.satelliteLabel).toContain("10");
      expect(s.deviceOnlyNote.length).toBeGreaterThan(8);
      expect(s.cloudGapLabel.length).toBeGreaterThan(2);
    }
  });
});
