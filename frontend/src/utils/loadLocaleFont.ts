/**
 * Load only the selected Indic script's self-hosted Anek WOFF2 font on demand.
 * Latin subsets are bundled directly in main.tsx with font-display: swap.
 */
import type { Locale } from "../i18n";

const loadedLocales = new Set<Locale>(["en"]);

export async function loadLocaleFont(locale: Locale): Promise<void> {
  if (loadedLocales.has(locale)) return;
  loadedLocales.add(locale);
  try {
    if (locale === "kn") {
      await Promise.all([
        import("@fontsource/anek-kannada/kannada-400.css"),
        import("@fontsource/anek-kannada/kannada-700.css"),
      ]);
    } else if (locale === "hi") {
      await Promise.all([
        import("@fontsource/anek-devanagari/devanagari-400.css"),
        import("@fontsource/anek-devanagari/devanagari-700.css"),
      ]);
    } else if (locale === "te") {
      await Promise.all([
        import("@fontsource/anek-telugu/telugu-400.css"),
        import("@fontsource/anek-telugu/telugu-700.css"),
      ]);
    } else if (locale === "ta") {
      await Promise.all([
        import("@fontsource/anek-tamil/tamil-400.css"),
        import("@fontsource/anek-tamil/tamil-700.css"),
      ]);
    }
  } catch {
    loadedLocales.delete(locale);
  }
}
