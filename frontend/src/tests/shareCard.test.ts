import { describe, expect, it } from "vitest";
import type { InsightsResponse, WeatherResponse } from "../api/types";
import type { UiCropResult } from "../engine/advisor";
import { buildDynamicShareData, buildShareAppUrl } from "../engine/shareCard";
import type { Locale } from "../i18n";

const SAMPLE_CROP: UiCropResult = {
  name: "Jowar",
  local: {
    en: "Jowar",
    kn: "ಜೋಳ",
    hi: "ज्वार",
    te: "జొన్న",
    ta: "சோளம்",
  },
  tone: "crop-jowar",
  score: 4.8,
  fit: "Great match",
  reason: "Drought-tolerant staple for black soils.",
  facts: [],
  why: ["Handles dry spells well in medium rain.", "Strong local market demand."],
  warning: "",
  sowing: [6, 7],
  water: "Low",
  duration: "100-115 d",
  risk: "Low",
};

const SAMPLE_INSIGHTS = {
  price: {
    status: "ok",
    msp_history: [{ year: "2025-26", price: 3699, unit: "qtl" }],
    latest_mandi: {
      status: "ok",
      market: "Kalaburagi",
      modal_price: 3850,
      unit: "qtl",
    },
  },
} as unknown as InsightsResponse;

const SAMPLE_WEATHER = {
  status: "ok",
  latitude: 17.3,
  longitude: 76.8,
  fetched_at: "2026-12-22T02:00:00Z",
  daily: [{ date: "2026-12-22", temp_max_c: 31.4, precipitation_sum_mm: 2.2 }],
} as WeatherResponse;

describe("Dynamic Share Card", () => {
  it("builds a clean HTTPS app deep-link with lang and crop slug (no PII or coordinates)", () => {
    const url = buildShareAppUrl(SAMPLE_CROP, "kn", "https://advisior.pages.dev");
    expect(url).toBe("https://advisior.pages.dev/?lang=kn&crop=jowar");
  });

  it("includes dynamic crop metrics, mandi price, weather, soil test, and app link", () => {
    const data = buildDynamicShareData({
      locale: "en",
      crop: SAMPLE_CROP,
      answers: { soil: "Black", season: "Kharif", rain: "Medium", water: "Rainfed" },
      location: { state: "Karnataka", district: "Kalaburagi", lat: 17.33, lon: 76.83 },
      weatherData: SAMPLE_WEATHER,
      insightsData: SAMPLE_INSIGHTS,
      soilTest: { n: 240, p: 28, k: 210, ph: 6.8 },
    });

    expect(data.scoreOutOf5).toBe(5);
    expect(data.locationLabel).toBe("Kalaburagi, Karnataka");
    expect(data.metrics.length).toBe(3);
    expect(data.liveHighlights.length).toBe(3);
    expect(data.message).toContain("₹3,850/qtl (Kalaburagi)");
    expect(data.message).toContain("31°C · 2 mm");
    expect(data.message).toContain("pH 6.8 · NPK 240/28/210");
    expect(data.message).toContain("https://advisior.pages.dev/?lang=en&crop=jowar");
    // Must not expose raw GPS coordinates
    expect(data.message).not.toContain("17.33");
    expect(data.message).not.toContain("76.83");
  });

  it("localizes option chips and includes app link across all 5 languages", () => {
    const locales: Locale[] = ["en", "kn", "hi", "te", "ta"];
    for (const loc of locales) {
      const data = buildDynamicShareData({
        locale: loc,
        crop: SAMPLE_CROP,
        answers: { soil: "Black", season: "Kharif", rain: "Medium", water: "Rainfed" },
      });
      expect(data.cropDisplay).toBe(SAMPLE_CROP.local[loc]);
      expect(data.appUrl).toContain(`lang=${loc}`);
      expect(data.message).toContain(data.appUrl);
      expect(data.liveHighlights).toEqual([]);
      if (loc !== "en") {
        expect(data.fieldChips.join(" ")).not.toBe("Black Kharif Medium Rainfed");
      }
    }
  });
});
