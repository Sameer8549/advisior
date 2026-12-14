import cropsData from "../data/crops.json";
import { I18N_COPY, type Locale } from "../i18n";
import type { CropId, GrowthStageId, GrowthStageSpan } from "../components/plants/types";

export const GROWTH_STAGE_ORDER: readonly GrowthStageId[] = [
  "germination",
  "vegetative",
  "flowering",
  "fill",
  "maturity",
] as const;

export type CropGrowthMeta = {
  id: CropId;
  name: string;
  names: Record<string, string>;
  durationMin: number;
  durationMax: number;
  sowingMonths: Record<string, { range: number[]; label: string }>;
  stages: GrowthStageSpan[];
  verification: string;
  source: string;
};

const CROP_META_BY_ID: Record<string, CropGrowthMeta> = Object.fromEntries(
  cropsData.crops.map((crop) => [
    crop.id,
    {
      id: crop.id as CropId,
      name: crop.name,
      names: crop.names as Record<string, string>,
      durationMin: Number(crop.duration_days.min),
      durationMax: Number(crop.duration_days.max),
      sowingMonths: crop.sowing_months as unknown as Record<
        string,
        { range: number[]; label: string }
      >,
      stages: (crop.growth_stages?.stages ?? []) as GrowthStageSpan[],
      verification: crop.growth_stages?.verification ?? "TODO-VERIFY",
      source: crop.growth_stages?.source ?? "crops.json",
    },
  ]),
);

const FILL_KEY_BY_CROP: Record<CropId, "grainFill" | "podFill" | "bollFill" | "caneFill"> = {
  rice: "grainFill",
  maize: "grainFill",
  ragi: "grainFill",
  jowar: "grainFill",
  tur: "podFill",
  groundnut: "podFill",
  cotton: "bollFill",
  sugarcane: "caneFill",
};

export function normalizeCropId(nameOrId: string): CropId {
  const key = nameOrId.trim().toLowerCase();
  if (key in CROP_META_BY_ID) return key as CropId;
  const byName = Object.values(CROP_META_BY_ID).find(
    (c) => c.name.toLowerCase() === key || c.id === key,
  );
  if (byName) return byName.id;
  throw new Error(`Unknown crop id "${nameOrId}": no entry in crops.json`);
}

export function getCropGrowthMeta(cropId: CropId): CropGrowthMeta {
  const meta = CROP_META_BY_ID[cropId];
  if (!meta) {
    throw new Error(`Missing growth_stages metadata for crop "${cropId}"`);
  }
  return meta;
}

export function getStageForDay(
  cropId: CropId,
  rawDay: number,
): {
  stage: GrowthStageId;
  stageIndex: number;
  span: GrowthStageSpan;
  day: number;
  maxDay: number;
} {
  const meta = getCropGrowthMeta(cropId);
  const maxDay = Math.max(1, meta.durationMax);
  const day = Math.max(1, Math.min(maxDay, Math.round(rawDay)));
  for (let i = 0; i < meta.stages.length; i += 1) {
    const span = meta.stages[i];
    if (day >= span.start_day && day <= span.end_day) {
      return { stage: span.id, stageIndex: i, span, day, maxDay };
    }
  }
  const fallback = meta.stages[meta.stages.length - 1] ?? {
    id: "maturity" as const,
    start_day: 1,
    end_day: maxDay,
  };
  return {
    stage: fallback.id,
    stageIndex: Math.max(0, meta.stages.length - 1),
    span: fallback,
    day,
    maxDay,
  };
}

export function getDefaultShowcaseDay(
  cropId: CropId,
  preferredStage: GrowthStageId = "flowering",
): number {
  const meta = getCropGrowthMeta(cropId);
  const target = meta.stages.find((s) => s.id === preferredStage);
  if (!target) return Math.round(meta.durationMax * 0.55);
  return Math.round((target.start_day + target.end_day) / 2);
}

export function getCalendarMonthForDay(
  cropId: CropId,
  day: number,
  seasonKey = "kharif",
  locale: Locale = "en",
): { monthIndex: number; monthLabel: string; sowingMonthIndex: number } {
  const meta = getCropGrowthMeta(cropId);
  const seasonEntry =
    meta.sowingMonths[seasonKey.toLowerCase()] ?? Object.values(meta.sowingMonths)[0];
  const sowingStart = seasonEntry?.range?.[0] ?? 5; // 0-based month index (5 = June)
  const monthsOffset = Math.floor(Math.max(0, day - 1) / 30);
  const monthIndex = (sowingStart + monthsOffset) % 12;
  const monthNames = I18N_COPY[locale]?.months ?? I18N_COPY.en.months;
  return {
    monthIndex,
    monthLabel: monthNames[monthIndex] ?? I18N_COPY.en.months[monthIndex],
    sowingMonthIndex: sowingStart,
  };
}

export function getLocalizedStageLabel(
  cropId: CropId,
  stage: GrowthStageId,
  locale: Locale = "en",
): string {
  const copy = I18N_COPY[locale]?.growthStages ?? I18N_COPY.en.growthStages;
  if (stage === "fill") {
    return copy[FILL_KEY_BY_CROP[cropId]] ?? copy.grainFill;
  }
  return copy[stage];
}

export function getPlantAccessibleName(
  cropId: CropId,
  stage: GrowthStageId,
  day: number,
  locale: Locale = "en",
): string {
  const meta = getCropGrowthMeta(cropId);
  const stageText = getLocalizedStageLabel(cropId, stage, locale);
  if (locale === "en") {
    return `${meta.name} plant at ${stageText.toLowerCase()} stage, day ${day}`;
  }
  const cropName = meta.names[locale] || meta.name;
  const tpl = I18N_COPY[locale]?.plantAriaTemplate ?? I18N_COPY.en.plantAriaTemplate;
  return tpl
    .replace("{crop}", cropName)
    .replace("{stage}", stageText)
    .replace("{day}", String(day));
}
