import { expect, type Page } from "@playwright/test";
import enCopy from "../src/i18n/en.json" with { type: "json" };
import knCopy from "../src/i18n/kn.json" with { type: "json" };
import hiCopy from "../src/i18n/hi.json" with { type: "json" };
import teCopy from "../src/i18n/te.json" with { type: "json" };
import taCopy from "../src/i18n/ta.json" with { type: "json" };

export type LocaleCode = "en" | "kn" | "hi" | "te" | "ta";

export const LOCALES: Array<{ code: LocaleCode; nativeLabel: string }> = [
  { code: "en", nativeLabel: "English" },
  { code: "kn", nativeLabel: "ಕನ್ನಡ" },
  { code: "hi", nativeLabel: "हिन्दी" },
  { code: "te", nativeLabel: "తెలుగు" },
  { code: "ta", nativeLabel: "தமிழ்" },
];

export const COPIES = {
  en: enCopy,
  kn: knCopy,
  hi: hiCopy,
  te: teCopy,
  ta: taCopy,
};

export const ALL_VIEWPORTS = [
  { name: "320x568", width: 320, height: 568 },
  { name: "360x640", width: 360, height: 640 },
  { name: "375x667", width: 375, height: 667 },
  { name: "390x844", width: 390, height: 844 },
  { name: "393x851", width: 393, height: 851 },
  { name: "412x915", width: 412, height: 915 },
  { name: "430x932", width: 430, height: 932 },
  { name: "600x960", width: 600, height: 960 },
  { name: "768x1024", width: 768, height: 1024 },
  { name: "1024x768", width: 1024, height: 768 },
  { name: "1280x800", width: 1280, height: 800 },
  { name: "568x320-landscape", width: 568, height: 320 },
  { name: "844x390-landscape", width: 844, height: 390 },
];

export function attachStrictGuards(page: Page, allowFailedRequests = false) {
  const errors: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") {
      const txt = msg.text();
      // WebKit/Windows emits libcurl peer-close / stream-rewind console lines when AbortController cancels a background fetch on quick navigation
      if (
        /Failure when receiving data from the peer|Send failed since rewinding of the data stream failed/i.test(
          txt,
        )
      )
        return;
      if (allowFailedRequests && /Failed to load resource|ERR_FAILED|503/.test(txt)) return;
      errors.push(`console.error: ${txt}`);
    }
    if (msg.type() === "warning" && /React|Warning:/i.test(msg.text())) {
      errors.push(`react-warning: ${msg.text()}`);
    }
  });

  page.on("pageerror", (err) => {
    errors.push(`pageerror: ${err.message}`);
  });

  if (!allowFailedRequests) {
    page.on("response", (resp) => {
      const status = resp.status();
      const url = resp.url();
      if (status >= 400 && !url.includes("favicon") && !url.includes("fonts.g")) {
        errors.push(`HTTP ${status} on ${url}`);
      }
    });
  }

  return {
    assertClean: () => {
      expect(errors, `Unexpected runtime errors:\n${errors.join("\n")}`).toEqual([]);
    },
  };
}

export async function enterHome(page: Page, locale: LocaleCode = "en") {
  const meta = LOCALES.find((l) => l.code === locale)!;
  const copy = COPIES[locale];
  await page.goto("/", { waitUntil: "domcontentloaded" });
  const tile = page.locator(".language-tile", { hasText: meta.nativeLabel });
  await expect(tile).toBeVisible();
  await tile.click();

  await expect(page.locator(".location-screen h1")).toBeVisible();
  await page.getByRole("button", { name: copy.enterManually }).click();
  await expect(page.locator(".bottom-sheet")).toBeVisible();
  await page.getByRole("button", { name: copy.saveLocation }).click();
  await expect(page.locator(".home-screen")).toBeVisible();
}
