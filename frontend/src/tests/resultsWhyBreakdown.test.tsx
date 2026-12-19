import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as apiClient from "../api/client";
import type { AdvisorDaysResponse, InsightsResponse, WeatherResponse } from "../api/types";
import type { Answers, FieldLocation, UiCropResult, UiRecommendPayload } from "../engine/advisor";
import {
  buildFriendlySourcesList,
  buildWhatIfHints,
  sanitizeFriendlySourceLabel,
} from "../engine/whyAnalysis";
import { SourcesSheet } from "../components/SourcesSheet";
import { FitBreakdownSheet, WhySheet } from "../components/FieldSheets";
import { HomeScreen } from "../screens/HomeScreen";
import { ResultsScreen } from "../screens/ResultsScreen";

const SAMPLE_LOCATION: FieldLocation = {
  state: "Karnataka",
  district: "Dharwad",
  lat: 15.4589,
  lon: 75.0078,
};

const SAMPLE_ANSWERS: Answers = {
  soil: "Black / Regur",
  season: "Kharif",
  rain: "Medium",
  water: "Rainfed only",
};

const SAMPLE_CROPS: UiCropResult[] = [
  {
    name: "Rice",
    local: { en: "Rice", kn: "ಭತ್ತ", hi: "धान", te: "వరి", ta: "நெல்" },
    fit: "Very good fit",
    score: 4,
    water: "High",
    duration: "120-150 d",
    risk: "Low",
    tone: "tone-green",
    reason: "Good match for season.",
    facts: [{ icon: "calendar", label: "Sowing", value: "Jun-Jul" }],
    sowing: [5, 7],
    warning: "",
    why: ["Good match for season."],
    breakdown: {
      rule_score: 82,
      ml_delta: 0,
      final_score: 82,
      factors: [
        { factor: "soil", weight_pct: 35, match: "best", score_points: 30, max_points: 35 },
        { factor: "season", weight_pct: 30, match: "best", score_points: 28, max_points: 30 },
        { factor: "rain", weight_pct: 20, match: "ok", score_points: 14, max_points: 20 },
        { factor: "water", weight_pct: 15, match: "mismatch", score_points: 10, max_points: 15 },
      ],
    },
  },
  {
    name: "Maize",
    local: { en: "Maize", kn: "ಮೆಕ್ಕೆಜೋಳ", hi: "मक्का", te: "మొక్కజొన్న", ta: "மக்காச்சோளம்" },
    fit: "Good fit",
    score: 4,
    water: "Medium",
    duration: "95-110 d",
    risk: "Low",
    tone: "tone-gold",
    reason: "Solid kharif crop.",
    facts: [{ icon: "calendar", label: "Sowing", value: "Jun-Jul" }],
    sowing: [5, 7],
    warning: "",
    why: ["Solid kharif crop."],
    breakdown: {
      rule_score: 76,
      ml_delta: 0,
      final_score: 76,
      factors: [
        { factor: "soil", weight_pct: 35, match: "ok", score_points: 25, max_points: 35 },
        { factor: "season", weight_pct: 30, match: "best", score_points: 28, max_points: 30 },
        { factor: "rain", weight_pct: 20, match: "best", score_points: 18, max_points: 20 },
        { factor: "water", weight_pct: 15, match: "ok", score_points: 5, max_points: 15 },
      ],
    },
  },
  {
    name: "Cotton",
    local: { en: "Cotton", kn: "ಹತ್ತಿ", hi: "कपास", te: "పత్తి", ta: "பருத்தி" },
    fit: "Moderate fit",
    score: 3,
    water: "Medium",
    duration: "150-180 d",
    risk: "Medium",
    tone: "tone-plum",
    reason: "Suited to black soil.",
    facts: [{ icon: "calendar", label: "Sowing", value: "Jun-Jul" }],
    sowing: [5, 7],
    warning: "",
    why: ["Suited to black soil."],
    breakdown: {
      rule_score: 64,
      ml_delta: 0,
      final_score: 64,
      factors: [],
    },
  },
];

const SAMPLE_WEATHER: WeatherResponse = {
  status: "ok",
  source: "Open-Meteo",
  fetched_at: new Date().toISOString(),
  cache_age_seconds: 60,
  latitude: 15.45,
  longitude: 75.0,
  daily: [
    { date: "2026-07-01", precipitation_sum_mm: 52, temp_min_c: 22, temp_max_c: 30 },
    { date: "2026-07-02", precipitation_sum_mm: 18, temp_min_c: 22, temp_max_c: 29 },
    { date: "2026-07-03", precipitation_sum_mm: 4, temp_min_c: 23, temp_max_c: 31 },
  ],
};

const SAMPLE_DAYS: AdvisorDaysResponse = {
  status: "ok",
  latitude: 15.45,
  longitude: 75.0,
  source: "Open-Meteo",
  fetched_at: new Date().toISOString(),
  days: [
    {
      date: "2026-07-01",
      precipitation_sum_mm: 52,
      temp_max_c: 30,
      wind_speed_max_kmh: 18,
      soil_moisture_mean: 0.28,
      activities: [
        { action: "sowing", status: "avoid", reason_key: "heavy_rain", reason: "Heavy rain" },
      ],
      alerts: [],
    },
    {
      date: "2026-07-02",
      precipitation_sum_mm: 6,
      temp_max_c: 29,
      wind_speed_max_kmh: 12,
      soil_moisture_mean: 0.24,
      activities: [{ action: "sowing", status: "good", reason_key: "good", reason: "Warm soil" }],
      alerts: [],
    },
  ],
};

const SAMPLE_INSIGHTS: InsightsResponse = {
  crop_id: "rice",
  crop_name: "Rice",
  state: "Karnataka",
  district: "Dharwad",
  season: "kharif",
  soil: "black",
  fetched_at: new Date().toISOString(),
  rain_history: {
    status: "ok",
    season: "kharif",
    mean_mm: 780,
    adequacy: { adequate_seasons: 11, short_seasons: 3, excess_seasons: 1, total_seasons: 15 },
    crop_need_mm: { min_mm: 650, max_mm: 1100, verification: "TODO-VERIFY" },
    seasons: [
      { year: 2021, total_mm: 720, adequacy: "adequate" },
      { year: 2022, total_mm: 840, adequacy: "adequate" },
      { year: 2023, total_mm: 540, adequacy: "short" },
    ],
    monthly: Array.from({ length: 12 }, (_, idx) => {
      const m = idx + 1;
      const base = m >= 6 && m <= 10 ? 180 : 25;
      return {
        month: m,
        mean_mm: base,
        wet_years: m >= 6 && m <= 10 ? 15 : 4,
        total_years: 15,
        years: [
          { year: 2021, total_mm: base - 20 },
          { year: 2022, total_mm: base + 35 },
          { year: 2023, total_mm: base - 10 },
        ],
      };
    }),
  },
  dry_spells: {
    status: "ok",
    tolerance_days: 10,
    exceeded_seasons: 2,
    total_seasons: 15,
    tolerance_verification: "TODO-VERIFY",
    seasons: [
      { year: 2021, max_consecutive_dry_days: 7, exceeded_tolerance: false },
      { year: 2022, max_consecutive_dry_days: 14, exceeded_tolerance: true },
    ],
  },
  yield: {
    status: "ok",
    scope: "district",
    normalized_state: "Karnataka",
    normalized_district: "Dharwad",
    latest_year: { year: 2022, yield_kg_ha: 2490, area_ha: 15000, production_tonnes: 37350 },
    moving_avg_5y_kg_ha: 2450,
    linear_trend_pct_per_year: 2.1,
    n_years: 12,
    variability_cv_pct: 9.4,
    spearman_vs_rain: {
      rho: 0.62,
      n: 12,
      label: "association, not cause",
      note: "association, not cause",
    },
    series: [
      { year: 2020, area_ha: 14500, production_tonnes: 32045, yield_kg_ha: 2210 },
      { year: 2021, area_ha: 14800, production_tonnes: 34780, yield_kg_ha: 2350 },
      { year: 2022, area_ha: 15000, production_tonnes: 37350, yield_kg_ha: 2490 },
    ],
  },
  price: {
    status: "ok",
    msp_history: [
      { year: "2023-24", price: 2183, unit: "q" },
      { year: "2024-25", price: 2300, unit: "q" },
    ],
    msp_verification: "TODO-VERIFY",
    latest_mandi: {
      status: "ok",
      market: "Hubli",
      district: "Dharwad",
      arrival_date: "2026-12-12",
      modal_price: 2650,
      unit: "q",
      fetched_at: new Date().toISOString(),
    },
  },
  soil_profile: {
    status: "ok",
    soil_type: "black",
    typical_label: "Typical black clay profile",
    crop_root_depth_cm: { min: 45, max: 85, typical: 65, verification: "TODO-VERIFY" },
    horizons: [
      {
        horizon: "Ap",
        depth_cm: "0-25 cm",
        texture: "Clay loam",
        colour: "#2f2a28",
        drainage: "Moderate",
      },
      {
        horizon: "Bw",
        depth_cm: "25-80 cm",
        texture: "Heavy clay",
        colour: "#1f1b19",
        drainage: "Slow",
      },
    ],
    moisture_layers: [
      {
        depth_cm: "0-1 cm",
        variable: "soil_moisture_0_to_1cm",
        current: 0.24,
        mean_7d: 0.22,
        unit: "m3/m3",
      },
      {
        depth_cm: "1-3 cm",
        variable: "soil_moisture_1_to_3cm",
        current: 0.27,
        mean_7d: 0.25,
        unit: "m3/m3",
      },
    ],
    temperature_layers: [
      {
        depth_cm: "0-6 cm",
        variable: "soil_temperature_0cm",
        current: 27.5,
        mean_7d: 26.8,
        unit: "C",
      },
      {
        depth_cm: "6-18 cm",
        variable: "soil_temperature_6cm",
        current: 25.4,
        mean_7d: 25.0,
        unit: "C",
      },
    ],
  },
  takeaways: [
    { key: "rain_adequate_seasons", params: { adequate: 11, total: 15 }, severity: "info" },
  ],
  provenance: [
    {
      id: "om-archive",
      label_key: "provenance_open_meteo_archive",
      period: "1996-2025",
      licence: "CC BY 4.0",
      fetched_at: new Date().toISOString(),
      status: "cached",
      url: "https://open-meteo.com",
    },
    {
      id: "agmarknet",
      label_key: "provenance_datagovin_agmarknet",
      period: "Daily arrivals",
      licence: "GODL India",
      fetched_at: new Date().toISOString(),
      status: "live",
      url: "https://data.gov.in",
    },
    {
      id: "crop-rules",
      label_key: "provenance_crop_agronomy_rules",
      period: "Regional baselines",
      licence: "Curated agronomy benchmarks",
      fetched_at: "",
      status: "expert_review_pending",
      url: "https://icar.org.in",
    },
  ],
};

describe("Prompt 16 UI Audit — Home, Results, Sources, Why & Breakdown", () => {
  it("renders Home cleanly without notice/offline banners, opens connection popover, and only marks stale cards", () => {
    const { container, rerender } = render(
      <HomeScreen
        isOnline
        languageLabel="English"
        location={SAMPLE_LOCATION}
        locale="en"
        onFields={vi.fn()}
        onLanguage={vi.fn()}
        onOpenAsk={vi.fn()}
        onOpenDays={vi.fn()}
        onOpenMandi={vi.fn()}
        onOpenPlanner={vi.fn()}
        onQuestions={vi.fn()}
        onScan={vi.fn()}
        onSettings={vi.fn()}
        outlookData={null}
        season="Kharif"
        weatherCacheAgeSeconds={120}
        weatherData={SAMPLE_WEATHER}
        weatherLoading={false}
      />,
    );

    expect(container.querySelector(".ai-notice-banner")).toBeNull();
    expect(container.querySelector(".offline-mode-strip")).toBeNull();
    expect(screen.queryByTestId("home-card-stale-line")).toBeNull();

    fireEvent.click(screen.getByTestId("home-connection-dot"));
    expect(screen.getByTestId("home-connection-popover")).toHaveTextContent("Online");

    fireEvent.click(screen.getByTestId("home-more-btn"));
    expect(screen.getByTestId("home-more-drawer")).toBeInTheDocument();

    rerender(
      <HomeScreen
        isOnline={false}
        languageLabel="English"
        location={SAMPLE_LOCATION}
        locale="en"
        onFields={vi.fn()}
        onLanguage={vi.fn()}
        onOpenAsk={vi.fn()}
        onOpenDays={vi.fn()}
        onOpenMandi={vi.fn()}
        onOpenPlanner={vi.fn()}
        onQuestions={vi.fn()}
        onScan={vi.fn()}
        onSettings={vi.fn()}
        outlookData={null}
        season="Kharif"
        weatherCacheAgeSeconds={7200}
        weatherData={SAMPLE_WEATHER}
        weatherLoading={false}
      />,
    );
    expect(screen.getByTestId("home-card-stale-line")).toHaveTextContent(/Updated/i);
  });

  it("sanitizes internal filenames and renders SourcesSheet without exposing crops.json or version numbers", () => {
    const cleaned = sanitizeFriendlySourceLabel("data/crops.json · v2.1.0", "Regional Rules", "en");
    expect(cleaned).toBe("Regional Rules");
    expect(cleaned).not.toMatch(/\.json|v2\./);
    expect(sanitizeFriendlySourceLabel("provenance_open_meteo_archive", "Fallback", "en")).toBe(
      "Open-Meteo 30-Year Rainfall Archive",
    );

    const sources = buildFriendlySourcesList({
      insights: SAMPLE_INSIGHTS,
      weather: SAMPLE_WEATHER,
      weatherFetchedAt: SAMPLE_WEATHER.fetched_at,
      weatherCached: false,
      rulesTodoVerify: true,
      locale: "en",
    });
    render(<SourcesSheet locale="en" onClose={vi.fn()} sources={sources} />);

    const listText = screen.getByTestId("sources-sheet-list").textContent ?? "";
    expect(listText).toContain("Open-Meteo 30-Year Rainfall Archive");
    expect(listText).toContain("Expert review pending");
    expect(listText).toContain("Live");
    expect(listText).not.toMatch(/crops\.json|rules\.db|\.json|provenance_/i);
  });

  it("renders ResultsScreen with top switcher tabs, 5 furrows, and at most 3 insights chips", async () => {
    const payload: UiRecommendPayload = {
      recommendations: SAMPLE_CROPS,
      excluded: [],
      improve: [],
      no_strong_match: false,
      ml_used: false,
      rules_version: "1",
      sources: [],
    };
    const recSpy = vi.spyOn(apiClient, "fetchRecommend").mockResolvedValue(payload);
    const insSpy = vi.spyOn(apiClient, "fetchInsights").mockResolvedValue(SAMPLE_INSIGHTS);

    const { container } = render(
      <ResultsScreen
        answers={SAMPLE_ANSWERS}
        daysData={SAMPLE_DAYS}
        locale="en"
        location={SAMPLE_LOCATION}
        onBack={vi.fn()}
        onOpenAsk={vi.fn()}
        onOpenScan={vi.fn()}
        soilCard={null}
        weatherData={SAMPLE_WEATHER}
      />,
    );

    await waitFor(() => {
      expect(screen.getByTestId("results-counter")).toHaveTextContent("1 of 3");
    });

    expect(container.querySelector(".crop-dots")).toBeNull();
    expect(container.querySelectorAll("[data-furrow-factor]")).toHaveLength(5);

    await waitFor(() => {
      const chips = screen
        .getByTestId("results-insights-chips")
        .querySelectorAll(".insights-summary-chip");
      expect(chips.length).toBeGreaterThan(0);
      expect(chips.length).toBeLessThanOrEqual(3);
    });

    fireEvent.click(screen.getByTestId("results-more-btn"));
    expect(screen.getByTestId("results-more-menu")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("results-sources-link"));
    await waitFor(
      () => {
        expect(screen.getByTestId("sources-sheet-list")).toBeInTheDocument();
      },
      { timeout: 5000 },
    );

    recSpy.mockRestore();
    insSpy.mockRestore();
  });

  it("renders WhySheet 5 ordered sections with computed warnings and KCC helpline", () => {
    render(
      <WhySheet
        answers={SAMPLE_ANSWERS}
        crop={SAMPLE_CROPS[0]}
        insightsData={SAMPLE_INSIGHTS}
        locale="en"
        onOpenAsk={vi.fn()}
        onOpenCompare={vi.fn()}
        onOpenShare={vi.fn()}
        onOpenSources={vi.fn()}
        onSave={vi.fn()}
        onToggle={vi.fn()}
        open
        saved={false}
        soilTest={{ ph: 4.5, n_rating: "low" }}
        weatherData={SAMPLE_WEATHER}
      />,
    );

    const content = screen.getByTestId("why-sheet-content").textContent ?? "";
    expect(content).toContain("Why it fits");
    expect(content).toContain("Watch out");
    expect(content).toContain("What would change");
    expect(content).toContain("How sure");
    expect(content).toContain("1800-180-1551");
    expect(screen.getByTestId("why-listen-btn")).toBeInTheDocument();
  });

  it("renders strictly 2 Breakdown sections (factor reason + dynamic filtered graph analysis) and honest empty yield state", () => {
    const noYieldInsights: InsightsResponse = {
      ...SAMPLE_INSIGHTS,
      yield: {
        status: "unavailable",
        fallback_reason: "No district or state APY records exist for this combination.",
      },
    };

    render(
      <FitBreakdownSheet
        answers={SAMPLE_ANSWERS}
        crop={SAMPLE_CROPS[0]}
        daysData={SAMPLE_DAYS}
        insightsData={noYieldInsights}
        locale="en"
        location={SAMPLE_LOCATION}
        onClose={vi.fn()}
        soilCard={null}
        soilTest={{ ph: 6.4, n_rating: "medium", p_rating: "high", k_rating: "low" }}
        weatherData={SAMPLE_WEATHER}
      />,
    );

    // Strictly two sections inside Breakdown, zero legacy Past/Now/Next or 3D cross-section
    const reasonSection = screen.getByTestId("breakdown-reason-section");
    const graphSection = screen.getByTestId("breakdown-graph-section");
    expect(reasonSection).toBeInTheDocument();
    expect(graphSection).toBeInTheDocument();
    expect(screen.queryByTestId("breakdown-panel-past")).toBeNull();
    expect(screen.queryByTestId("breakdown-panel-now")).toBeNull();
    expect(screen.queryByTestId("breakdown-panel-next")).toBeNull();
    expect(screen.queryByTestId("field-cross-section")).toBeNull();

    // Reason section explains fit based on farmer's entries
    expect(reasonSection.textContent).toContain("Why Rice fits your field entries");
    expect(reasonSection.textContent).toContain("soil test");
    expect(reasonSection.textContent).toContain("pH 6.4");

    // Graph section: filter entries and months live on single-line SVG charts
    const analysisEl = screen.getByTestId("breakdown-graph-analysis");
    const initialAnalysis = analysisEl.textContent ?? "";
    expect(initialAnalysis).toContain("Farmer analysis & explanation");
    expect(screen.getByTestId("dynamic-breakdown-svg").querySelector("polyline")).not.toBeNull();

    const julMonthBtn = graphSection.querySelector('[data-filter-month="7"]');
    expect(julMonthBtn).not.toBeNull();
    if (julMonthBtn) fireEvent.click(julMonthBtn);
    expect(analysisEl.textContent).toContain("In Jul");

    const lowRainBtn = graphSection.querySelector('[data-filter-rain="low"]');
    expect(lowRainBtn).not.toBeNull();
    if (lowRainBtn) {
      fireEvent.click(lowRainBtn);
    }
    expect(analysisEl.textContent).not.toBe(initialAnalysis);

    // Switch to Rainfall: single-line Jan-Dec curve + single-month year trend + table toggle
    const rainMetricBtn = graphSection.querySelector('[data-graph-metric="rainfall"]');
    expect(rainMetricBtn).not.toBeNull();
    if (rainMetricBtn) fireEvent.click(rainMetricBtn);
    expect(screen.getByTestId("dynamic-breakdown-svg").querySelector("polyline")).not.toBeNull();
    expect(analysisEl.textContent).toContain("In Jul over 3 years");

    const allMonthsBtn = graphSection.querySelector('[data-filter-month="all"]');
    if (allMonthsBtn) fireEvent.click(allMonthsBtn);
    expect(analysisEl.textContent).toContain("Peak rainfall arrives");

    const fiveYrBtn = graphSection.querySelector('[data-graph-window="5y"]');
    expect(fiveYrBtn).not.toBeNull();
    if (fiveYrBtn) fireEvent.click(fiveYrBtn);

    const tableBtn = screen.getByTestId("graph-table-toggle");
    fireEvent.click(tableBtn);
    expect(graphSection.querySelector("table.cross-section-table")).not.toBeNull();

    // Switch to Yield filter: honest unavailable reason shown
    const yieldMetricBtn = graphSection.querySelector('[data-graph-metric="yield"]');
    expect(yieldMetricBtn).not.toBeNull();
    if (yieldMetricBtn) fireEvent.click(yieldMetricBtn);
    expect(analysisEl.textContent).toContain(
      "No district or state APY records exist for this combination.",
    );

    // Switch to Price filter
    const priceMetricBtn = graphSection.querySelector('[data-graph-metric="price"]');
    expect(priceMetricBtn).not.toBeNull();
    if (priceMetricBtn) fireEvent.click(priceMetricBtn);
    expect(screen.getByTestId("dynamic-breakdown-svg").querySelector("polyline")).not.toBeNull();
  });

  it("computes what-if suggestions in under 50 ms", () => {
    const t0 = performance.now();
    const hints = buildWhatIfHints({
      crop: SAMPLE_CROPS[0],
      answers: SAMPLE_ANSWERS,
      soilTest: null,
      locale: "en",
    });
    const elapsedMs = performance.now() - t0;
    expect(hints.length).toBeGreaterThan(0);
    expect(elapsedMs).toBeLessThan(50);
  });

  it("renders Season Risk card cleanly for ok (display-only) and abstained states", () => {
    const withRiskOk: InsightsResponse = {
      ...SAMPLE_INSIGHTS,
      season_risk: {
        status: "ok",
        reason: "",
        probability_below_normal: 0.34,
        predicted_anomaly_pct: -6.2,
        risk_level: "moderate",
        uncertainty_low: 0.14,
        uncertainty_high: 0.54,
        reference_year: 2014,
        model_name: "hist_gradient_boosting",
        model_version: "1.0.0",
        display_only: true,
        beats_baselines_both_validations: false,
        drivers: [
          {
            feature: "temp_anom_c",
            value: 0.8,
            direction: "increases_risk",
            impact: 0.25,
            label_key: "temp_anomaly",
          },
          {
            feature: "rain_anom_pct",
            value: 14.0,
            direction: "decreases_risk",
            impact: 0.18,
            label_key: "rain_anomaly",
          },
        ],
      },
    };
    const { rerender } = render(
      <FitBreakdownSheet
        answers={SAMPLE_ANSWERS}
        crop={SAMPLE_CROPS[0]}
        insightsData={withRiskOk}
        locale="en"
        location={SAMPLE_LOCATION}
        onClose={vi.fn()}
        soilCard={null}
        weatherData={SAMPLE_WEATHER}
      />,
    );
    const card = screen.getByTestId("breakdown-season-risk-card");
    expect(card.textContent).toContain("34%");
    expect(card.textContent).toContain("14% – 54%");
    expect(card.textContent).toContain("Display only");
    expect(card.textContent).toContain("Heat vs normal");
    expect(card.textContent).toContain("Rain vs normal");

    const withRiskAbstained: InsightsResponse = {
      ...SAMPLE_INSIGHTS,
      season_risk: {
        status: "abstained",
        reason: "outside_trained_states",
        probability_below_normal: null,
        predicted_anomaly_pct: null,
        risk_level: null,
        uncertainty_low: null,
        uncertainty_high: null,
        reference_year: null,
        model_name: "hist_gradient_boosting",
        model_version: "1.0.0",
        display_only: true,
        beats_baselines_both_validations: false,
        drivers: [],
      },
    };
    rerender(
      <FitBreakdownSheet
        answers={SAMPLE_ANSWERS}
        crop={SAMPLE_CROPS[0]}
        insightsData={withRiskAbstained}
        locale="en"
        location={SAMPLE_LOCATION}
        onClose={vi.fn()}
        soilCard={null}
        weatherData={SAMPLE_WEATHER}
      />,
    );
    expect(screen.getByTestId("breakdown-season-risk-card").textContent).toContain(
      "outside the trained data",
    );
  });
});
