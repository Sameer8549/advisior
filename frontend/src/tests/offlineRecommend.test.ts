import { describe, expect, it } from "vitest";
import { recommendCropsOffline } from "../engine/offlineRecommend";
import { SUPPORTED_LOCALES } from "../i18n";

describe("recommendCropsOffline", () => {
  it("computes deterministic top 3 crop recommendations from crops.json in all 5 languages", () => {
    for (const locale of SUPPORTED_LOCALES) {
      const res = recommendCropsOffline({
        soil: "black",
        season: "kharif",
        rain: "medium",
        water: "rainfed",
        locale,
      });
      expect(res.recommendations).toHaveLength(3);
      expect(res.rules_version).toContain("offline");
      expect(res.sources[0]?.name).toContain("crops.json (offline)");
      for (const rec of res.recommendations) {
        expect(rec.score).toBeGreaterThanOrEqual(1);
        expect(rec.score).toBeLessThanOrEqual(5);
        expect(rec.local[locale]).toBeTruthy();
        expect(rec.why.length).toBeGreaterThan(0);
      }
      expect(res.excluded.length).toBeGreaterThan(0);
      expect(res.improve.length).toBeGreaterThan(0);
    }
  });
});
