import cropsData from "../data/crops.json";
import reasonsData from "../data/reasons.json";
import type { Locale } from "../i18n";
import type { RainLevel, RecommendRequest, Season, SoilType, WaterSource } from "../api/types";
import type { UiCropResult, UiRecommendPayload } from "./advisor";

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
};

const WEIGHTS = {
  soil: 0.35,
  season: 0.3,
  rain: 0.2,
  water: 0.15,
} as const;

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

function evaluateCandidates(soil: SoilType, season: Season, rain: RainLevel, water: WaterSource) {
  const crops = cropsData.crops as RawCropEntry[];
  const eligible: Array<{
    crop: RawCropEntry;
    ruleScore: number;
    fitScore: number;
    factors: Record<"soil" | "season" | "rain" | "water", [number, "best" | "ok" | "mismatch"]>;
  }> = [];
  const seasonExcluded: Array<{
    crop: RawCropEntry;
    factors: Record<"soil" | "season" | "rain" | "water", [number, "best" | "ok" | "mismatch"]>;
  }> = [];

  for (const crop of crops) {
    const factors = {
      soil: scoreFactor(soil, crop.soil),
      season: scoreFactor(season, crop.season),
      rain: scoreFactor(rain, crop.rain),
      water: scoreFactor(water, crop.water),
    };
    if (factors.season[0] === 0) {
      seasonExcluded.push({ crop, factors });
      continue;
    }
    const raw =
      100 *
      (WEIGHTS.soil * factors.soil[0] +
        WEIGHTS.season * factors.season[0] +
        WEIGHTS.rain * factors.rain[0] +
        WEIGHTS.water * factors.water[0]);
    const ruleScore = Math.round(raw * 100) / 100;
    eligible.push({
      crop,
      ruleScore,
      fitScore: mapFitScore(ruleScore),
      factors,
    });
  }

  eligible.sort((a, b) => b.ruleScore - a.ruleScore || a.crop.id.localeCompare(b.crop.id));
  return { eligible, seasonExcluded };
}

export function recommendCropsOffline(req: RecommendRequest): UiRecommendPayload {
  const locale = (req.locale || "en") as Locale;
  const locMap = reasonsData.locales as unknown as Record<string, LocaleReasons>;
  const locReasons = locMap[locale] || locMap.en;
  const { labels, rain_descriptions: rainDescMap, facts: factsLabels } = locReasons;
  const rainDesc = rainDescMap[req.rain] || req.rain;
  const soilLabel = labels.soil[req.soil] || req.soil;
  const seasonLabel = labels.season[req.season] || req.season;
  const rainLabel = labels.rain[req.rain] || req.rain;
  const waterLabel = labels.water[req.water] || req.water;

  const { eligible, seasonExcluded } = evaluateCandidates(
    req.soil,
    req.season,
    req.rain,
    req.water,
  );
  const topItems = eligible.slice(0, 3);
  const overflowItems = eligible.slice(3);

  const recommendations: UiCropResult[] = topItems.map((item) => {
    const { crop, ruleScore, fitScore, factors } = item;
    const fitLabel = locReasons.fit_labels[String(fitScore)] || "Good fit";
    const cropDisplay = (locale !== "en" ? crop.names[locale] : crop.name) || crop.name;
    const sowingInfo = crop.sowing_months[req.season] || Object.values(crop.sowing_months)[0];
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
        factors: (
          [
            ["soil", 35],
            ["season", 30],
            ["rain", 20],
            ["water", 15],
          ] as const
        ).map(([fkey, wpct]) => ({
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
  if (req.soil_card == null) {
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
  };
}
