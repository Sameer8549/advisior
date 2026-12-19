import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as apiClient from "../api/client";
import type { InsightsResponse, SoilEstimateResponse } from "../api/types";
import { FitBreakdownSheet } from "../components/FieldSheets";
import { FieldCrossSection } from "../components/soil/FieldCrossSection";
import { QuestionFlowScreen } from "../screens/QuestionFlowScreen";
import { I18N_COPY, type Locale } from "../i18n";

const SAMPLE_ESTIMATE: SoilEstimateResponse = {
  status: "ok",
  notice: "Estimated from a global map, not a lab test",
  lat: 15.4589,
  lon: 75.0078,
  grid_lat: 15.5,
  grid_lon: 75.0,
  distance_km: 4.6,
  grid_resolution_deg: 0.1,
  texture_class: "Clay Loam",
  topsoil_texture_pct: { sand: 37.2, silt: 31.1, clay: 31.7 },
  suggested_soil: "black",
  confidence: "medium",
  confidence_score: 0.68,
  uncertainty_summary: "Global map suggests clay loam soil (mean pH 7.1).",
  alternatives: [
    { soil: "black", score: 0.88, confidence: "high" },
    { soil: "alluvial", score: 0.62, confidence: "medium" },
  ],
  depths: [
    {
      depth_cm: "0-5cm",
      properties: {
        phh2o: { mean: 7.1, q05: 5.0, q95: 8.7, unit: "pH", measured: false },
        soc: { mean: 12.4, q05: 6.0, q95: 22.0, unit: "g/kg", measured: false },
        clay: { mean: 31.7, q05: 19.0, q95: 45.0, unit: "%", measured: false },
        sand: { mean: 37.2, q05: 22.0, q95: 54.0, unit: "%", measured: false },
      },
    },
    {
      depth_cm: "5-15cm",
      properties: {
        phh2o: { mean: 7.2, q05: 5.1, q95: 8.8, unit: "pH", measured: false },
        soc: { mean: 10.1, q05: 5.0, q95: 18.0, unit: "g/kg", measured: false },
        clay: { mean: 33.0, q05: 20.0, q95: 46.0, unit: "%", measured: false },
        sand: { mean: 36.0, q05: 21.0, q95: 52.0, unit: "%", measured: false },
      },
    },
  ],
  attribution: "ISRIC SoilGrids 2.0",
  fetched_at: "2026-12-19T04:00:00Z",
};

describe("SoilGrids Auto-detect & Depth Estimates UI", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("shows Auto-detect suggestion with uncertainty on Q1 without auto-selecting, and applies only after confirmation", async () => {
    const spy = vi.spyOn(apiClient, "fetchSoilEstimate").mockResolvedValue(SAMPLE_ESTIMATE);
    const setAnswers = vi.fn();

    render(
      <QuestionFlowScreen
        answers={{ soil: "", season: "Kharif", rain: "Medium", water: "Rainfed only" }}
        locale="en"
        location={{ state: "Karnataka", district: "Dharwad", lat: 15.4589, lon: 75.0078 }}
        onBack={vi.fn()}
        onReview={vi.fn()}
        setAnswers={setAnswers}
        startStep={0}
      />,
    );

    fireEvent.click(screen.getByTestId("auto-detect-soil-btn"));
    await waitFor(() => {
      expect(screen.getByTestId("soil-estimate-card")).toBeInTheDocument();
    });

    // Never fills answers.soil silently before farmer confirmation
    expect(setAnswers).not.toHaveBeenCalled();
    const cardText = screen.getByTestId("soil-estimate-card").textContent ?? "";
    expect(cardText).toContain("Estimated from a global map, not a lab test");
    expect(cardText).toContain("Clay Loam");
    expect(cardText).toContain("5.0–8.7");

    fireEvent.click(screen.getByTestId("use-suggested-soil-btn"));
    expect(setAnswers).toHaveBeenCalledWith(expect.objectContaining({ soil: "Black / Regur" }));
    spy.mockRestore();
  });

  it("shows honest unavailable message when location is outside SoilGrids coverage", async () => {
    vi.spyOn(apiClient, "fetchSoilEstimate").mockResolvedValue({
      ...SAMPLE_ESTIMATE,
      status: "unavailable",
      suggested_soil: null,
      depths: [],
      detail: "Outside coverage",
    });

    render(
      <QuestionFlowScreen
        answers={{ soil: "", season: "Kharif", rain: "Medium", water: "Rainfed only" }}
        locale="en"
        location={{ state: "Offshore", district: "Arabian Sea", lat: 10.0, lon: 70.0 }}
        onBack={vi.fn()}
        onReview={vi.fn()}
        setAnswers={vi.fn()}
        startStep={0}
      />,
    );

    fireEvent.click(screen.getByTestId("auto-detect-soil-btn"));
    await waitFor(() => {
      expect(screen.getByTestId("soil-estimate-unavailable")).toBeInTheDocument();
    });
  });

  it("renders SoilGrids depth estimates in 3D profile & Breakdown, with measured topsoil override", async () => {
    const insightsWithGlobalMap: InsightsResponse = {
      crop_id: "jowar",
      crop_name: "Jowar",
      state: "Karnataka",
      district: "Dharwad",
      season: "kharif",
      soil: "black",
      fetched_at: "2026-12-19T04:00:00Z",
      rain_history: { status: "ok", season: "kharif", seasons: [] },
      dry_spells: { status: "ok", seasons: [] },
      yield: { status: "unavailable", fallback_reason: "None" },
      price: { status: "ok", msp_history: [] },
      soil_profile: {
        status: "ok",
        soil_type: "black",
        order_label: "Vertisol",
        horizons: [
          { horizon: "Ap", depth_cm: "0-20", texture: "Clay", colour: "Dark", drainage: "Slow" },
        ],
        moisture_layers: [],
        temperature_layers: [],
        soilgrids_depths: [
          {
            depth_cm: "0-5cm",
            properties: {
              phh2o: { mean: 6.1, q05: null, q95: null, unit: "pH", measured: true },
              soc: { mean: 9.0, q05: null, q95: null, unit: "g/kg", measured: true },
              clay: { mean: 31.7, q05: 19.0, q95: 45.0, unit: "%", measured: false },
              sand: { mean: 37.2, q05: 22.0, q95: 54.0, unit: "%", measured: false },
            },
          },
          {
            depth_cm: "30-60cm",
            properties: {
              phh2o: { mean: 7.4, q05: 5.2, q95: 8.9, unit: "pH", measured: false },
              soc: { mean: 6.2, q05: 3.1, q95: 11.4, unit: "g/kg", measured: false },
              clay: { mean: 36.0, q05: 22.0, q95: 50.0, unit: "%", measured: false },
              sand: { mean: 33.0, q05: 20.0, q95: 48.0, unit: "%", measured: false },
            },
          },
        ],
      },
      takeaways: [],
      provenance: [],
    };

    const insSpy = vi.spyOn(apiClient, "fetchInsights").mockResolvedValue(insightsWithGlobalMap);

    // 1. Check 3D/2D FieldCrossSection depth panel
    render(
      <FieldCrossSection
        cropDisplayName="Jowar"
        cropName="Jowar"
        dataSaver
        locale="en"
        location={{ state: "Karnataka", district: "Dharwad", lat: 15.45, lon: 75.0 }}
        seasonEnum="kharif"
        soilTest={{ ph: 6.1, oc: 0.9 }}
        soilType="black"
      />,
    );

    await waitFor(() => {
      expect(screen.getByTestId("soilgrids-depth-panel")).toBeInTheDocument();
    });
    const fcPanelText = screen.getByTestId("soilgrids-depth-panel").textContent ?? "";
    expect(fcPanelText).toContain("Measured topsoil (from your soil test)");
    expect(fcPanelText).toContain("Estimated from a global map, not a lab test");

    cleanup();

    // 2. Check Breakdown Section 1 depth table
    render(
      <FitBreakdownSheet
        answers={{ soil: "Black / Regur", season: "Kharif", rain: "Medium", water: "Rainfed only" }}
        crop={{
          name: "Jowar",
          local: { en: "Jowar", kn: "ಜೋಳ", hi: "ज्वार", te: "జొన్న", ta: "சோளம்" },
          fit: "Very good fit",
          score: 5,
          water: "Low",
          duration: "110 d",
          risk: "Low",
          tone: "tone-green",
          reason: "Fits well.",
          facts: [],
          sowing: [6, 7],
          warning: "",
          why: [],
          breakdown: { final_score: 92, rule_score: 92, factors: [] },
        }}
        insightsData={insightsWithGlobalMap}
        locale="en"
        location={{ state: "Karnataka", district: "Dharwad", lat: 15.45, lon: 75.0 }}
        onClose={vi.fn()}
        soilCard={null}
      />,
    );

    const bdBox = screen.getByTestId("breakdown-soil-depth-box");
    expect(bdBox.textContent).toContain("Measured topsoil (from your soil test)");
    expect(bdBox.textContent).toContain("Estimated from a global map, not a lab test");
    insSpy.mockRestore();
  });

  it("exposes soilAutoDetect strings in all 5 allowed languages only", () => {
    const locales: Locale[] = ["en", "kn", "hi", "te", "ta"];
    for (const loc of locales) {
      expect(I18N_COPY[loc].ux.soilAutoDetect.button.length).toBeGreaterThan(3);
      expect(I18N_COPY[loc].ux.soilAutoDetect.disclaimer.length).toBeGreaterThan(5);
    }
  });
});
