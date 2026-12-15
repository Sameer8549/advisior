import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { COPIES, attachStrictGuards, enterHome } from "./helpers";

const SCREENSHOT_DIR = path.resolve(process.cwd(), "e2e/screenshots");

test.describe("Botanical Crop SVGs, Growth Scrubber & /dev/plants Baselines", () => {
  test("/dev/plants renders all 8 crops x 5 stages x 3 sizes with exact aria labels and screenshot baseline", async ({
    page,
  }) => {
    const guards = attachStrictGuards(page);
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto("/dev/plants", { waitUntil: "domcontentloaded" });
    await expect(page.getByTestId("dev-plants-screen")).toBeVisible();

    // Verify all 8 crops are present
    const cropIds = ["tur", "jowar", "cotton", "rice", "maize", "ragi", "groundnut", "sugarcane"];
    for (const id of cropIds) {
      await expect(page.locator(`[data-crop-card="${id}"]`)).toBeVisible();
    }

    // Exact prompt accessibility name check
    await expect(
      page.getByRole("img", { name: "Rice plant at flowering stage, day 70" }).first(),
    ).toBeVisible();

    // Confirm 8 * 5 * 3 = 120 crop-stage-size SVGs with strictly ordered size widths (sm < md < lg)
    const slotCount = await page.locator("[data-size-slot] svg[role='img']").count();
    expect(slotCount).toBe(120);

    const sizeCheck = await page.evaluate(() => {
      const sm =
        document.querySelector('[data-size-slot="rice-flowering-sm"] svg')?.getBoundingClientRect()
          .width ?? 0;
      const md =
        document.querySelector('[data-size-slot="rice-flowering-md"] svg')?.getBoundingClientRect()
          .width ?? 0;
      const lg =
        document.querySelector('[data-size-slot="rice-flowering-lg"] svg')?.getBoundingClientRect()
          .width ?? 0;
      return { sm, md, lg };
    });
    expect(sizeCheck.sm).toBeGreaterThan(40);
    expect(sizeCheck.md).toBeGreaterThan(sizeCheck.sm);
    expect(sizeCheck.lg).toBeGreaterThan(sizeCheck.md);

    const axe = await new AxeBuilder({ page }).analyze();
    const serious = axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious, `Axe issues on /dev/plants: ${JSON.stringify(serious)}`).toEqual([]);

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "dev-plants-showcase.png"),
      fullPage: true,
    });

    guards.assertClean();
  });

  test("ResultsScreen displays crop beside title/stats, interactive growth scrubber, and breakdown soil roots", async ({
    page,
  }) => {
    const guards = attachStrictGuards(page);
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

    await page.setViewportSize({ width: 390, height: 844 });
    await enterHome(page, "en");

    await page.getByRole("button", { name: COPIES.en.findCrop, exact: true }).click();
    await expect(page.locator(".soil-test-step-screen")).toBeVisible();
    await page.locator(".tile-skip").click();

    for (let s = 0; s < 4; s += 1) {
      await page.locator(".question-options button").first().click();
      await page.locator(".question-primary button").click();
    }
    await expect(page.locator(".answer-review-screen")).toBeVisible();
    await page.getByRole("button", { name: COPIES.en.showMyCrops }).click();
    await expect(page.locator(".results-screen")).toBeVisible();

    // Check botanical plant sits cleanly beside hero copy with zero horizontal overflow
    const layoutInfo = await page.evaluate(() => {
      const heroCopy = document.querySelector(".poster-hero-copy")?.getBoundingClientRect();
      const heroPlant = document
        .querySelector(".poster-hero-plant svg[role='img']")
        ?.getBoundingClientRect();
      return {
        overflowX: document.documentElement.scrollWidth > window.innerWidth,
        copyLeft: heroCopy?.left ?? 0,
        plantLeft: heroPlant?.left ?? 0,
        plantWidth: heroPlant?.width ?? 0,
      };
    });
    expect(layoutInfo.overflowX).toBe(false);
    expect(layoutInfo.plantWidth).toBeGreaterThan(80);
    expect(layoutInfo.plantLeft).toBeGreaterThan(layoutInfo.copyLeft);

    const plantImg = page.locator(".poster-hero-plant svg[role='img']");
    const initialAria = await plantImg.getAttribute("aria-label");
    expect(initialAria).toMatch(/plant at .* stage, day \d+/i);

    // Toggle scrubber open, then scrub to germination and then maturity
    await page.getByTestId("toggle-growth-scrubber").click();
    await page.getByRole("button", { name: /Germination/i }).click();
    const germAria = await plantImg.getAttribute("aria-label");
    expect(germAria).toContain("germination stage");
    const germMonth = await page.getByTestId("growth-month-pill").textContent();

    await page.getByRole("button", { name: /Maturity/i }).click();
    const matureAria = await plantImg.getAttribute("aria-label");
    expect(matureAria).toContain("maturity stage");
    const matureMonth = await page.getByTestId("growth-month-pill").textContent();
    expect(matureMonth).not.toBe(germMonth);

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "results-growth-scrubber.png"),
    });

    // Open Fit Breakdown sheet and confirm crop stands on soil block with roots below ground
    await page.locator(".result-fit-button").click();
    await expect(page.locator(".breakdown-soil-plant-stage svg[role='img']")).toBeVisible();
    await expect(page.locator(".breakdown-soil-plant-stage .plant-roots")).toBeVisible();

    guards.assertClean();
  });
});
