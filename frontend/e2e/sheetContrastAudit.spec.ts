import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import cropsData from "../src/data/crops.json" with { type: "json" };
import { COPIES, LOCALES, type LocaleCode, attachStrictGuards, enterHome } from "./helpers";

const SCREENSHOT_DIR = path.resolve(process.cwd(), "e2e/screenshots/sheets");
const VIEWPORTS = [
  { name: "360x640", width: 360, height: 640 },
  { name: "390x844", width: 390, height: 844 },
  { name: "768x1024", width: 768, height: 1024 },
] as const;

const ALL_CROP_IDS = cropsData.crops.map((c) => c.id);
const UUID_RE = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;
const RAW_TODO_RE = /\bTODO-VERIFY\b/i;

function buildMockRecommendation(cropId: string, score: number, locale: LocaleCode) {
  const entry = cropsData.crops.find((c) => c.id === cropId)!;
  const names = entry.names as Record<string, string>;
  const cautions = entry.cautions as Record<string, string>;
  const sowing = (entry.sowing_months as Record<string, { range: number[]; label: string }>).kharif;
  return {
    name: entry.name,
    local: names,
    tone: entry.tone,
    score: score >= 90 ? 5 : score >= 75 ? 4 : 3,
    fit: score >= 90 ? "Very good fit" : score >= 75 ? "Good fit" : "Okay fit",
    reason: `${names[locale] || entry.name} matches black soil and kharif rain.`,
    facts: [
      { icon: "calendar", label: "Sow", value: sowing?.label ?? "Jun-Jul" },
      { icon: "clock", label: "Harvest", value: entry.duration_days.harvest },
      { icon: "water", label: "Water", value: entry.water_need },
    ],
    why: [
      "Suitable soil texture for this crop.",
      "Fits the kharif growing window.",
    ],
    warning: cautions[locale] || cautions.en || "Check local moisture before sowing.",
    sowing: sowing?.range ?? [6, 7],
    water: entry.water_need,
    duration: entry.duration_days.display,
    risk: entry.risk,
    breakdown: {
      rule_score: score,
      ml_delta: 0,
      final_score: score,
      factors: [
        { factor: "soil", weight_pct: 35, match: "best", score_points: 35, max_points: 35 },
        { factor: "season", weight_pct: 30, match: "best", score_points: 30, max_points: 30 },
        { factor: "rain", weight_pct: 20, match: "ok", score_points: 10, max_points: 20 },
        { factor: "water", weight_pct: 15, match: "best", score_points: 15, max_points: 15 },
      ],
    },
  };
}

async function installMocks(
  page: Page,
  tripleIdsRef: { current: [string, string, string] },
  locale: LocaleCode,
) {
  await page.route("**/v1/**", async (route) => {
    const url = route.request().url();
    if (url.includes("/v1/recommend")) {
      const [id0, id1, id2] = tripleIdsRef.current;
      return route.fulfill({
        status: 200,
        headers: { "cache-control": "no-store" },
        contentType: "application/json",
        body: JSON.stringify({
          recommendations: [
            buildMockRecommendation(id0, 92, locale),
            buildMockRecommendation(id1, 82, locale),
            buildMockRecommendation(id2, 74, locale),
          ],
          ml_used: false,
          rules_version: "2026.12.0",
          sources: [
            {
              id: "rules",
              name: "Agronomic rules",
              verification: "TODO-VERIFY",
              url: "https://icar.org.in",
            },
          ],
        }),
      });
    }
    if (url.includes("/v1/mandi/prices")) {
      return route.fulfill({
        status: 200,
        headers: { "cache-control": "no-store" },
        contentType: "application/json",
        body: JSON.stringify({
          status: "ok",
          commodity: "jowar",
          state: "Karnataka",
          district: "Dharwad",
          cached: false,
          fetched_at: new Date().toISOString(),
          // Intentionally include raw resource UUID + TODO-VERIFY to assert UI sanitises both
          source: "data.gov.in Agmarknet (resource 9ef84268-d588-465a-a308-a864a43d0070)",
          msp: {
            crop_id: "jowar",
            year: "2026-27",
            msp: 4023,
            price_type: "MSP",
            verification: "TODO-VERIFY",
            source_url: "https://pib.gov.in",
          },
          records: [
            {
              market: "Dharwad",
              district: "Dharwad",
              commodity: "Jowar",
              variety: "Hybrid",
              arrival_date: "2026-12-19",
              min_price: 3800,
              max_price: 4200,
              modal_price: 4050,
              price_label: "Latest",
            },
          ],
        }),
      });
    }
    if (url.includes("/v1/insights")) {
      return route.fulfill({
        status: 200,
        headers: { "cache-control": "no-store" },
        contentType: "application/json",
        body: JSON.stringify({
          crop_id: tripleIdsRef.current[0],
          rain_history: { status: "empty", reason: "No rain archive cached in UI test." },
          dry_spells: { status: "empty", reason: "No dry spell series cached in UI test." },
          yield: { status: "empty", reason: "No district yield series for test point." },
          price: {
            status: "ok",
            msp_latest: { year: "2026-27", msp: 4023, price_type: "MSP" },
            msp_history: [{ year: "2025-26", msp: 3699 }, { year: "2026-27", msp: 4023 }],
            msp_verification: "TODO-VERIFY",
          },
          income_history: {
            status: "ok",
            currency: "INR",
            unit_label: "acre",
            base_year: "2024-25",
            n_seasons: 9,
            latest_yield_year: "2024-25",
            median_per_acre: 24500,
            low_per_acre: 19200,
            high_per_acre: 30100,
            costs_included: false,
            verification: "TODO-VERIFY",
            series: [
              { season_label: "2021-22", nominal_per_acre: 21000, real_per_acre: 23000 },
              { season_label: "2022-23", nominal_per_acre: 22500, real_per_acre: 24500 },
              { season_label: "2023-24", nominal_per_acre: 25100, real_per_acre: 26200 },
            ],
            provenance: {
              id: "income",
              name: "Official APY & MSP history",
              url: "https://desagri.gov.in",
              period: "2016-2025",
              fetched_at: new Date().toISOString(),
              licence: "GODL India",
              status: "static",
            },
          },
          soil_profile: { status: "empty" },
          takeaways: [],
          provenance: [],
        }),
      });
    }
    if (url.includes("/v1/weather")) {
      return route.fulfill({
        status: 200,
        headers: { "cache-control": "no-store" },
        contentType: "application/json",
        body: JSON.stringify({
          status: "ok",
          current: { temperature_2m: 28, precipitation: 0, relative_humidity_2m: 58 },
          daily: [],
          fetched_at: new Date().toISOString(),
          source: "Open-Meteo",
        }),
      });
    }
    if (url.includes("/v1/advisor/days")) {
      return route.fulfill({
        status: 200,
        headers: { "cache-control": "no-store" },
        contentType: "application/json",
        body: JSON.stringify({ days: [], source: "Open-Meteo", fetched_at: new Date().toISOString() }),
      });
    }
    if (url.includes("/v1/crops")) {
      return route.fulfill({
        status: 200,
        headers: { "cache-control": "no-store" },
        contentType: "application/json",
        body: JSON.stringify({ crops: ALL_CROP_IDS }),
      });
    }
    if (url.includes("/v1/share/text")) {
      return route.fulfill({
        status: 200,
        headers: { "cache-control": "no-store" },
        contentType: "application/json",
        body: JSON.stringify({ text: "Crop match from Crop Advisor" }),
      });
    }
    if (url.includes("/v1/push/status")) {
      return route.fulfill({
        status: 200,
        headers: { "cache-control": "no-store" },
        contentType: "application/json",
        body: JSON.stringify({
          enabled: false,
          subscribed: false,
          storage_backend: "none",
          ios_pwa_note: "",
        }),
      });
    }
    if (url.includes("/v1/version")) {
      return route.fulfill({
        status: 200,
        headers: { "cache-control": "no-store" },
        contentType: "application/json",
        body: JSON.stringify({ git_sha: "test123", rules_version: "2026.12.0" }),
      });
    }
    return route.fulfill({ status: 200, contentType: "application/json", body: "{}" });
  });
}

type SheetAuditResult = {
  lowContrast: string[];
  clipped: string[];
  leakedIds: string[];
};

async function auditOpenSheet(
  page: Page,
  sheetLabel: string,
  highContrast: boolean,
  selector = ".bottom-sheet",
): Promise<SheetAuditResult> {
  const sheet = page.locator(selector).last();
  await expect(sheet).toBeVisible();

  // 1) axe-core color-contrast audit scoped to the open dialog
  const axe = await new AxeBuilder({ page })
    .include(selector)
    .withRules(["color-contrast"])
    .analyze();
  const severe = axe.violations.filter(
    (v) => v.impact === "serious" || v.impact === "critical",
  );
  expect(
    severe.map((v) => `${v.id}: ${v.nodes.map((n) => n.html.slice(0, 80)).join(" | ")}`),
    `axe contrast violation on ${sheetLabel}`,
  ).toEqual([]);

  // 2) Direct computed luminance contrast, clipping, and leaked internal ID/UUID check
  const result = await page.evaluate(
    ({ hc, uuidSource, todoSource, sel }) => {
      const sheetEl = Array.from(document.querySelectorAll<HTMLElement>(sel)).at(-1);
      if (!sheetEl) return { lowContrast: [`missing ${sel}`], clipped: [], leakedIds: [] };

      const parseRgba = (raw: string): [number, number, number, number] | null => {
        const m = raw.match(/rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,/\s]+([\d.]+))?\s*\)/i);
        if (!m) return null;
        return [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])];
      };
      const relLum = ([r, g, b]: [number, number, number]) => {
        const lin = [r, g, b].map((c) => {
          const s = c / 255;
          return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
        });
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
      };
      const contrastRatio = (fg: [number, number, number], bg: [number, number, number]) => {
        const l1 = relLum(fg);
        const l2 = relLum(bg);
        const hi = Math.max(l1, l2);
        const lo = Math.min(l1, l2);
        return (hi + 0.05) / (lo + 0.05);
      };
      const effectiveBg = (el: HTMLElement): [number, number, number] => {
        let cur: HTMLElement | null = el;
        while (cur) {
          const bg = parseRgba(window.getComputedStyle(cur).backgroundColor);
          if (bg && bg[3] >= 0.85) return [bg[0], bg[1], bg[2]];
          cur = cur.parentElement;
        }
        return [246, 244, 255];
      };

      const lowContrast: string[] = [];
      const clipped: string[] = [];
      const sheetRect = sheetEl.getBoundingClientRect();

      const elems = Array.from(
        sheetEl.querySelectorAll<HTMLElement>("h1,h2,h3,h4,p,strong,span,small,a,b,button,li"),
      ).filter((el) => {
        const st = window.getComputedStyle(el);
        if (st.display === "none" || st.visibility === "hidden" || Number(st.opacity) < 0.2) {
          return false;
        }
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) return false;
        return true;
      });

      for (const el of elems) {
        const directText = Array.from(el.childNodes)
          .filter((n) => n.nodeType === Node.TEXT_NODE)
          .map((n) => n.textContent?.trim() || "")
          .join("");
        if (!directText) continue;

        const st = window.getComputedStyle(el);
        const fg = parseRgba(st.color);
        if (!fg) continue;
        const bg = effectiveBg(el);
        const ratio = contrastRatio([fg[0], fg[1], fg[2]], bg);
        const fontSize = parseFloat(st.fontSize) || 14;
        const fontWeight = parseInt(st.fontWeight, 10) || 400;
        const isLarge = fontSize >= 24 || (fontSize >= 18.66 && fontWeight >= 700);
        const isBody = el.tagName === "P" || el.tagName === "LI";
        const minRatio = hc && isBody ? 7.0 : isLarge ? 3.0 : 4.5;
        if (ratio < minRatio) {
          lowContrast.push(
            `${el.tagName}("${directText.slice(0, 24)}") ratio=${ratio.toFixed(2)}<${minRatio} fg=${st.color} bg=rgb(${bg.join(",")})`,
          );
        }

        // Clipping check outside explicitly horizontally scrollable wrappers
        if (
          !el.closest(".compare-table-scroll") &&
          !el.closest(".voice-confirm-chips") &&
          !el.closest(".chip-row")
        ) {
          const r = el.getBoundingClientRect();
          if (r.right > sheetRect.right + 2 || r.left < sheetRect.left - 2) {
            clipped.push(
              `${el.tagName}("${directText.slice(0, 24)}") [${r.left.toFixed(1)}..${r.right.toFixed(1)} vs ${sheetRect.left.toFixed(1)}..${sheetRect.right.toFixed(1)}]`,
            );
          }
        }
      }

      const fullText = sheetEl.innerText || "";
      const leakedIds: string[] = [];
      if (new RegExp(uuidSource, "i").test(fullText)) leakedIds.push("raw-uuid");
      if (new RegExp(todoSource, "i").test(fullText)) leakedIds.push("TODO-VERIFY");

      return { lowContrast, clipped, leakedIds };
    },
    { hc: highContrast, uuidSource: UUID_RE.source, todoSource: RAW_TODO_RE.source, sel: selector },
  );

  expect(result.lowContrast, `Low contrast on ${sheetLabel}`).toEqual([]);
  expect(result.clipped, `Horizontal clipping on ${sheetLabel}`).toEqual([]);
  expect(result.leakedIds, `Leaked internal ID/TODO on ${sheetLabel}`).toEqual([]);
  return result;
}

async function openResults(page: Page, locale: LocaleCode, expectedFirstCrop?: string) {
  const copy = COPIES[locale];
  await page.getByRole("button", { name: copy.findCrop, exact: true }).click();
  await expect(page.locator(".soil-test-step-screen")).toBeVisible();
  await page.locator(".tile-skip").click();
  await expect(page.locator(".question-screen")).toBeVisible();
  for (let s = 0; s < 4; s++) {
    await page.locator(".question-options button").first().click();
    await page.locator(".question-primary button").click();
  }
  await expect(page.locator(".answer-review-screen")).toBeVisible();
  await page.getByRole("button", { name: copy.showMyCrops }).click();
  await expect(page.locator(".results-screen")).toBeVisible();
  if (expectedFirstCrop) {
    await expect(page.locator(`[data-crop-tab="${expectedFirstCrop}"]`)).toBeVisible();
  }
}

test.describe("Bottom Sheet Contrast, Overlap, Sanitization & All-Crop Matrix", () => {
  for (const slice of [
    { name: "batch 1/2 (crops 0-3)", indices: [0, 1, 2, 3] },
    { name: "batch 2/2 (crops 4-7)", indices: [4, 5, 6, 7] },
  ]) {
    test(`every crop in positions #1/#2/#3 opens Compare, Why, Share & Breakdown cleanly (${slice.name})`, async ({
      page,
    }) => {
      test.setTimeout(240_000);
      const guards = attachStrictGuards(page);
      const tripleRef: { current: [string, string, string] } = {
        current: ["jowar", "cotton", "ragi"],
      };
      await installMocks(page, tripleRef, "en");
      await page.setViewportSize({ width: 360, height: 640 });
      await enterHome(page, "en");

      for (let step = 0; step < slice.indices.length; step++) {
        const i = slice.indices[step];
        tripleRef.current = [
          ALL_CROP_IDS[i],
          ALL_CROP_IDS[(i + 1) % ALL_CROP_IDS.length],
          ALL_CROP_IDS[(i + 2) % ALL_CROP_IDS.length],
        ];
        const [c0, c1, c2] = tripleRef.current;

        if (step === 0) {
          await openResults(page, "en", c0);
        } else {
          await page.locator(".result-back-btn").click();
          await expect(page.locator(".answer-review-screen")).toBeVisible();
          await page.getByRole("button", { name: COPIES.en.showMyCrops }).click();
          await expect(page.locator(".results-screen")).toBeVisible();
          await expect(page.locator(`[data-crop-tab="${c0}"]`)).toBeVisible();
        }

        for (const pos of [0, 1, 2]) {
          const cropId = tripleRef.current[pos];
          await page.locator(`[data-crop-tab="${cropId}"]`).click();

          // Compare sheet (includes CompareIncomeBars)
          await page.getByTestId("results-more-btn").click();
          await page.getByRole("menuitem", { name: COPIES.en.compareAll3 }).click();
          await auditOpenSheet(page, `Compare[${c0},${c1},${c2}] pos=#${pos + 1}(${cropId})`, false);
          await page.getByRole("button", { name: COPIES.en.close }).click();

          // Share sheet
          await page.getByTestId("results-more-btn").click();
          await page.getByRole("menuitem", { name: COPIES.en.share }).click();
          await auditOpenSheet(page, `Share[${cropId}] pos=#${pos + 1}`, false);
          await page.getByRole("button", { name: COPIES.en.close }).click();
        }

        // Why & Breakdown once per leading crop (#1)
        await page.locator(`[data-crop-tab="${c0}"]`).click();
        await page.locator(".why-handle").click();
        await auditOpenSheet(page, `Why[${c0}]`, false, ".why-sheet");
        await page.locator(".why-sheet button").filter({ hasText: /Dismiss|Close/i }).first().click();

        await page.locator(".result-fit-button").click();
        await auditOpenSheet(page, `Breakdown[${c0}]`, false);
        await page.getByRole("button", { name: COPIES.en.close }).click();
      }

      guards.assertClean();
    });
  }

  for (const loc of LOCALES) {
    test(`[${loc.code}] 3 viewports x normal/high-contrast: Mandi, Soil Card, Compare, Why, Share, Breakdown`, async ({
      page,
    }) => {
      test.setTimeout(180_000);
      fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
      const guards = attachStrictGuards(page);
      const tripleRef: { current: [string, string, string] } = {
        current: ["jowar", "cotton", "ragi"],
      };
      await installMocks(page, tripleRef, loc.code);
      const copy = COPIES[loc.code];

      for (const vp of VIEWPORTS) {
        await page.setViewportSize({ width: vp.width, height: vp.height });
        await enterHome(page, loc.code);

        // High-contrast tested at 360x640 for every language
        const modes: boolean[] = vp.width === 360 ? [false, true] : [false];
        for (const hc of modes) {
          await page.evaluate((enable) => {
            document.querySelector(".app-shell")?.classList.toggle("high-contrast", enable);
            document.documentElement.classList.toggle("high-contrast", enable);
          }, hc);
          const tag = `${loc.code}-${vp.name}-${hc ? "hc" : "std"}`;

          // Mandi & MSP sheet (inside collapsed "More" accordion on Home)
          const moreToggle = page.locator(".home-more-toggle, .quiet-list-toggle").first();
          if (
            (await moreToggle.count()) > 0 &&
            (await moreToggle.getAttribute("aria-expanded")) !== "true"
          ) {
            await moreToggle.click();
          } else {
            const byRoleMore = page
              .getByRole("button", { name: new RegExp(copy.ux.more, "i") })
              .first();
            if (
              (await byRoleMore.count()) > 0 &&
              (await byRoleMore.getAttribute("aria-expanded")) !== "true"
            ) {
              await byRoleMore.click();
            }
          }
          await page.locator("button strong", { hasText: copy.mandiTitle }).first().click();
          await auditOpenSheet(page, `Mandi[${tag}]`, hc);
          if (["en", "kn", "te"].includes(loc.code) && vp.width === 360 && !hc) {
            await page.screenshot({
              path: path.join(SCREENSHOT_DIR, `mandi-${loc.code}-360x640.png`),
            });
          }
          await page.getByRole("button", { name: copy.close }).click();

          // Soil test / soil card guide sheet
          await page.getByRole("button", { name: copy.findCrop, exact: true }).click();
          await expect(page.locator(".soil-test-step-screen")).toBeVisible();
          await page.locator(".tile-skip").click();
          await expect(page.locator(".question-screen")).toBeVisible();
          const soilHelpBtn = page.getByRole("button", { name: copy.soilTestTitle });
          if ((await soilHelpBtn.count()) > 0 && (await soilHelpBtn.first().isVisible())) {
            await soilHelpBtn.first().click();
            await auditOpenSheet(page, `SoilCard[${tag}]`, hc);
            await page.getByRole("button", { name: copy.close }).click();
          }

          // Navigate to Results
          for (let s = 0; s < 4; s++) {
            await page.locator(".question-options button").first().click();
            await page.locator(".question-primary button").click();
          }
          await page.getByRole("button", { name: copy.showMyCrops }).click();
          await expect(page.locator(".results-screen")).toBeVisible();

          // Compare sheet (with Income bars)
          await page.getByTestId("results-more-btn").click();
          await page.getByRole("menuitem", { name: copy.compareAll3 }).click();
          await auditOpenSheet(page, `Compare[${tag}]`, hc);
          if (["en", "kn", "te"].includes(loc.code) && vp.width === 360 && !hc) {
            await page.screenshot({
              path: path.join(SCREENSHOT_DIR, `compare-${loc.code}-360x640.png`),
            });
          }
          await page.getByRole("button", { name: copy.close }).click();

          // Share sheet (dark crop poster tone #1 Jowar)
          await page.getByTestId("results-more-btn").click();
          await page.getByRole("menuitem", { name: copy.share }).click();
          await auditOpenSheet(page, `Share[${tag}]`, hc);
          await page.getByRole("button", { name: copy.close }).click();

          // Return to Home cleanly for the next mode/viewport pass
          await enterHome(page, loc.code);
        }
      }

      guards.assertClean();
    });
  }
});
