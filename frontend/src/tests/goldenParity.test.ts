import { describe, expect, it } from "vitest";
import fs from "node:fs";
import path from "node:path";
import { recommendCropsOffline } from "../engine/offlineRecommend";
import type { RecommendRequest } from "../api/types";

interface GoldenCase {
  id: string;
  request: RecommendRequest;
  expect: {
    min_recs: number;
    top_in: string[];
    must_exclude: string[];
    no_strong_match: boolean;
  };
}

const goldenPath = path.resolve(__dirname, "../../../backend/tests/golden.json");
const goldenCases: GoldenCase[] = JSON.parse(fs.readFileSync(goldenPath, "utf-8"));

describe("Golden Cases & Offline Rules Parity", () => {
  it("loads exactly 35 golden test cases", () => {
    expect(goldenCases.length).toBe(35);
  });

  for (const tc of goldenCases) {
    it(`golden case ${tc.id}: matches parity expectations`, () => {
      const res = recommendCropsOffline(tc.request);

      expect(res.recommendations.length).toBeGreaterThanOrEqual(tc.expect.min_recs);
      expect(res.recommendations.length).toBeLessThanOrEqual(3);

      const topCropName = res.recommendations[0]?.name;
      expect(tc.expect.top_in).toContain(topCropName);

      const excludedCrops = res.excluded.map((e) => e.crop.toLowerCase());
      for (const mustEx of tc.expect.must_exclude) {
        expect(excludedCrops).toContain(mustEx.toLowerCase());
      }

      expect(res.no_strong_match).toBe(tc.expect.no_strong_match);
      expect(res.improve.length).toBeGreaterThanOrEqual(1);

      // Parity check for soil test
      if (tc.request.soil_test) {
        const st = tc.request.soil_test;
        let subfactors = 0;
        if (st.ph != null) subfactors++;
        if (st.ec != null) subfactors++;
        if (st.n != null || st.n_rating) subfactors++;
        if (st.p != null || st.p_rating) subfactors++;
        if (st.k != null || st.k_rating) subfactors++;

        if (subfactors >= 2) {
          expect(res.soil_test_effect).toBeTruthy();
          expect(res.soil_test_effect?.length).toBeGreaterThan(0);
          expect(res.ml_used).toBe(false);
        }
      }
    });
  }
});
