import { describe, expect, it } from "vitest";
import {
  buildCompareRows,
  indicesAtMax,
  indicesAtMin,
  parseDurationMin,
  rankRiskLevel,
  rankWaterNeed,
} from "../engine/compareCrops";
import { I18N_COPY, type Locale } from "../i18n";

const EN_LABELS = {
  rows: I18N_COPY.en.compareRows,
  badges: {
    best: I18N_COPY.en.best,
    lowestWater: I18N_COPY.en.compareBadges.lowestWater,
    shortest: I18N_COPY.en.compareBadges.shortest,
    lowestRisk: I18N_COPY.en.compareBadges.lowestRisk,
  },
};

describe("compareCrops helpers", () => {
  it("parses duration strings cleanly across common formats", () => {
    expect(parseDurationMin("160-190 d")).toBe(160);
    expect(parseDurationMin("120-150 days")).toBe(120);
    expect(parseDurationMin("95–115d")).toBe(95);
    expect(parseDurationMin("105 d")).toBe(105);
    expect(parseDurationMin("  300-365 days ")).toBe(300);
    expect(parseDurationMin("")).toBeNull();
    expect(parseDurationMin("N/A")).toBeNull();
    expect(parseDurationMin(undefined)).toBeNull();
    expect(parseDurationMin(null)).toBeNull();
    expect(parseDurationMin("0 d")).toBeNull();
  });

  it("orders water need and risk case-insensitively and rejects unknown values", () => {
    expect(rankWaterNeed("Low")).toBeLessThan(rankWaterNeed("Medium")!);
    expect(rankWaterNeed("medium")).toBeLessThan(rankWaterNeed("HIGH")!);
    expect(rankWaterNeed("unknown")).toBeNull();
    expect(rankWaterNeed("")).toBeNull();

    expect(rankRiskLevel("Low")).toBeLessThan(rankRiskLevel("Medium")!);
    expect(rankRiskLevel("Medium")).toBeLessThan(rankRiskLevel("Higher")!);
    expect(rankRiskLevel("high")).toBe(rankRiskLevel("Higher"));
    expect(rankRiskLevel("unknown")).toBeNull();
    expect(rankRiskLevel(null)).toBeNull();
  });

  it("highlights all tied extrema and ignores nulls", () => {
    expect(indicesAtMax([82, 91, 91])).toEqual([1, 2]);
    expect(indicesAtMax([null, 4, 4])).toEqual([1, 2]);
    expect(indicesAtMax([null, null])).toEqual([]);

    expect(indicesAtMin([1, 2, 1])).toEqual([0, 2]);
    expect(indicesAtMin([null, 150, 100])).toEqual([2]);
    expect(indicesAtMin([null, Number.NaN])).toEqual([]);
  });

  it("matches the user screenshot crops (Jowar, Cotton, Finger millet) accurately", () => {
    const rows = buildCompareRows(
      [
        {
          fit: "Very good fit",
          score: 4,
          water: "Low",
          duration: "100-120 d",
          risk: "Medium",
          breakdown: { final_score: 88 },
        },
        {
          fit: "Good fit",
          score: 4,
          water: "Medium",
          duration: "160-190 d",
          risk: "Higher",
          breakdown: { final_score: 79 },
        },
        {
          fit: "Good fit",
          score: 4,
          water: "Low",
          duration: "105-120 days",
          risk: "Low",
          breakdown: { final_score: 76 },
        },
      ],
      EN_LABELS,
    );

    const byId = Object.fromEntries(rows.map((r) => [r.id, r]));

    expect(byId.fit.highlightedIndices).toEqual([0]);
    expect(byId.fit.badgeLabel).toBe("Best");

    expect(byId.water.highlightedIndices).toEqual([0, 2]);
    expect(byId.water.badgeLabel).toBe("Lowest water need");

    expect(byId.duration.highlightedIndices).toEqual([0]);
    expect(byId.duration.badgeLabel).toBe("Shortest");

    expect(byId.risk.highlightedIndices).toEqual([2]);
    expect(byId.risk.badgeLabel).toBe("Lowest risk");
  });

  it("handles equal scores using final_score fallback to score and missing values", () => {
    const tied = buildCompareRows(
      [
        { fit: "Good fit", score: 4, water: "", duration: "", risk: "" },
        { fit: "Good fit", score: 4, water: "unknown", duration: "TBD", risk: "unknown" },
        { fit: "Okay fit", score: 3, water: "", duration: "120-150 days", risk: "Medium" },
      ],
      EN_LABELS,
    );

    const byId = Object.fromEntries(tied.map((r) => [r.id, r]));
    expect(byId.fit.highlightedIndices).toEqual([0, 1]);
    expect(byId.water.highlightedIndices).toEqual([]);
    expect(byId.duration.highlightedIndices).toEqual([2]);
    expect(byId.risk.highlightedIndices).toEqual([2]);
  });

  it("provides distinct neutral translated labels across all 5 languages", () => {
    const locales: Locale[] = ["en", "kn", "hi", "te", "ta"];
    for (const loc of locales) {
      const copy = I18N_COPY[loc];
      expect(copy.best.trim().length).toBeGreaterThan(0);
      expect(copy.compareBadges.shortest.trim().length).toBeGreaterThan(0);
      expect(copy.compareBadges.lowestWater.trim().length).toBeGreaterThan(0);
      expect(copy.compareBadges.lowestRisk.trim().length).toBeGreaterThan(0);
      expect(copy.compareBadges.shortest).not.toBe(copy.best);
      expect(copy.compareBadges.lowestWater).not.toBe(copy.best);
      expect(copy.compareBadges.lowestRisk).not.toBe(copy.best);
    }
  });
});
