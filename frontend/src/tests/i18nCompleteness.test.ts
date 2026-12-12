import { beforeAll, describe, expect, it } from "vitest";
import { I18N_COPY, SUPPORTED_LOCALES, ensureLocaleLoaded, isReviewedLanguage } from "../i18n";

function flattenStrings(node: unknown, prefix = ""): Record<string, string> {
  const out: Record<string, string> = {};
  if (typeof node === "string") {
    out[prefix] = node;
    return out;
  }
  if (Array.isArray(node)) {
    node.forEach((item, idx) => {
      Object.assign(out, flattenStrings(item, `${prefix}[${idx}]`));
    });
    return out;
  }
  if (node && typeof node === "object") {
    for (const [key, val] of Object.entries(node)) {
      if (key === "_meta") continue;
      Object.assign(out, flattenStrings(val, prefix ? `${prefix}.${key}` : key));
    }
  }
  return out;
}

describe("i18n completeness and script integrity", () => {
  beforeAll(async () => {
    await Promise.all(SUPPORTED_LOCALES.map((loc) => ensureLocaleLoaded(loc)));
  });

  const enFlat = flattenStrings(I18N_COPY.en);

  it("has complete key parity and placeholder parity across all 5 languages", () => {
    for (const locale of SUPPORTED_LOCALES) {
      const locFlat = flattenStrings(I18N_COPY[locale]);
      expect(Object.keys(locFlat).sort()).toEqual(Object.keys(enFlat).sort());
      for (const [k, enVal] of Object.entries(enFlat)) {
        const val = locFlat[k];
        expect(val.trim().length, `${locale}:${k} should not be empty`).toBeGreaterThan(0);
        const enPlaceholders = enVal.match(/\{[a-zA-Z0-9_]+\}/g) ?? [];
        for (const ph of enPlaceholders) {
          expect(val, `${locale}:${k} missing placeholder ${ph}`).toContain(ph);
        }
      }
    }
  });

  it("marks only en as reviewed so AI notice shows strictly on kn, hi, te, ta", () => {
    expect(isReviewedLanguage("en")).toBe(true);
    expect(isReviewedLanguage("kn")).toBe(false);
    expect(isReviewedLanguage("hi")).toBe(false);
    expect(isReviewedLanguage("te")).toBe(false);
    expect(isReviewedLanguage("ta")).toBe(false);
  });

  it("contains zero raw key leaks or Unicode replacement glyphs in translated UI strings", () => {
    const allowedAscii =
      /\b(Crop|Advisor|Open-Meteo|Kisan|PM-KISAN|PMFBY|KCC|SHC|e-NAM|MSP|FRP|KVK|pH|NPK|EC|OC|API|PWA|OK|HTTP|TODO-VERIFY|Karnataka|Rabi|Kharif|Zaid|Regur|SMS|WhatsApp)\b/gi;
    for (const locale of SUPPORTED_LOCALES) {
      if (locale === "en") continue;
      const locFlat = flattenStrings(I18N_COPY[locale]);
      for (const [k, val] of Object.entries(locFlat)) {
        expect(val).not.toContain("\uFFFD");
        if (
          k.includes(".value") ||
          k.endsWith(".id") ||
          k.endsWith(".icon") ||
          k.endsWith(".tone")
        ) {
          continue;
        }
        const stripped = val
          .replace(/\{[a-zA-Z0-9_]+\}/g, "")
          .replace(allowedAscii, "")
          .trim();
        // Should contain non-ASCII script characters for primary sentences
        if (
          k === "appTitle" ||
          k === "findCrop" ||
          k === "askSubmit" ||
          k === "serverUnreachableTitle"
        ) {
          expect(/[^\x00-\x7F]/.test(stripped), `${locale}:${k} leaked ASCII: ${val}`).toBe(true);
        }
      }
    }
  });
});
