import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { IncomeHistoryBlock } from "../api/types";
import { CompareIncomeBars, IncomeHistoryCard } from "../components/IncomeHistorySection";
import type { UiCropResult } from "../engine/advisor";
import { I18N_COPY } from "../i18n";

const SAMPLE_OK_BLOCK: IncomeHistoryBlock = {
  status: "ok",
  reason: "",
  detail: "",
  scope: "district",
  price_series_used: "msp_history",
  price_type: "MSP",
  price_basis_note: "Ragi (FAQ single grade) MSP directly matches APY grain yield.",
  season_alignment_note: "APY kharif year 2014-15 paired with GoI 2014-15 MSP.",
  year_range: "2005-06..2014-15",
  latest_year: 2014,
  latest_official_yield_year_label: "2014-15",
  base_year_label: "2014-15",
  deflator_name: "WPI All Commodities (Base: 2004-05 = 100)",
  deflator_url: "https://rbi.org.in/",
  seasons_used: 10,
  window_size: 10,
  band_available: true,
  gross_band_per_acre: {
    min_inr: 7200,
    median_inr: 11400,
    max_inr: 15800,
    raw_min_inr: 7243,
    raw_median_inr: 11412,
    raw_max_inr: 15789,
  },
  gross_band_per_ha: {
    min_inr: 17900,
    median_inr: 28200,
    max_inr: 39000,
    raw_min_inr: 17898,
    raw_median_inr: 28200,
    raw_max_inr: 39015,
  },
  costs_included: false,
  cost_concept: "",
  cost_year: null,
  cost_note: "costs_not_included",
  net_band_per_acre: null,
  net_band_per_ha: null,
  latest_reference_msp_year: "2026-27",
  latest_reference_msp_price: 5205,
  latest_reference_msp_type: "MSP",
  series: [
    {
      year: 2014,
      season_label: "2014-15",
      yield_kg_ha: 1820,
      price_inr_per_q: 1550,
      price_type: "MSP",
      nominal_gross_inr_per_ha: 28210,
      nominal_gross_inr_per_acre: 11416,
      wpi_index: 181.2,
      real_gross_inr_per_ha: 28210,
      real_gross_inr_per_acre: 11416,
      cost_inr_per_ha: null,
      cost_inr_per_acre: null,
      net_inr_per_ha: null,
      net_inr_per_acre: null,
    },
  ],
  verification: "TODO-VERIFY",
  source_url: "https://rbi.org.in/",
};

const SAMPLE_COTTON_UNAVAIL: IncomeHistoryBlock = {
  ...SAMPLE_OK_BLOCK,
  status: "unavailable",
  reason: "price_basis_mismatch_lint_vs_kapas",
  band_available: false,
  gross_band_per_acre: null,
  gross_band_per_ha: null,
  latest_reference_msp_price: 8267,
  series: [],
};

const SAMPLE_CROPS: UiCropResult[] = [
  {
    name: "Ragi",
    local: { en: "Ragi", kn: "ರಾಗಿ", hi: "रागी", te: "రాగి", ta: "ராகி" },
    score: 5,
    fit: "Very good fit",
    tone: "crop-ragi",
    water: "Low",
    duration: "105-120 d",
    risk: "Low",
    sowing: [6, 7],
    reason: "",
    why: [],
    warning: "",
    facts: [],
  },
  {
    name: "Maize",
    local: { en: "Maize", kn: "ಮೆಕ್ಕೆಜೋಳ", hi: "मक्का", te: "మొక్కజొన్న", ta: "மக்காச்சோளம்" },
    score: 4,
    fit: "Good fit",
    tone: "crop-maize",
    water: "Medium",
    duration: "90-110 d",
    risk: "Medium",
    sowing: [6, 7],
    reason: "",
    why: [],
    warning: "",
    facts: [],
  },
  {
    name: "Cotton",
    local: { en: "Cotton", kn: "ಹತ್ತಿ", hi: "कपास", te: "పత్తి", ta: "பருத்தி" },
    score: 4,
    fit: "Good fit",
    tone: "crop-cotton",
    water: "Medium",
    duration: "160-190 d",
    risk: "Higher",
    sowing: [6, 7],
    reason: "",
    why: [],
    warning: "",
    facts: [],
  },
];

describe("IncomeHistoryCard & CompareIncomeBars", () => {
  it("renders constant-rupee band, toggles acre/ha, shows full table values, and respects framing rules", () => {
    render(<IncomeHistoryCard block={SAMPLE_OK_BLOCK} locale="en" />);
    const card = screen.getByTestId("breakdown-income-history");
    expect(card.textContent).toContain("What past seasons paid, before average costs");
    expect(card.textContent).toContain("in 2014-15 rupees");
    expect(card.textContent).toContain("₹11,400");
    expect(card.textContent).toContain("Costs not included");
    expect(card.textContent).toContain("Your field may differ.");
    expect(card.textContent).toContain("Latest official district yield: 2014-15");
    expect(card.textContent).toContain("reference only");
    expect(card.textContent).toContain("Expert review pending");
    expect(card.textContent?.toLowerCase()).not.toContain("you will earn");

    // Toggle to per hectare
    fireEvent.click(screen.getByTestId("income-unit-ha"));
    expect(card.textContent).toContain("₹28,200");

    // Open data table -> shows unrounded integer rupee values
    fireEvent.click(screen.getByTestId("income-table-toggle"));
    const table = screen.getByTestId("income-data-table");
    expect(table.textContent).toContain("₹28,210");
  });

  it("shows honest unavailable reason for cotton lint vs kapas mismatch", () => {
    render(<IncomeHistoryCard block={SAMPLE_COTTON_UNAVAIL} locale="en" />);
    expect(screen.getByTestId("income-unavailable-reason").textContent).toContain("kapas");
    expect(screen.getByTestId("income-today-msp-ref").textContent).toContain("8267");
  });

  it("renders CompareIncomeBars on one shared scale across top 3 crops", () => {
    const maizeBlock: IncomeHistoryBlock = {
      ...SAMPLE_OK_BLOCK,
      gross_band_per_acre: {
        min_inr: 10000,
        median_inr: 18000,
        max_inr: 31600,
        raw_min_inr: 10012,
        raw_median_inr: 18040,
        raw_max_inr: 31610,
      },
    };
    render(
      <CompareIncomeBars
        crops={SAMPLE_CROPS}
        locale="en"
        preloadedByCrop={{
          Ragi: SAMPLE_OK_BLOCK,
          Maize: maizeBlock,
          Cotton: SAMPLE_COTTON_UNAVAIL,
        }}
      />,
    );
    const section = screen.getByTestId("compare-income-section");
    const barsWrap = section.querySelector(".compare-income-bars");
    expect(barsWrap?.getAttribute("data-shared-max")).toBe("31600");
    expect(section.textContent).toContain("Costs not included");
    expect(section.textContent).toContain("kapas");

    fireEvent.click(screen.getByTestId("compare-income-table-toggle"));
    expect(screen.getByTestId("compare-income-table").textContent).toContain("₹11,412");
  });

  it("never uses forbidden 'you will earn' phrasing across all 5 languages", () => {
    for (const loc of ["en", "kn", "hi", "te", "ta"] as const) {
      const ti = I18N_COPY[loc].ux.incomeHistory;
      expect(ti.subtitleBeforeCosts.toLowerCase()).not.toContain("you will earn");
      expect(ti.costsNotIncluded.length).toBeGreaterThan(2);
    }
  });
});
