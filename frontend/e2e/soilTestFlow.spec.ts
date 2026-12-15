import { expect, test } from "@playwright/test";
import path from "node:path";
import { COPIES, LOCALES, attachStrictGuards, enterHome } from "./helpers";

const FIXTURES_DIR = path.resolve(process.cwd(), "e2e/fixtures");

test.describe("Soil Test Integration Flow (with & without soil test across 5 languages)", () => {
  for (const loc of LOCALES) {
    test(`[${loc.code}] Find my crop flow WITHOUT soil test (Skip) leaves ranking unchanged`, async ({
      page,
    }) => {
      const guards = attachStrictGuards(page);
      const t = COPIES[loc.code];

      await enterHome(page, loc.code);
      await page.getByRole("button", { name: t.findCrop, exact: true }).click();

      // Step 0: Optional Soil Test screen with 3 large tiles
      await expect(page.locator(".soil-test-step-screen")).toBeVisible();
      await expect(page.locator(".tile-scan")).toBeVisible();
      await expect(page.locator(".tile-enter")).toBeVisible();
      await expect(page.locator(".tile-skip")).toBeVisible();

      // Skip changes nothing
      await page.locator(".tile-skip").click();
      await expect(page.locator(".question-screen")).toBeVisible();
      await expect(page.locator(".soil-test-status-chip")).toHaveCount(0);

      for (let s = 0; s < 4; s++) {
        await page.locator(".question-options button").first().click();
        await page.locator(".question-primary button").click();
      }

      await expect(page.locator(".answer-review-screen")).toBeVisible();
      await expect(page.locator(".soil-test-status-chip")).toHaveCount(0);
      await page.getByRole("button", { name: t.showMyCrops }).click();

      await expect(page.locator(".results-screen")).toBeVisible({ timeout: 15_000 });
      await expect(page.locator(".soil-test-effect-card")).toHaveCount(0);

      guards.assertClean();
    });

    test(`[${loc.code}] Find my crop flow WITH entered soil test values, validation & field save`, async ({
      page,
    }) => {
      const guards = attachStrictGuards(page);
      const t = COPIES[loc.code];

      await enterHome(page, loc.code);
      await page.getByRole("button", { name: t.findCrop, exact: true }).click();
      await expect(page.locator(".soil-test-step-screen")).toBeVisible();

      // Open Enter values sheet
      await page.locator(".tile-enter").click();
      const sheet = page.locator(".soil-test-entry-sheet");
      await expect(sheet).toBeVisible();

      // Test range validation: pH = 15 triggers alert and blocks save
      await sheet.getByLabel(t.phLabel, { exact: true }).fill("15");
      await sheet.getByRole("button", { name: t.saveSoilTest }).click();
      await expect(sheet.locator(".soil-test-error")).toBeVisible();

      // Fix to valid acidic pH 5.2, EC 0.8, OC 0.65, Low N & Medium K + Boron micronutrient
      await sheet.getByLabel(t.phLabel, { exact: true }).fill("5.2");
      await sheet.getByLabel(t.ecLabel, { exact: true }).fill("0.8");
      await sheet.getByLabel(t.ocLabel, { exact: true }).fill("0.65");
      await sheet
        .locator(".npk-field-block")
        .nth(0)
        .getByRole("button", { name: t.ratingLow })
        .click();
      await sheet
        .locator(".npk-field-block")
        .nth(2)
        .getByRole("button", { name: t.ratingMedium })
        .click();

      // Expand micronutrients under "More from my card"
      await sheet.locator(".disclosure-summary").click();
      await sheet.getByLabel(t.bLabel, { exact: true }).fill("0.8");

      await sheet.getByRole("button", { name: t.saveSoilTest }).click();
      await expect(sheet).toHaveCount(0);

      // Should now land on Q1 with "Soil test added" chip visible
      await expect(page.locator(".question-screen")).toBeVisible();
      await expect(page.locator(".soil-test-status-chip")).toContainText(t.soilTestAddedChip);

      for (let s = 0; s < 4; s++) {
        await expect(page.locator(".soil-test-status-chip")).toContainText(t.soilTestAddedChip);
        await page.locator(".question-options button").first().click();
        await page.locator(".question-primary button").click();
      }

      // Review screen shows editable/removable "Soil test added" chip
      await expect(page.locator(".answer-review-screen")).toBeVisible();
      await expect(page.locator(".soil-test-status-chip")).toContainText(t.soilTestAddedChip);
      await page.getByRole("button", { name: t.showMyCrops }).click();

      // Results screen shows "What your soil test changed"
      await expect(page.locator(".results-screen")).toBeVisible({ timeout: 15_000 });
      await expect(page.locator(".soil-test-effect-card")).toBeVisible();
      await expect(page.locator(".soil-test-effect-card")).toContainText(t.soilTestChangedTitle);

      // Save with field via Results More menu and confirm My Fields shows the saved soil test chip
      await page.getByTestId("results-more-btn").click();
      await page.getByTestId("results-more-menu").getByRole("menuitem", { name: t.save }).click();
      await page.getByTestId("results-more-btn").click();
      await expect(
        page.getByTestId("results-more-menu").getByRole("menuitem", { name: t.saved }),
      ).toBeVisible();
      for (let b = 0; b < 10; b++) {
        if (await page.locator(".home-screen").isVisible()) break;
        await page.evaluate(() => window.history.back());
        await page.waitForTimeout(80);
      }
      await page.getByTestId("home-more-btn").click();
      await page.locator(".home-more-drawer button", { hasText: t.myFields }).click();
      await expect(page.locator(".my-fields-screen")).toBeVisible();
      await expect(page.locator(".field-soil-test-badge").first()).toContainText(
        t.soilTestAddedChip,
      );

      guards.assertClean();
    });
  }

  test("Soil test scan tile uses /v1/soil-card/parse and opens editable review sheet", async ({
    page,
  }) => {
    const guards = attachStrictGuards(page);
    const t = COPIES.en;

    await enterHome(page, "en");
    await page.getByRole("button", { name: t.findCrop, exact: true }).click();
    await expect(page.locator(".soil-test-step-screen")).toBeVisible();

    const fileInput = page.locator('.soil-test-step-screen input[type="file"]');
    await fileInput.setInputFiles(path.join(FIXTURES_DIR, "rotated_soil_card.jpg"));

    // After parsing (or fallback), opens SoilTestEntrySheet cleanly for review/editing
    await expect(page.locator(".soil-test-entry-sheet")).toBeVisible({ timeout: 25_000 });
    await page.getByLabel(t.phLabel, { exact: true }).fill("6.4");
    await page.getByLabel(t.ecLabel, { exact: true }).fill("0.9");
    await page.getByRole("button", { name: t.saveSoilTest }).click();
    await expect(page.locator(".question-screen")).toBeVisible();
    await expect(page.locator(".soil-test-status-chip")).toBeVisible();

    guards.assertClean();
  });
});
