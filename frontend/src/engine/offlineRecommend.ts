import cropsData from "../data/crops.json";
import reasonsData from "../data/reasons.json";
import thresholdsData from "../data/soil_test_thresholds.json";
import type { Locale } from "../i18n";
import type {
  RainLevel,
  RecommendRequest,
  Season,
  SoilTest,
  SoilTestEffect,
  SoilType,
  WaterSource,
} from "../api/types";
import type { UiCropResult, UiRecommendPayload } from "./advisor";

export type NutrientRating = "low" | "medium" | "high";

type RawFactorSpec = {
  best: string[];
  ok: string[];
  verification?: string;
  source?: string;
};

type RawCropEntry = {
  id: string;
  name: string;
  names: Record<string, string>;
  tone: string;
  verification?: string;
  source?: string;
  soil: RawFactorSpec;
  season: RawFactorSpec;
  rain: RawFactorSpec;
  water: RawFactorSpec;
  sowing_months: Record<string, { range: number[]; label: string }>;
  duration_days: { min: number; max: number; display: string; harvest: string };
  water_need: string;
  risk: string;
  cautions: Record<string, string>;
  preferred_ph_min?: number;
  preferred_ph_max?: number;
  salinity_tolerance_ec_max?: number;
  nutrient_demand?: Record<string, string>;
};

const WEIGHTS = {
  soil: 0.35,
  season: 0.3,
  rain: 0.2,
  water: 0.15,
} as const;

const WEIGHTS_WITH_TEST = {
  soil: 0.2,
  season: 0.25,
  rain: 0.15,
  water: 0.1,
  soil_test: 0.3,
} as const;

const RATING_ORDER: Record<string, number> = { low: 1, medium: 2, high: 3 };
const NUTRIENT_NAMES: Record<string, string> = {
  n: "Nitrogen (N)",
  p: "Phosphorus (P)",
  k: "Potassium (K)",
};

export const OFFLINE_CROP_IDS: string[] = (cropsData.crops as RawCropEntry[]).map((c) => c.id);
export const OFFLINE_RULES_VERSION: string = String(cropsData.rules_version || "offline");

function scoreFactor(value: string, spec: RawFactorSpec): [number, "best" | "ok" | "mismatch"] {
  if (spec.best.includes(value)) return [1.0, "best"];
  if (spec.ok.includes(value)) return [0.5, "ok"];
  return [0.0, "mismatch"];
}

function mapFitScore(score: number): number {
  if (score >= 90) return 5;
  if (score >= 75) return 4;
  if (score >= 60) return 3;
  if (score >= 40) return 2;
  return 1;
}

function formatTemplate(template: string, vars: Record<string, string | number>): string {
  return template.replace(/\{([a-zA-Z0-9_]+)\}/g, (_, key: string) =>
    key in vars ? String(vars[key]) : "",
  );
}

export function countSoilTestSubfactors(soilTest?: SoilTest | null): number {
  if (!soilTest) return 0;
  let count = 0;
  if (soilTest.ph != null) count++;
  if (soilTest.ec != null) count++;
  if (soilTest.n != null || soilTest.n_rating != null) count++;
  if (soilTest.p != null || soilTest.p_rating != null) count++;
  if (soilTest.k != null || soilTest.k_rating != null) count++;
  return count;
}

export function deriveNutrientRatings(
  soilTest: SoilTest,
  thresholds: any,
): Record<string, NutrientRating | null> {
  const primary = thresholds?.primary_nutrients || {};
  const ratings: Record<string, NutrientRating | null> = {};
  const defs = [
    ["n", 280.0, 560.0],
    ["p", 23.0, 56.0],
    ["k", 140.0, 280.0],
  ] as const;

  for (const [nutrient, defaultLow, defaultMed] of defs) {
    const explicitRating = soilTest[`${nutrient}_rating` as keyof SoilTest] as
      | NutrientRating
      | undefined;
    if (explicitRating === "low" || explicitRating === "medium" || explicitRating === "high") {
      ratings[nutrient] = explicitRating;
      continue;
    }
    const numVal = soilTest[nutrient as keyof SoilTest];
    if (typeof numVal === "number") {
      const spec = primary[nutrient] || {};
      const lowMax = Number(spec.low_max ?? defaultLow);
      const medMax = Number(spec.medium_max ?? defaultMed);
      if (numVal < lowMax) {
        ratings[nutrient] = "low";
      } else if (numVal <= medMax) {
        ratings[nutrient] = "medium";
      } else {
        ratings[nutrient] = "high";
      }
    } else {
      ratings[nutrient] = null;
    }
  }
  return ratings;
}

export function evaluateCropSoilTest(
  crop: RawCropEntry,
  soilTest: SoilTest,
  thresholds: any,
  reasons: any,
  locale: string = "en",
): [number, "best" | "ok" | "mismatch", string[], string[]] {
  const locMap = reasons?.locales as Record<string, any> | undefined;
  const loc = (locMap && locMap[locale]) || reasons;
  const templates = loc?.soil_test_reasons || reasons?.soil_test_reasons || {};
  const cropDisplay = (locale !== "en" ? crop.names[locale] : crop.name) || crop.name;

  const scores: number[] = [];
  const reasonKeys: string[] = [];
  const reasonTexts: string[] = [];

  // 1. pH evaluation
  if (soilTest.ph != null) {
    const ph = Math.round(Number(soilTest.ph) * 10) / 10;
    const minPh = Number(crop.preferred_ph_min ?? 6.0);
    const maxPh = Number(crop.preferred_ph_max ?? 7.5);
    if (ph >= minPh && ph <= maxPh) {
      scores.push(1.0);
      reasonKeys.push("ph_optimal");
      if (templates.ph_optimal) {
        reasonTexts.push(
          formatTemplate(templates.ph_optimal, { ph, min: minPh, max: maxPh, crop: cropDisplay }),
        );
      }
    } else if (ph < minPh) {
      scores.push(ph >= minPh - 0.5 ? 0.5 : 0.0);
      reasonKeys.push("ph_low");
      if (templates.ph_low) {
        reasonTexts.push(
          formatTemplate(templates.ph_low, { ph, min: minPh, max: maxPh, crop: cropDisplay }),
        );
      }
    } else {
      scores.push(ph <= maxPh + 0.5 ? 0.5 : 0.0);
      reasonKeys.push("ph_high");
      if (templates.ph_high) {
        reasonTexts.push(
          formatTemplate(templates.ph_high, { ph, min: minPh, max: maxPh, crop: cropDisplay }),
        );
      }
    }
  }

  // 2. EC (Salinity) evaluation
  if (soilTest.ec != null) {
    const ec = Math.round(Number(soilTest.ec) * 10) / 10;
    const maxEc = Number(crop.salinity_tolerance_ec_max ?? 2.0);
    if (ec <= maxEc) {
      scores.push(1.0);
      reasonKeys.push("salinity_ok");
      if (templates.salinity_ok) {
        reasonTexts.push(
          formatTemplate(templates.salinity_ok, { ec, max: maxEc, crop: cropDisplay }),
        );
      }
    } else if (ec <= maxEc + 1.0) {
      scores.push(0.5);
      reasonKeys.push("salinity_high");
      if (templates.salinity_high) {
        reasonTexts.push(
          formatTemplate(templates.salinity_high, { ec, max: maxEc, crop: cropDisplay }),
        );
      }
    } else {
      scores.push(0.0);
      reasonKeys.push("salinity_high");
      if (templates.salinity_high) {
        reasonTexts.push(
          formatTemplate(templates.salinity_high, { ec, max: maxEc, crop: cropDisplay }),
        );
      }
    }
  }

  // 3. Primary nutrients (N, P, K)
  const derived = deriveNutrientRatings(soilTest, thresholds);
  const cropDemand = crop.nutrient_demand || {};
  for (const nutrient of ["n", "p", "k"] as const) {
    const soilRating = derived[nutrient];
    if (!soilRating) continue;
    const demand = String(cropDemand[nutrient] || "medium").toLowerCase();
    const soilLvl = RATING_ORDER[soilRating] ?? 2;
    const demandLvl = RATING_ORDER[demand] ?? 2;
    const nutName = NUTRIENT_NAMES[nutrient] || nutrient.toUpperCase();

    if (soilLvl >= demandLvl) {
      scores.push(1.0);
      reasonKeys.push("nutrient_demand_met");
      if (templates.nutrient_demand_met) {
        reasonTexts.push(
          formatTemplate(templates.nutrient_demand_met, {
            nutrient: nutName,
            rating: soilRating,
            demand,
            crop: cropDisplay,
          }),
        );
      }
    } else if (demandLvl - soilLvl === 1) {
      scores.push(0.5);
      reasonKeys.push("nutrient_deficient");
      if (templates.nutrient_deficient) {
        reasonTexts.push(
          formatTemplate(templates.nutrient_deficient, {
            nutrient: nutName,
            rating: soilRating,
            demand,
            crop: cropDisplay,
          }),
        );
      }
    } else {
      scores.push(0.0);
      reasonKeys.push("nutrient_deficient");
      if (templates.nutrient_deficient) {
        reasonTexts.push(
          formatTemplate(templates.nutrient_deficient, {
            nutrient: nutName,
            rating: soilRating,
            demand,
            crop: cropDisplay,
          }),
        );
      }
    }
  }

  const avgScore = scores.length > 0 ? scores.reduce((a, b) => a + b, 0) / scores.length : 1.0;
  const tier = avgScore >= 0.8 ? "best" : avgScore >= 0.5 ? "ok" : "mismatch";
  return [Math.round(avgScore * 1000) / 1000, tier, reasonKeys, reasonTexts];
}

type LocaleReasons = {
  fit_labels: Record<string, string>;
  rain_descriptions: Record<string, string>;
  labels: {
    soil: Record<string, string>;
    season: Record<string, string>;
    rain: Record<string, string>;
    water: Record<string, string>;
  };
  facts: { sow: string; harvest: string; water: string };
  summary: string;
  why_factors: {
    soil: { best: string; ok: string };
    season: { best: string; ok: string };
    rain: { best: string; ok: string };
    water: { best: string; ok: string };
  };
  excluded: Record<string, string>;
  improve: {
    water_upgrade: string;
    season_switch: string;
    soil_card_tip: string;
    drainage_tip: string;
  };
};

function evaluateCandidates(
  soil: SoilType,
  season: Season,
  rain: RainLevel,
  water: WaterSource,
  soilTest?: SoilTest | null,
  thresholds?: any,
  reasons?: any,
  locale: string = "en",
) {
  const crops = cropsData.crops as RawCropEntry[];
  const eligible: Array<{
    crop: RawCropEntry;
    ruleScore: number;
    fitScore: number;
    factors: Record<
      "soil" | "season" | "rain" | "water" | "soil_test",
      [number, "best" | "ok" | "mismatch"]
    >;
    soilTestReasons?: string[];
    soilTestReasonsText?: string[];
  }> = [];
  const seasonExcluded: Array<{
    crop: RawCropEntry;
    factors: Record<
      "soil" | "season" | "rain" | "water" | "soil_test",
      [number, "best" | "ok" | "mismatch"]
    >;
  }> = [];

  const subfactorCount = countSoilTestSubfactors(soilTest);
  const soilTestActive = subfactorCount >= 2;

  for (const crop of crops) {
    const factors: Record<
      "soil" | "season" | "rain" | "water" | "soil_test",
      [number, "best" | "ok" | "mismatch"]
    > = {
      soil: scoreFactor(soil, crop.soil),
      season: scoreFactor(season, crop.season),
      rain: scoreFactor(rain, crop.rain),
      water: scoreFactor(water, crop.water),
      soil_test: [1.0, "best"],
    };

    let soilTestReasons: string[] = [];
    let soilTestReasonsText: string[] = [];

    if (factors.season[0] === 0) {
      seasonExcluded.push({ crop, factors });
      continue;
    }

    let raw: number;
    if (soilTestActive && soilTest) {
      const [stScore, stTier, stKeys, stTexts] = evaluateCropSoilTest(
        crop,
        soilTest,
        thresholds,
        reasons,
        locale,
      );
      factors.soil_test = [stScore, stTier];
      soilTestReasons = stKeys;
      soilTestReasonsText = stTexts;
      raw =
        100 *
        (WEIGHTS_WITH_TEST.soil * factors.soil[0] +
          WEIGHTS_WITH_TEST.season * factors.season[0] +
          WEIGHTS_WITH_TEST.rain * factors.rain[0] +
          WEIGHTS_WITH_TEST.water * factors.water[0] +
          WEIGHTS_WITH_TEST.soil_test * factors.soil_test[0]);
    } else {
      raw =
        100 *
        (WEIGHTS.soil * factors.soil[0] +
          WEIGHTS.season * factors.season[0] +
          WEIGHTS.rain * factors.rain[0] +
          WEIGHTS.water * factors.water[0]);
    }

    const ruleScore = Math.round(raw * 100) / 100;
    eligible.push({
      crop,
      ruleScore,
      fitScore: mapFitScore(ruleScore),
      factors,
      soilTestReasons,
      soilTestReasonsText,
    });
  }

  eligible.sort((a, b) => b.ruleScore - a.ruleScore || a.crop.id.localeCompare(b.crop.id));
  return { eligible, seasonExcluded };
}

const SOIL_ALIASES: Record<string, SoilType> = {
  black: "black",
  "black soil": "black",
  "black / regur": "black",
  regur: "black",
  red: "red",
  "red soil": "red",
  alluvial: "alluvial",
  "alluvial soil": "alluvial",
  sandy: "sandy",
  "sandy soil": "sandy",
  laterite: "laterite",
  "laterite soil": "laterite",
  clay: "clay",
  "clay soil": "clay",
};

const SEASON_ALIASES: Record<string, Season> = {
  kharif: "kharif",
  rabi: "rabi",
  zaid: "zaid",
};

const RAIN_ALIASES: Record<string, RainLevel> = {
  low: "low",
  "low (<400mm)": "low",
  "below 400 mm": "low",
  medium: "medium",
  "medium (400-800)": "medium",
  "400 - 800 mm": "medium",
  high: "high",
  "high (>800)": "high",
  "above 800 mm": "high",
};

const WATER_ALIASES: Record<string, WaterSource> = {
  rainfed: "rainfed",
  "rainfed only": "rainfed",
  borewell: "borewell",
  canal: "canal",
  tank: "tank",
  "tank or pond": "tank",
  drip: "drip",
  "drip or sprinkler": "drip",
};

export function recommendCropsOffline(req: RecommendRequest): UiRecommendPayload {
  const rawSoil = (req.soil || "").trim().toLowerCase();
  const rawSeason = (req.season || "").trim().toLowerCase();
  const rawRain = (req.rain || "").trim().toLowerCase();
  const rawWater = (req.water || "").trim().toLowerCase();

  const normSoil = (SOIL_ALIASES[rawSoil] || rawSoil) as SoilType;
  const normSeason = (SEASON_ALIASES[rawSeason] || rawSeason) as Season;
  const normRain = (RAIN_ALIASES[rawRain] || rawRain) as RainLevel;
  const normWater = (WATER_ALIASES[rawWater] || rawWater) as WaterSource;

  const locale = (req.locale || "en") as Locale;
  const locMap = reasonsData.locales as unknown as Record<string, LocaleReasons>;
  const locReasons = locMap[locale] || locMap.en;
  const { labels, rain_descriptions: rainDescMap, facts: factsLabels } = locReasons;
  const rainDesc = rainDescMap[normRain] || rainDescMap[req.rain] || req.rain;
  const soilLabel = labels.soil[normSoil] || labels.soil[req.soil] || req.soil;
  const seasonLabel = labels.season[normSeason] || labels.season[req.season] || req.season;
  const rainLabel = labels.rain[normRain] || labels.rain[req.rain] || req.rain;
  const waterLabel = labels.water[normWater] || labels.water[req.water] || req.water;

  const subfactorCount = countSoilTestSubfactors(req.soil_test);
  const soilTestActive = subfactorCount >= 2;

  let eligible: ReturnType<typeof evaluateCandidates>["eligible"];
  let seasonExcluded: ReturnType<typeof evaluateCandidates>["seasonExcluded"];
  let soilTestEffect: SoilTestEffect[] | null = null;

  if (soilTestActive && req.soil_test) {
    const baseEval = evaluateCandidates(normSoil, normSeason, normRain, normWater);
    const origRank = new Map(baseEval.eligible.map((item, idx) => [item.crop.id, idx + 1]));
    const origFit = new Map(baseEval.eligible.map((item) => [item.crop.id, item.fitScore]));
    const origRuleScore = new Map(baseEval.eligible.map((item) => [item.crop.id, item.ruleScore]));

    const withTestEval = evaluateCandidates(
      normSoil,
      normSeason,
      normRain,
      normWater,
      req.soil_test,
      thresholdsData,
      reasonsData,
      locale,
    );
    eligible = withTestEval.eligible;
    seasonExcluded = withTestEval.seasonExcluded;

    soilTestEffect = eligible.map((item, idx) => {
      const cid = item.crop.id;
      const originalRank = origRank.get(cid) ?? idx + 1;
      const originalScore = origFit.get(cid) ?? item.fitScore;
      const originalRule = origRuleScore.get(cid) ?? item.ruleScore;
      return {
        crop_id: cid,
        crop_name: item.crop.name,
        original_rank: originalRank,
        new_rank: idx + 1,
        original_score: originalScore,
        new_score: item.fitScore,
        original_rule_score: originalRule,
        new_rule_score: item.ruleScore,
        score_delta: Math.round((item.ruleScore - originalRule) * 100) / 100,
        reasons: item.soilTestReasons,
        reasons_text: item.soilTestReasonsText,
      };
    });
  } else {
    const evalRes = evaluateCandidates(normSoil, normSeason, normRain, normWater);
    eligible = evalRes.eligible;
    seasonExcluded = evalRes.seasonExcluded;
  }

  const topItems = eligible.slice(0, 3);
  const overflowItems = eligible.slice(3);

  const recommendations: UiCropResult[] = topItems.map((item) => {
    const { crop, ruleScore, fitScore, factors } = item;
    const fitLabel = locReasons.fit_labels[String(fitScore)] || "Good fit";
    const cropDisplay = (locale !== "en" ? crop.names[locale] : crop.name) || crop.name;
    const sowingInfo = crop.sowing_months[normSeason] || Object.values(crop.sowing_months)[0];
    const sowingRange = sowingInfo?.range ?? [5, 7];

    const ctx = {
      crop: cropDisplay,
      soil_cap: soilLabel.charAt(0).toUpperCase() + soilLabel.slice(1),
      season_label: seasonLabel,
      rain_label: rainLabel,
      rain_desc: rainDesc,
      water_cap: waterLabel.charAt(0).toUpperCase() + waterLabel.slice(1),
    };

    const why: string[] = [];
    for (const key of ["soil", "season", "rain", "water"] as const) {
      const tier = factors[key][1];
      if (tier === "best" || tier === "ok") {
        why.push(formatTemplate(locReasons.why_factors[key][tier], ctx));
      }
    }
    if (why.length === 0) {
      why.push(formatTemplate(locReasons.why_factors.season.ok, ctx));
    }

    const reason = formatTemplate(locReasons.summary, {
      crop: cropDisplay,
      fit_lower: fitLabel.toLowerCase(),
      soil_label: soilLabel,
      season_label: seasonLabel,
      rain_label: rainLabel,
      water_label: waterLabel,
    });

    const factorWeights = soilTestActive
      ? ([
          ["soil", 20],
          ["season", 25],
          ["rain", 15],
          ["water", 10],
          ["soil_test", 30],
        ] as const)
      : ([
          ["soil", 35],
          ["season", 30],
          ["rain", 20],
          ["water", 15],
        ] as const);

    return {
      name: crop.name,
      local: crop.names,
      tone: crop.tone,
      score: fitScore,
      fit: fitLabel,
      reason,
      facts: [
        { icon: "calendar", label: factsLabels.sow, value: sowingInfo?.label ?? "" },
        { icon: "clock", label: factsLabels.harvest, value: crop.duration_days.harvest },
        { icon: "water", label: factsLabels.water, value: crop.water_need },
      ],
      why,
      warning: crop.cautions[locale] || crop.cautions.en,
      sowing: [Number(sowingRange[0] ?? 5), Number(sowingRange[1] ?? 7)],
      water: crop.water_need,
      duration: crop.duration_days.display,
      risk: crop.risk,
      breakdown: {
        rule_score: Number(ruleScore.toFixed(1)),
        ml_delta: 0,
        final_score: Number(ruleScore.toFixed(1)),
        factors: factorWeights.map(([fkey, wpct]) => ({
          factor: fkey,
          weight_pct: wpct,
          match: factors[fkey][1],
          score_points: Number((wpct * factors[fkey][0]).toFixed(1)),
          max_points: wpct,
        })),
      },
    };
  });

  const excluded = [
    ...seasonExcluded.map((item) => {
      const cropDisplay =
        (locale !== "en" ? item.crop.names[locale] : item.crop.name) || item.crop.name;
      const bestSeasons = item.crop.season.best.map((s) => labels.season[s] || s).join(", ");
      return {
        crop: item.crop.id,
        name: item.crop.name,
        reason_code: "season_mismatch",
        reason: formatTemplate(locReasons.excluded.season_mismatch, {
          crop: cropDisplay,
          best_seasons: bestSeasons || "another",
          season_label: seasonLabel,
        }),
      };
    }),
    ...overflowItems.map((item) => {
      const cropDisplay =
        (locale !== "en" ? item.crop.names[locale] : item.crop.name) || item.crop.name;
      const weakestKey = (["soil", "rain", "water"] as const).reduce((minK, k) =>
        item.factors[k][0] < item.factors[minK][0] ? k : minK,
      );
      if (item.factors[weakestKey][0] === 0) {
        const code = `${weakestKey}_mismatch`;
        return {
          crop: item.crop.id,
          name: item.crop.name,
          reason_code: code,
          reason: formatTemplate(locReasons.excluded[code], {
            crop: cropDisplay,
            soil_label: soilLabel,
            rain_label: rainLabel,
            rain_desc: rainDesc,
            water_label: waterLabel,
          }),
        };
      }
      return {
        crop: item.crop.id,
        name: item.crop.name,
        reason_code: "lower_rank",
        reason: formatTemplate(locReasons.excluded.lower_rank, { crop: cropDisplay }),
      };
    }),
  ];

  const strongCount = recommendations.filter((r) => r.score >= 3).length;
  const improve: string[] = [];
  for (const w of ["borewell", "drip", "canal"] as const) {
    if (w === req.water) continue;
    const alt = evaluateCandidates(req.soil, req.season, req.rain, w).eligible;
    const altStrong = alt.slice(0, 3).filter((i) => i.fitScore >= 3);
    const extra = altStrong.length - strongCount;
    if (extra > 0) {
      improve.push(
        formatTemplate(locReasons.improve.water_upgrade, {
          water_label: labels.water[w] || w,
          extra,
          crop_word: extra === 1 ? "crop" : "crops",
          best_crop: altStrong[0].crop.name,
        }),
      );
      break;
    }
  }
  if (req.soil_card == null && req.soil_test == null) {
    improve.push(locReasons.improve.soil_card_tip);
  }
  if (improve.length === 0) {
    improve.push(locReasons.improve.drainage_tip);
  }

  return {
    recommendations,
    excluded,
    improve,
    no_strong_match: strongCount < 2,
    ml_used: false,
    rules_version: `${OFFLINE_RULES_VERSION} (offline)`,
    sources: [
      {
        name: "agronomy_rules:crops.json (offline)",
        verification: "TODO-VERIFY",
        source: String(cropsData.source_note || "Bundled Crop Advisor crops.json"),
      },
    ],
    soil_test_effect: soilTestEffect,
  };
}
