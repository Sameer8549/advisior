import en from "./en.json";
import hi from "./hi.json";
import kn from "./kn.json";
import ta from "./ta.json";
import te from "./te.json";

export type Locale = "en" | "kn" | "hi" | "te" | "ta";
export type TranslationBundle = typeof en;

export const SUPPORTED_LOCALES: readonly Locale[] = ["en", "kn", "hi", "te", "ta"] as const;

export const I18N_COPY: Record<Locale, TranslationBundle> = {
  en,
  kn: kn as TranslationBundle,
  hi: hi as TranslationBundle,
  te: te as TranslationBundle,
  ta: ta as TranslationBundle,
};

export const LANGUAGE_TILES: Array<{
  locale: Locale;
  label: string;
  name: string;
  reviewed: boolean;
  color: string;
  contrast: "ink" | "white";
}> = [
  {
    locale: "kn",
    label: "ಕನ್ನಡ",
    name: "Kannada",
    reviewed: false,
    color: "soil-red",
    contrast: "white",
  },
  {
    locale: "hi",
    label: "हिन्दी",
    name: "Hindi",
    reviewed: false,
    color: "marigold",
    contrast: "ink",
  },
  { locale: "te", label: "తెలుగు", name: "Telugu", reviewed: false, color: "cyan", contrast: "ink" },
  {
    locale: "ta",
    label: "தமிழ்",
    name: "Tamil",
    reviewed: false,
    color: "bougainvillea",
    contrast: "white",
  },
  {
    locale: "en",
    label: "English",
    name: "English",
    reviewed: true,
    color: "lime",
    contrast: "ink",
  },
];

export function isReviewedLanguage(locale: Locale): boolean {
  return Boolean(I18N_COPY[locale]?._meta?.reviewed);
}
