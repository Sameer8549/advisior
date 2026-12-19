import type { Locale } from "../i18n";
import type { CropResult as ApiCropResult, RecommendResponse } from "../api/types";

export const DEFAULT_CROP_IDS = [
  "rice",
  "maize",
  "ragi",
  "jowar",
  "cotton",
  "tur",
  "groundnut",
  "sugarcane",
] as const;

export type Screen =
  | "splash"
  | "server-unreachable"
  | "language"
  | "location"
  | "home"
  | "questions"
  | "review"
  | "analysing"
  | "results"
  | "ask"
  | "scan"
  | "soil-review"
  | "fields"
  | "check-in"
  | "how-it-works"
  | "settings"
  | "system-states"
  | "dev-plants"
  | "internal-review"
  | "ethics";

export type VoiceState = "idle" | "listening" | "denied";

import type { SoilTest } from "../api/types";

export type IconName =
  | "sprout"
  | "mic"
  | "location"
  | "rain"
  | "scan"
  | "field"
  | "language"
  | "type"
  | "arrow"
  | "close"
  | "chevron"
  | "cloud"
  | "back"
  | "speaker"
  | "check"
  | "camera"
  | "edit"
  | "water"
  | "sun"
  | "save"
  | "share"
  | "phone"
  | "alert"
  | "calendar"
  | "clock"
  | "gear"
  | "trash"
  | "wifi"
  | "update"
  | "download"
  | "eye";

export type FieldLocation = {
  state: string;
  district: string;
  lat: number;
  lon: number;
};

export type Answers = {
  soil: string;
  season: string;
  rain: string;
  water: string;
};

export type SoilCardValues = {
  n: number;
  p: number;
  k: number;
  ph: number;
};

export type SavedField = {
  id: number | string;
  name: string;
  soil: string;
  tone: string;
  result: string;
  date: string;
  cropId?: string;
  season?: string;
  sowingDate?: string | null;
  stageOverride?: "germination" | "vegetative" | "flowering" | "fill" | "maturity" | null;
  checkIn?: { answer: string; note: string; date: string };
  pastSeasons?: Array<{
    id: string;
    cropId: string;
    season: string;
    outcomeRating: "good" | "average" | "poor";
    harvestDate?: string | null;
    notesShort?: string;
    createdAt: string;
  }>;
  soilTest?: SoilTest | null;
};

export type UiCropResult = Omit<ApiCropResult, "sowing" | "local" | "facts"> & {
  local: Record<string, string>;
  facts: Array<{ icon: IconName; label: string; value: string }>;
  sowing: [number, number];
};

export type UiRecommendPayload = Omit<RecommendResponse, "recommendations"> & {
  recommendations: UiCropResult[];
};

export type AskCitationItem = {
  id: string;
  title: string;
  source: string;
  url: string;
};

export type AskCropContextInput = {
  crop_id?: string;
  crop_name?: string;
  soil?: string;
  season?: string;
  rain?: string;
  water?: string;
};

export type AskStreamResult = {
  answer: string;
  language: Locale;
  safety_decision: "in_scope" | "refuse" | "escalate";
  safety_category: string;
  grounded: boolean;
  refused: boolean;
  escalated: boolean;
  degraded: boolean;
  fallback_to_english: boolean;
  citations: AskCitationItem[];
  tools_used: string[];
  helpline: string;
  latency_ms: number;
  request_id?: string;
  stage_timings_ms?: Record<string, number>;
  fetched_at?: string;
  source?: string;
};

export const BCP47_BY_LOCALE: Record<Locale, string> = {
  en: "en-IN",
  kn: "kn-IN",
  hi: "hi-IN",
  te: "te-IN",
  ta: "ta-IN",
};

export const SOIL_UI_TO_ENUM: Record<string, string> = {
  "Black / Regur": "black",
  Red: "red",
  Alluvial: "alluvial",
  Sandy: "sandy",
  Laterite: "laterite",
  Clay: "clay",
};

export const SEASON_UI_TO_ENUM: Record<string, string> = {
  Kharif: "kharif",
  Rabi: "rabi",
  Zaid: "zaid",
};

export const RAIN_UI_TO_ENUM: Record<string, string> = {
  Low: "low",
  Medium: "medium",
  High: "high",
};

export const WATER_UI_TO_ENUM: Record<string, string> = {
  "Rainfed only": "rainfed",
  Borewell: "borewell",
  Canal: "canal",
  "Tank or pond": "tank",
  "Drip or sprinkler": "drip",
};

export const ENUM_TO_UI: Record<string, Record<string, string>> = {
  soil: Object.fromEntries(Object.entries(SOIL_UI_TO_ENUM).map(([k, v]) => [v, k])),
  season: Object.fromEntries(Object.entries(SEASON_UI_TO_ENUM).map(([k, v]) => [v, k])),
  rain: Object.fromEntries(Object.entries(RAIN_UI_TO_ENUM).map(([k, v]) => [v, k])),
  water: Object.fromEntries(Object.entries(WATER_UI_TO_ENUM).map(([k, v]) => [v, k])),
};

export const KARNATAKA_DISTRICTS: Array<{ name: string; lat: number; lon: number }> = [
  { name: "Bengaluru", lat: 12.9716, lon: 77.5946 },
  { name: "Mysuru", lat: 12.2958, lon: 76.6394 },
  { name: "Belagavi", lat: 15.8497, lon: 74.4977 },
  { name: "Kalaburagi", lat: 17.3297, lon: 76.8343 },
  { name: "Mangaluru", lat: 12.9141, lon: 74.856 },
  { name: "Shivamogga", lat: 13.9299, lon: 75.5681 },
  { name: "Hassan", lat: 13.0033, lon: 76.1004 },
  { name: "Raichur", lat: 16.212, lon: 77.3439 },
];

export function getAnonymousId(): string {
  try {
    const existing = localStorage.getItem("advisior-anon-id");
    if (existing && existing.length >= 6) return existing;
    let generated: string;
    if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
      generated = `anon_${crypto.randomUUID().replace(/-/g, "").slice(0, 16)}`;
    } else {
      const bytes = new Uint8Array(8);
      crypto.getRandomValues(bytes);
      const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
      generated = `anon_${hex}`;
    }
    localStorage.setItem("advisior-anon-id", generated);
    return generated;
  } catch {
    return "anon_local_session";
  }
}
