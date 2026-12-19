import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { InsightsResponse, SoilProfileBlock, SoilType } from "../api/types";
import * as apiClient from "../api/client";
import { FieldCrossSection } from "../components/soil/FieldCrossSection";
import { FieldCrossSection2D } from "../components/soil/FieldCrossSection2D";
import { buildHorizonViewModels, resolveFallbackReason } from "../components/soil/soilProfileUtils";

const SAMPLE_PROFILE: SoilProfileBlock = {
  status: "ok",
  soil_type: "black",
  typical_label: "typical",
  profile_verification: "TODO-VERIFY",
  profile_source: "https://nbsslup.icar.gov.in/",
  order_label: "Vertisol (Black Cotton)",
  drainage: "Moderate to imperfect",
  horizons: [
    {
      horizon: "Ap",
      depth_cm: "0-20",
      texture: "Clay to silty clay",
      colour: "Very dark brown",
      drainage: "Slow when saturated",
    },
    {
      horizon: "Bss",
      depth_cm: "20-85",
      texture: "Heavy cracking clay",
      colour: "Dark grey",
      drainage: "Slow internal drainage",
    },
    {
      horizon: "Ck",
      depth_cm: "85-150",
      texture: "Clay loam with nodules",
      colour: "Yellowish brown",
      drainage: "Restricted below calcareous zone",
    },
  ],
  crop_root_depth_cm: {
    min: 90,
    max: 160,
    typical: 115,
    verification: "TODO-VERIFY",
    source: "https://www.fao.org/",
  },
  moisture_layers: [
    {
      depth_cm: "9-27",
      variable: "soil_moisture_9_to_27cm",
      current: 0.33,
      mean_7d: 0.31,
      unit: "m³/m³",
    },
    {
      depth_cm: "27-81",
      variable: "soil_moisture_27_to_81cm",
      current: 0.28,
      mean_7d: 0.27,
      unit: "m³/m³",
    },
  ],
  temperature_layers: [
    {
      depth_cm: "6",
      variable: "soil_temperature_6cm",
      current: 29.4,
      mean_7d: 28.8,
      unit: "°C",
    },
    {
      depth_cm: "54",
      variable: "soil_temperature_54cm",
      current: 26.2,
      mean_7d: 26.0,
      unit: "°C",
    },
  ],
};

function makeInsightsPayload(profile: SoilProfileBlock): InsightsResponse {
  return {
    crop_id: "cotton",
    crop_name: "Cotton",
    state: "Karnataka",
    district: "Bengaluru",
    season: "kharif",
    soil: profile.soil_type,
    locale: "en",
    rain_history: { status: "empty", season: "kharif" },
    dry_spells: { status: "empty", threshold_mm: 2.5 },
    yield: { status: "empty", scope: "none" },
    price: { status: "empty", forecast_supported: false },
    soil_profile: profile,
    takeaways: [],
    provenance: [
      {
        id: "openmeteo_soil",
        label_key: "Open-Meteo",
        url: "https://open-meteo.com/",
        period: "7d",
        fetched_at: "2026-12-14T10:00:00Z",
        licence: "CC BY 4.0",
        status: "live",
      },
    ],
    fetched_at: "2026-12-14T10:00:00Z",
  };
}

describe("FieldCrossSection, 2D SVG Fallback & API Honesty", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("triggers 2D fallback cleanly for WebGL-off, Save-Data, low deviceMemory, and reduced-motion", () => {
    expect(
      resolveFallbackReason(
        { webglSupported: true, saveData: false, deviceMemoryGb: 8, reducedMotion: false },
        false,
      ),
    ).toBeNull();
    expect(
      resolveFallbackReason(
        { webglSupported: false, saveData: false, deviceMemoryGb: 8, reducedMotion: false },
        false,
      ),
    ).toBe("noWebgl");
    expect(
      resolveFallbackReason(
        { webglSupported: true, saveData: true, deviceMemoryGb: 8, reducedMotion: false },
        false,
      ),
    ).toBe("saveData");
    expect(
      resolveFallbackReason(
        { webglSupported: true, saveData: false, deviceMemoryGb: 2, reducedMotion: false },
        false,
      ),
    ).toBe("lowMemory");
    expect(
      resolveFallbackReason(
        { webglSupported: true, saveData: false, deviceMemoryGb: 4, reducedMotion: true },
        false,
      ),
    ).toBe("reducedMotion");
  });

  it("renders 2D SVG cross-section accurately across all 6 soil types", () => {
    const soils: SoilType[] = ["black", "red", "alluvial", "sandy", "laterite", "clay"];
    const { rows, totalDepthCm } = buildHorizonViewModels(SAMPLE_PROFILE);

    for (const soilType of soils) {
      const { unmount } = render(
        <FieldCrossSection2D
          ariaLabel={`2D cutaway ${soilType}`}
          cropId="groundnut"
          onSelectLayer={vi.fn()}
          overlay="moisture"
          profile={{ ...SAMPLE_PROFILE, soil_type: soilType }}
          rows={rows}
          selectedLayerIdx={0}
          showRoots
          soilType={soilType}
          totalDepthCm={totalDepthCm}
        />,
      );
      const svg = screen.getByTestId("soil-2d-svg");
      expect(svg.getAttribute("data-soil")).toBe(soilType);
      expect(svg.textContent).toContain("~115 cm");
      unmount();
    }
  });

  it("shows honesty caption, API-only moisture/temp numbers, and distinguishes measured vs unmeasured soil tests", async () => {
    vi.spyOn(apiClient, "fetchInsights").mockResolvedValue(makeInsightsPayload(SAMPLE_PROFILE));

    const { rerender } = render(
      <FieldCrossSection
        cropDisplayName="Cotton"
        cropName="Cotton"
        dataSaver
        locale="en"
        location={{ state: "Karnataka", district: "Dharwad", lat: 15.46, lon: 75.01 }}
        seasonEnum="kharif"
        soilType="black"
      />,
    );

    expect(screen.getByTestId("cross-section-honesty-caption").textContent).toContain(
      "Illustration. Shapes show your soil type; numbers marked as measured or forecast are real data.",
    );

    await waitFor(() => {
      expect(screen.getByTestId("moisture-hud").textContent).toContain("0.33 / 0.31");
    });

    // Toggle Soil test without user soilTest -> must state typical, not measured
    fireEvent.click(screen.getByRole("button", { name: "Soil test" }));
    expect(screen.getByTestId("topsoil-test-callout").textContent).toContain(
      "Typical for this soil, not measured",
    );

    // Toggle Temperature & open accessible data table -> verify exact API numbers
    fireEvent.click(screen.getByRole("button", { name: "Temperature" }));
    expect(screen.getByTestId("temperature-hud").textContent).toContain("29.4 / 28.8");

    fireEvent.click(screen.getByTestId("toggle-cross-table"));
    const tableWrap = screen.getByTestId("cross-section-table-wrap");
    expect(tableWrap.textContent).toContain("0.33 / 0.31");
    expect(tableWrap.textContent).toContain("29.4 / 28.8");

    // Now pass measured soilTest -> must display Measured values cleanly
    rerender(
      <FieldCrossSection
        cropDisplayName="Cotton"
        cropName="Cotton"
        dataSaver
        locale="en"
        location={{ state: "Karnataka", district: "Dharwad", lat: 15.46, lon: 75.01 }}
        seasonEnum="kharif"
        soilTest={{ ph: 6.4, n_rating: "medium", p_rating: "low", k_rating: "high" }}
        soilType="black"
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Soil test" }));
    const callout = screen.getByTestId("topsoil-test-callout");
    expect(callout.textContent).toContain("Measured");
    expect(callout.textContent).toContain("6.4");
    expect(callout.textContent).toContain("MEDIUM");
  });

  it("shows Unavailable instead of fabricated numbers when API weather layers are empty", async () => {
    vi.spyOn(apiClient, "fetchInsights").mockResolvedValue(
      makeInsightsPayload({
        ...SAMPLE_PROFILE,
        moisture_layers: [],
        temperature_layers: [],
      }),
    );

    render(
      <FieldCrossSection
        cropDisplayName="Rice"
        cropName="Rice"
        dataSaver
        locale="en"
        location={{ state: "Karnataka", district: "Mandya", lat: 12.52, lon: 76.89 }}
        seasonEnum="kharif"
        soilType="red"
      />,
    );

    await waitFor(() => {
      expect(screen.getByTestId("moisture-hud").textContent).toContain("Unavailable");
    });
  });

  it("keeps the lazy FieldCrossSection3D chunk within documented <= 180 KB gzip budget", () => {
    const assetsDir = path.resolve(__dirname, "../../dist/assets");
    if (!fs.existsSync(assetsDir)) return;
    const threeChunk = fs
      .readdirSync(assetsDir)
      .find((f) => /^FieldCrossSection3D-.*\.js$/.test(f));
    // Tree-shaken cleanly when FieldCrossSection is not mounted; enforce budget whenever emitted.
    if (threeChunk) {
      const gzipBytes = zlib.gzipSync(fs.readFileSync(path.join(assetsDir, threeChunk))).length;
      expect(gzipBytes).toBeLessThanOrEqual(180 * 1024);
    }
  });
});
