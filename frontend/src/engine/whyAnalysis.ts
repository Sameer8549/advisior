import cropsData from "../data/crops.json";
import { I18N_COPY, type Locale } from "../i18n";
import type {
  InsightsResponse,
  RainLevel,
  Season,
  SoilTest,
  SoilType,
  WaterSource,
  WeatherResponse,
} from "../api/types";
import {
  type Answers,
  RAIN_UI_TO_ENUM,
  SEASON_UI_TO_ENUM,
  SOIL_UI_TO_ENUM,
  type UiCropResult,
  WATER_UI_TO_ENUM,
} from "./advisor";
import { recommendCropsOffline } from "./offlineRecommend";

export type WarningSeverity = "info" | "caution" | "high";

export type StructuredWarning = {
  id: string;
  severity: WarningSeverity;
  title: string;
  body: string;
};

export type WhatIfHint = {
  id: string;
  label: string;
  delta: number;
  newRank: number;
};

export type FriendlySourceItem = {
  id: string;
  friendlyName: string;
  period: string;
  licence: string;
  fetchedAt: string | null;
  status: "live" | "cached" | "static";
  pendingReview: boolean;
  url?: string;
};

const PROVENANCE_LABEL_BY_KEY: Record<string, Record<Locale, string>> = {
  provenance_open_meteo_archive: {
    en: "Open-Meteo 30-Year Rainfall Archive",
    kn: "Open-Meteo 30-ವರ್ಷದ ಮಳೆ ದಾಖಲೆ",
    hi: "Open-Meteo 30-वर्षीय वर्षा अभिलेख",
    te: "Open-Meteo 30-సంవత్సరాల వర్షపాత చరిత్ర",
    ta: "Open-Meteo 30-ஆண்டு மழை வரலாறு",
  },
  provenance_open_meteo_soil_forecast: {
    en: "Open-Meteo Soil Moisture & Temperature",
    kn: "Open-Meteo ಮಣ್ಣಿನ ತೇವಾಂಶ ಮತ್ತು ತಾಪಮಾನ",
    hi: "Open-Meteo मिट्टी की नमी और तापमान",
    te: "Open-Meteo నేల తేమ మరియు ఉష్ణోగ్రత",
    ta: "Open-Meteo மண் ஈரப்பதம் & வெப்பநிலை",
  },
  provenance_datagovin_apy: {
    en: "Government Official APY Crop Yield Statistics",
    kn: "ಸರ್ಕಾರಿ ಅಧಿಕೃತ ಬೆಳೆ ಇಳುವರಿ ಅಂಕಿಅಂಶಗಳು",
    hi: "सरकारी आधिकारिक फसल उपज आंकड़े",
    te: "ప్రభుత్వ అధికారిక పంట దిగుబడి గణాంకాలు",
    ta: "அரசு அதிகாரப்பூர்வ பயிர் மகசூல் தரவு",
  },
  provenance_msp_history: {
    en: "Official Government MSP / FRP Notifications",
    kn: "ಅಧಿಕೃತ ಸರ್ಕಾರಿ MSP / FRP ಅಧಿಸೂಚನೆಗಳು",
    hi: "आधिकारिक सरकारी MSP / FRP अधिसूचनाएं",
    te: "అధికారిక ప్రభుత్వ MSP / FRP ప్రకటనలు",
    ta: "அதிகாரப்பூர்வ அரசு MSP / FRP அறிவிப்புகள்",
  },
  provenance_datagovin_agmarknet: {
    en: "Agmarknet Live Mandi Arrivals & Prices",
    kn: "ಅಗ್‌ಮಾರ್ಕ್‌ನೆಟ್ ನೇರ ಮಂಡಿ ದರಗಳು",
    hi: "एगमार्कनेट लाइव मंडी भाव",
    te: "అగ్‌మార్క్‌నెట్ లైవ్ మండి ధరలు",
    ta: "அக்மார்க்நெட் நேரடி மண்டி விலைகள்",
  },
  provenance_icar_nbsslup_soil_profiles: {
    en: "ICAR NBSS&LUP Typical Soil Horizon Benchmarks",
    kn: "ICAR NBSS&LUP ಸಾಮಾನ್ಯ ಮಣ್ಣಿನ ಪದರ ಮಾನದಂಡಗಳು",
    hi: "ICAR NBSS&LUP सामान्य मिट्टी परत मानक",
    te: "ICAR NBSS&LUP సాధారణ నేల పొరల ప్రమాణాలు",
    ta: "ICAR NBSS&LUP பொதுவான மண் அடுக்கு தரவு",
  },
  provenance_crop_agronomy_rules: {
    en: "Regional Crop & Agronomy Benchmarks",
    kn: "ಪ್ರಾದೇಶಿಕ ಬೆಳೆ ಮತ್ತು ಕೃಷಿ ಮಾನದಂಡಗಳು",
    hi: "क्षेत्रीय फसल और कृषि मानक",
    te: "ప్రాంతీయ పంట మరియు వ్యవసాయ ప్రమాణాలు",
    ta: "பிராந்திய பயிர் மற்றும் வேளாண் தரவு",
  },
  provenance_isric_soilgrids: {
    en: "ISRIC SoilGrids 2.0 Global Soil Maps",
    kn: "ISRIC SoilGrids 2.0 ಜಾಗತಿಕ ಮಣ್ಣಿನ ನಕ್ಷೆಗಳು",
    hi: "ISRIC SoilGrids 2.0 वैश्विक मृदा मानचित्र",
    te: "ISRIC SoilGrids 2.0 ప్రపంచ మట్టి పటాలు",
    ta: "ISRIC SoilGrids 2.0 உலகளாவிய மண் வரைபடங்கள்",
  },
  provenance_season_risk_model: {
    en: "Season-Risk Historical Yield Model (APY + Weather + Soil)",
    kn: "ಋತು-ಅಪಾಯ ಐತಿಹಾಸಿಕ ಇಳುವರಿ ಮಾದರಿ",
    hi: "सीज़न जोखिम ऐतिहासिक उपज मॉडल",
    te: "సీజన్ ప్రమాద చారిత్రక దిగుబడి మోడల్",
    ta: "பருவ ஆபத்து வரலாற்று மகசூல் மாதிரி",
  },
  provenance_msp_historical_income: {
    en: "Official APY Yield × GoI MSP/SMP/FRP History (WPI-deflated)",
    kn: "ಅಧಿಕೃತ ಇಳುವರಿ × ಸರ್ಕಾರಿ MSP/SMP/FRP ಇತಿಹಾಸ",
    hi: "आधिकारिक उपज × सरकारी MSP/SMP/FRP इतिहास",
    te: "అధికారిక దిగుబడి × ప్రభుత్వ MSP/SMP/FRP చరిత్ర",
    ta: "அதிகாரப்பூர்வ மகசூல் × அரசு MSP/SMP/FRP வரலாறு",
  },
};

const INTERNAL_FILENAME_RE = /\b[a-z0-9_/-]+\.(?:json|py|db|csv|joblib)\b/gi;
const VERSION_HASH_RE = /\bv?\d+\.\d+(?:\.\d+)?(?:-[a-z0-9-]+)?\b/gi;

export function sanitizeFriendlySourceLabel(
  raw: string,
  fallbackName: string,
  locale: Locale = "en",
): string {
  const trimmed = raw.trim();
  if (trimmed in PROVENANCE_LABEL_BY_KEY) {
    return PROVENANCE_LABEL_BY_KEY[trimmed][locale] || PROVENANCE_LABEL_BY_KEY[trimmed].en;
  }
  const cleaned = trimmed
    .replace(INTERNAL_FILENAME_RE, "")
    .replace(VERSION_HASH_RE, "")
    .replace(/agronomy_rules\s*:?/gi, "")
    .replace(/\(?\s*resource\s+[a-z0-9-]{8,}\s*\)?/gi, "")
    .replace(/[()]/g, "")
    .replace(/^[\s·\-:]+|[\s·\-:]+$/g, "")
    .replace(/\s{2,}/g, " ")
    .trim();
  if (!cleaned || cleaned.length < 3 || /^provenance_/i.test(cleaned)) return fallbackName;
  return cleaned;
}

export function buildInsightsSummaryChips(
  insights: InsightsResponse | null,
  locale: Locale,
): string[] {
  if (!insights) return [];
  const t = I18N_COPY[locale].ux.insightsChips;
  const chips: string[] = [];

  const rain = insights.rain_history;
  if (
    (rain.status === "ok" || rain.status === "partial") &&
    rain.adequacy &&
    (rain.adequacy.total_seasons ?? 0) > 0
  ) {
    chips.push(
      t.rainEnough
        .replace("{adequate}", String(rain.adequacy.adequate_seasons ?? 0))
        .replace("{total}", String(rain.adequacy.total_seasons ?? 0)),
    );
  }

  const y = insights.yield;
  if (
    (y.status === "ok" || y.status === "partial") &&
    typeof y.linear_trend_pct_per_year === "number"
  ) {
    const sign = y.linear_trend_pct_per_year > 0 ? "+" : "";
    const latestYear = y.latest_year?.year ?? "";
    chips.push(
      t.yieldTrend
        .replace("{trend}", `${sign}${y.linear_trend_pct_per_year.toFixed(1)}%`)
        .replace("{year}", String(latestYear)),
    );
  }

  const p = insights.price;
  if (p.status === "ok" || p.status === "partial") {
    const latestMsp = p.msp_history?.[p.msp_history.length - 1];
    if (latestMsp?.price != null) {
      const shortUnit = !latestMsp.unit || /quintal/i.test(latestMsp.unit) ? "q" : latestMsp.unit;
      chips.push(t.mspPrice.replace("{price}", `₹${latestMsp.price}/${shortUnit}`));
    } else if (p.latest_mandi?.modal_price != null) {
      chips.push(t.mandiLatest.replace("{price}", `₹${p.latest_mandi.modal_price}/q`));
    }
  }

  return chips.slice(0, 3);
}

export function localizeOptionValue(
  category: keyof Answers,
  rawEnumOrUi: string,
  locale: Locale,
): string {
  const opts = I18N_COPY[locale].options[category] ?? I18N_COPY.en.options[category];
  const lower = rawEnumOrUi.trim().toLowerCase();
  const byValue = opts.find((o) => o.value.toLowerCase() === lower);
  if (byValue) return byValue.label;

  const enumMap: Record<keyof Answers, Record<string, string>> = {
    soil: SOIL_UI_TO_ENUM,
    season: SEASON_UI_TO_ENUM,
    rain: RAIN_UI_TO_ENUM,
    water: WATER_UI_TO_ENUM,
  };
  const uiVal = Object.entries(enumMap[category]).find(([, v]) => v === lower)?.[0];
  if (uiVal) {
    const found = opts.find((o) => o.value === uiVal);
    if (found) return found.label;
  }
  return rawEnumOrUi;
}

export function getCropFactorRequirementText(
  cropName: string,
  factor: string,
  locale: Locale,
): string {
  const rawCrop = cropsData.crops.find(
    (c) => c.id === cropName.toLowerCase() || c.name.toLowerCase() === cropName.toLowerCase(),
  );
  if (!rawCrop) return "--";

  if (factor === "soil") {
    return rawCrop.soil.best.map((s) => localizeOptionValue("soil", s, locale)).join(", ");
  }
  if (factor === "season") {
    return rawCrop.season.best.map((s) => localizeOptionValue("season", s, locale)).join(", ");
  }
  if (factor === "rain") {
    return rawCrop.rain.best.map((r) => localizeOptionValue("rain", r, locale)).join(", ");
  }
  if (factor === "water") {
    return rawCrop.water.best.map((w) => localizeOptionValue("water", w, locale)).join(", ");
  }
  if (factor === "soil_test") {
    return `pH ${rawCrop.preferred_ph_min ?? "--"}–${rawCrop.preferred_ph_max ?? "--"}`;
  }
  return "--";
}

export function buildComputedWarnings({
  crop,
  answers,
  soilTest,
  insights,
  weather,
  locale,
}: {
  crop: UiCropResult;
  answers: Answers;
  soilTest?: SoilTest | null;
  insights?: InsightsResponse | null;
  weather?: WeatherResponse | null;
  locale: Locale;
}): StructuredWarning[] {
  const tw = I18N_COPY[locale].ux.why.warnings;
  const cropDisplay = crop.local[locale] || crop.name;
  const rawCrop = cropsData.crops.find(
    (c) => c.id === crop.name.toLowerCase() || c.name.toLowerCase() === crop.name.toLowerCase(),
  );
  const out: StructuredWarning[] = [];

  // 1. Forecast heavy rain in next 3 days (high severity)
  const next3 = (weather?.daily ?? []).slice(0, 3);
  const maxRain3d = next3.reduce((mx, d) => Math.max(mx, d.precipitation_sum_mm ?? 0), 0);
  if (maxRain3d >= 35) {
    out.push({
      id: "heavy-rain-3d",
      severity: "high",
      title: tw.heavyRainTitle,
      body: tw.heavyRainBody.replace("{mm}", String(Math.round(maxRain3d))),
    });
  }

  // 2. Soil test pH outside crop preferred band
  if (
    typeof soilTest?.ph === "number" &&
    rawCrop?.preferred_ph_min != null &&
    rawCrop?.preferred_ph_max != null &&
    (soilTest.ph < rawCrop.preferred_ph_min || soilTest.ph > rawCrop.preferred_ph_max)
  ) {
    out.push({
      id: "ph-out-of-range",
      severity: "high",
      title: tw.phOutTitle,
      body: tw.phOutBody
        .replace("{ph}", soilTest.ph.toFixed(1))
        .replace("{min}", String(rawCrop.preferred_ph_min))
        .replace("{max}", String(rawCrop.preferred_ph_max)),
    });
  }

  // 3. Seasonal rainfall short in historical archive
  const adeq = insights?.rain_history?.adequacy;
  if (adeq && (adeq.total_seasons ?? 0) > 0 && (adeq.short_seasons ?? 0) >= 2) {
    const shortRatio = (adeq.short_seasons ?? 0) / Math.max(1, adeq.total_seasons ?? 1);
    out.push({
      id: "rain-shortfall-history",
      severity: shortRatio >= 0.45 ? "high" : "caution",
      title: tw.rainShortTitle,
      body: tw.rainShortBody
        .replace("{short}", String(adeq.short_seasons ?? 0))
        .replace("{total}", String(adeq.total_seasons ?? 0)),
    });
  }

  // 4. Dry-spell exceedances
  const dry = insights?.dry_spells;
  if (dry && (dry.exceeded_seasons ?? 0) > 0 && (dry.total_seasons ?? 0) > 0) {
    out.push({
      id: "dry-spell-risk",
      severity: "caution",
      title: tw.drySpellTitle,
      body: tw.drySpellBody
        .replace("{days}", String(dry.tolerance_days ?? 14))
        .replace("{exceeded}", String(dry.exceeded_seasons ?? 0))
        .replace("{total}", String(dry.total_seasons ?? 0)),
    });
  }

  // 5. Water source vs peak demand
  if (
    answers.water === "Rainfed only" &&
    rawCrop?.water_need &&
    rawCrop.water_need.toLowerCase() !== "low"
  ) {
    out.push({
      id: "water-peak-mismatch",
      severity: "caution",
      title: tw.waterPeakTitle,
      body: tw.waterPeakBody.replace("{crop}", cropDisplay).replace("{need}", crop.water),
    });
  }

  // 6. Crop caution from crops.json
  if (crop.warning) {
    out.push({
      id: "crop-caution",
      severity: "caution",
      title: I18N_COPY[locale].watchOutFor,
      body: crop.warning,
    });
  }

  // 7. Kisan Call Centre / agriculture officer guidance
  out.push({
    id: "kcc-guidance",
    severity: "info",
    title: tw.kccTitle,
    body: tw.kccBody,
  });

  const order: Record<WarningSeverity, number> = { high: 0, caution: 1, info: 2 };
  return out.sort((a, b) => order[a.severity] - order[b.severity]);
}

export function buildWhatIfHints({
  crop,
  answers,
  soilTest,
  locale,
}: {
  crop: UiCropResult;
  answers: Answers;
  soilTest?: SoilTest | null;
  locale: Locale;
}): WhatIfHint[] {
  const tw = I18N_COPY[locale].ux.why.whatIf;
  const cropId = crop.name.toLowerCase();
  const baseSoil = (SOIL_UI_TO_ENUM[answers.soil] || "black") as SoilType;
  const baseSeason = (SEASON_UI_TO_ENUM[answers.season] || "kharif") as Season;
  const baseRain = (RAIN_UI_TO_ENUM[answers.rain] || "medium") as RainLevel;
  const baseWater = (WATER_UI_TO_ENUM[answers.water] || "rainfed") as WaterSource;

  const baseAll = recommendCropsOffline({
    soil: baseSoil,
    season: baseSeason,
    rain: baseRain,
    water: baseWater,
    ...(soilTest ? { soil_test: soilTest } : {}),
    locale,
  });
  const baseIdx = baseAll.recommendations.findIndex((r) => r.name.toLowerCase() === cropId);
  const baseFinal = baseAll.recommendations[baseIdx]?.breakdown?.final_score ?? crop.score * 20;

  const hints: WhatIfHint[] = [];

  if (baseWater !== "drip") {
    const altWater = recommendCropsOffline({
      soil: baseSoil,
      season: baseSeason,
      rain: baseRain,
      water: "drip",
      ...(soilTest ? { soil_test: soilTest } : {}),
      locale,
    });
    const altIdx = altWater.recommendations.findIndex((r) => r.name.toLowerCase() === cropId);
    if (altIdx >= 0) {
      const altScore = altWater.recommendations[altIdx]?.breakdown?.final_score ?? baseFinal;
      const delta = Math.round(altScore - baseFinal);
      if (delta !== 0 || altIdx < baseIdx) {
        hints.push({
          id: "whatif-drip",
          label: tw.waterAlt
            .replace("{rank}", String(altIdx + 1))
            .replace("{delta}", `${delta >= 0 ? "+" : ""}${delta}`),
          delta,
          newRank: altIdx + 1,
        });
      }
    }
  }

  const nextSeason: Season = baseSeason === "kharif" ? "rabi" : "kharif";
  const altSeason = recommendCropsOffline({
    soil: baseSoil,
    season: nextSeason,
    rain: baseRain,
    water: baseWater,
    ...(soilTest ? { soil_test: soilTest } : {}),
    locale,
  });
  const altSeasonIdx = altSeason.recommendations.findIndex((r) => r.name.toLowerCase() === cropId);
  if (altSeasonIdx >= 0) {
    const sScore = altSeason.recommendations[altSeasonIdx]?.breakdown?.final_score ?? baseFinal;
    const sDelta = Math.round(sScore - baseFinal);
    const localizedSeason = localizeOptionValue("season", nextSeason, locale);
    hints.push({
      id: "whatif-season",
      label: tw.seasonAlt
        .replace("{season}", localizedSeason)
        .replace("{rank}", String(altSeasonIdx + 1))
        .replace("{delta}", `${sDelta >= 0 ? "+" : ""}${sDelta}`),
      delta: sDelta,
      newRank: altSeasonIdx + 1,
    });
  }

  if (!soilTest) {
    hints.push({
      id: "whatif-soiltest",
      label: tw.addSoilTest,
      delta: 0,
      newRank: baseIdx >= 0 ? baseIdx + 1 : 1,
    });
  }

  return hints;
}

const FRESH_WINDOW_MS = 15 * 60 * 1000;

export function buildFriendlySourcesList({
  insights,
  weather,
  weatherFetchedAt,
  weatherCached,
  rulesTodoVerify,
  locale,
}: {
  insights?: InsightsResponse | null;
  weather?: WeatherResponse | null;
  weatherFetchedAt?: string | null;
  weatherCached?: boolean;
  rulesTodoVerify?: boolean;
  locale: Locale;
}): FriendlySourceItem[] {
  const ts = I18N_COPY[locale].ux.sourcesSheet;
  const items: FriendlySourceItem[] = [];

  items.push({
    id: "agronomy-rules",
    friendlyName: ts.agronomyFriendlyName,
    period: "Seasonal benchmark",
    licence: "Open Reference",
    fetchedAt: null,
    status: "static",
    pendingReview: Boolean(rulesTodoVerify ?? true),
    url: "https://icar.org.in/",
  });

  if (weather?.status === "ok" || weatherFetchedAt) {
    const fetchedIso = weather?.fetched_at || weatherFetchedAt || null;
    const parsedTime = fetchedIso ? Date.parse(fetchedIso) : NaN;
    const isFresh =
      !weatherCached && !Number.isNaN(parsedTime) && Date.now() - parsedTime <= FRESH_WINDOW_MS;
    items.push({
      id: "openmeteo-forecast",
      friendlyName: ts.weatherFriendlyName,
      period: "Current + 7d forecast",
      licence: "CC BY 4.0 (Open-Meteo)",
      fetchedAt: fetchedIso,
      status: isFresh ? "live" : "cached",
      pendingReview: false,
      url: "https://open-meteo.com/",
    });
  }

  for (const prov of insights?.provenance ?? []) {
    const pendingReview = prov.status === "expert_review_pending";
    const parsedTime = prov.fetched_at ? Date.parse(prov.fetched_at) : NaN;
    const isFresh =
      prov.status === "live" &&
      !Number.isNaN(parsedTime) &&
      Date.now() - parsedTime <= FRESH_WINDOW_MS;

    items.push({
      id: prov.id,
      friendlyName: sanitizeFriendlySourceLabel(
        prov.label_key || prov.id,
        ts.agronomyFriendlyName,
        locale,
      ),
      period: sanitizeFriendlySourceLabel(prov.period || "Historical", "Reference", locale),
      licence: prov.licence || "Open Data",
      fetchedAt: prov.fetched_at || null,
      status: isFresh ? "live" : prov.status === "static" || pendingReview ? "static" : "cached",
      pendingReview,
      url: prov.url,
    });
  }

  return items;
}
