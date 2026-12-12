import en from "./en.json";

export type Locale = "en" | "kn" | "hi" | "te" | "ta";
export type TranslationBundle = typeof en;

export const SUPPORTED_LOCALES: readonly Locale[] = ["en", "kn", "hi", "te", "ta"] as const;

export const I18N_COPY: Record<Locale, TranslationBundle> = {
  en,
  kn: en,
  hi: en,
  te: en,
  ta: en,
};

const loadedLocales = new Set<Locale>(["en"]);

export async function ensureLocaleLoaded(locale: Locale): Promise<TranslationBundle> {
  if (loadedLocales.has(locale)) return I18N_COPY[locale];
  let bundle: TranslationBundle = en;
  if (locale === "kn") {
    bundle = (await import("./kn.json")).default as TranslationBundle;
  } else if (locale === "hi") {
    bundle = (await import("./hi.json")).default as TranslationBundle;
  } else if (locale === "te") {
    bundle = (await import("./te.json")).default as TranslationBundle;
  } else if (locale === "ta") {
    bundle = (await import("./ta.json")).default as TranslationBundle;
  }
  I18N_COPY[locale] = bundle;
  loadedLocales.add(locale);
  return bundle;
}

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
  if (loadedLocales.has(locale)) {
    return Boolean(I18N_COPY[locale]?._meta?.reviewed);
  }
  return Boolean(LANGUAGE_TILES.find((tile) => tile.locale === locale)?.reviewed);
}
