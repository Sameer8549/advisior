import { expect, test } from "@playwright/test";
import { COPIES, LOCALES, attachStrictGuards } from "./helpers";

test.describe("ISRIC SoilGrids Auto-Detect & Explicit Confirmation across 5 Languages", () => {
  for (const loc of LOCALES) {
    test(`[${loc.code}] auto-detects soil with uncertainty & disclaimer, never auto-fills, and shows depth box in Breakdown`, async ({
      page,
    }) => {
      test.slow();
      const guards = attachStrictGuards(page);
      const t = COPIES[loc.code];

      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto("/", { waitUntil: "domcontentloaded" });

      await page.locator(".language-tile", { hasText: loc.nativeLabel }).click();
      await page.getByRole("button", { name: t.enterManually }).click();
      await page.getByRole("button", { name: t.saveLocation }).click();

      await page.getByRole("button", { name: t.findCrop, exact: true }).click();
      await expect(page.locator(".soil-test-step-screen")).toBeVisible();
      await page.locator(".tile-skip").click();

      // Click Auto-detect my soil on Q1
      await expect(page.getByTestId("auto-detect-soil-btn")).toBeVisible();
      await page.getByTestId("auto-detect-soil-btn").click();

      const card = page.getByTestId("soil-estimate-card");
      await expect(card).toBeVisible({ timeout: 15000 });
      const cardText = await card.innerText();
      expect(cardText).toContain(t.ux.soilAutoDetect.disclaimer);

      // Must NOT auto-select or proceed without explicit farmer confirmation
      await expect(page.locator(".question-option.is-selected")).toHaveCount(0);

      // Confirm suggested soil
      await page.getByTestId("use-suggested-soil-btn").click();
      await expect(page.locator(".question-option.is-selected")).toHaveCount(1);

      // Proceed through Q1 -> Q2 (season), Q3 (rain), Q4 (water)
      await page.locator(".question-primary button").click();
      await page.locator(".question-options .question-option").first().click();
      await page.locator(".question-primary button").click();
      await page.locator(".question-options .question-option").nth(1).click();
      await page.locator(".question-primary button").click();
      await page.locator(".question-options .question-option").first().click();
      await page.locator(".question-primary button").click();

      // Review -> Submit -> Results -> Breakdown
      await page.getByRole("button", { name: t.showMyCrops }).click();
      await expect(page.locator(".result-fit-button")).toBeVisible({ timeout: 15000 });
      await page.locator(".result-fit-button").click();

      await expect(page.getByTestId("breakdown-soil-depth-box")).toBeVisible({ timeout: 15000 });
      const depthText = await page.getByTestId("breakdown-soil-depth-box").innerText();
      expect(depthText).toContain(t.ux.soilAutoDetect.disclaimer);

      guards.assertClean();
    });
  }
});
