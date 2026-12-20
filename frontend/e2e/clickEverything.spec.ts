import { expect, test } from "@playwright/test";
import { COPIES, LOCALES, attachStrictGuards, enterHome } from "./helpers";

test.describe("Click-Everything & i18n Completeness across 5 languages", () => {
  for (const loc of LOCALES) {
    test(`[${loc.code}] every interactive screen, sheet, button & provenance chip works cleanly`, async ({
      page,
    }) => {
      test.slow();
      const guards = attachStrictGuards(page);
      const t = COPIES[loc.code];

      await page.goto("/", { waitUntil: "domcontentloaded" });

      // Language screen
      await expect(page.locator(".language-screen")).toBeVisible();
      await page.locator(".language-tile", { hasText: loc.nativeLabel }).click();

      // Home Clutter Audit: zero top notice banners or offline strips; connection status is a header dot
      await expect(page.locator(".ai-notice-banner")).toHaveCount(0);
      await expect(page.locator(".offline-mode-strip")).toHaveCount(0);

      // Location manual sheet snap & close + cycle district
      await page.getByRole("button", { name: t.enterManually }).click();
      const locDialog = page.getByRole("dialog");
      await expect(locDialog).toBeVisible();
      await locDialog.getByRole("button", { name: t.sheetExpand }).click();
      await expect(locDialog.getByRole("button", { name: t.sheetCollapse })).toBeVisible();
      await locDialog.getByRole("button", { name: t.district }).click();
      await locDialog.getByRole("button", { name: t.saveLocation }).click();
      await expect(page.locator(".home-screen")).toBeVisible();

      // Home header connection dot opens short status popover
      await page.getByTestId("home-connection-dot").click();
      await expect(page.getByTestId("home-connection-popover")).toBeVisible();
      await page.getByTestId("home-connection-dot").click();

      // 1. AdvisorDaysSheet open -> provenance -> Escape close
      await page.locator(".rain-strip").click();
      await expect(page.getByRole("dialog")).toBeVisible();
      await expect(page.getByRole("dialog").locator(".provenance-chip")).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog")).toHaveCount(0);

      // Open Home "More" drawer for secondary tools (Mandi, Planner, Scan, Fields)
      await page.getByTestId("home-more-btn").click();
      await expect(page.getByTestId("home-more-drawer")).toBeVisible();

      // 2. MandiSheet -> select commodity chip -> provenance -> close button
      await page.locator(".home-more-drawer button", { hasText: t.mandiTitle }).click();
      const mandiDialog = page.getByRole("dialog");
      await expect(mandiDialog).toBeVisible();
      await mandiDialog.getByRole("button", { name: "RAGI" }).click();
      await expect(mandiDialog.locator(".provenance-chip")).toBeVisible({ timeout: 25_000 });
      await mandiDialog.getByRole("button", { name: t.close }).click();

      // 3. PlannerSheet -> crop chip -> download .ics & provenance -> close
      await page.locator(".home-more-drawer button", { hasText: t.plannerTitle }).click();
      const plannerDialog = page.getByRole("dialog");
      await expect(plannerDialog).toBeVisible();
      await plannerDialog.getByRole("button", { name: "TUR" }).click();
      await expect(plannerDialog.locator(".provenance-chip")).toBeVisible({ timeout: 25_000 });
      await plannerDialog.getByRole("button", { name: t.close }).click();

      // 4. AskAdvisorScreen navigation & controls (live SSE tested in en to respect Groq TPD cap)
      await page.locator(".home-secondary-row button", { hasText: t.askAdvisorTitle }).click();
      await expect(page.locator(".ask-screen")).toBeVisible();
      if (loc.code === "en") {
        await page.locator(".ask-textarea").fill("What is PM-KISAN scheme?");
        await page.getByRole("button", { name: t.askSubmit }).click();
        await expect(
          page.locator(".ask-answer-card").or(page.locator(".ask-kcc-link")),
        ).toBeVisible({ timeout: 25_000 });
      }
      await page.locator(".inner-header button").first().click();
      await expect(page.locator(".home-screen")).toBeVisible();

      // 5. Soil Card Scan -> Manual review -> enter valid NPK/pH -> save
      await page.getByTestId("home-more-btn").click();
      await page.locator(".home-more-drawer button", { hasText: t.scanCard }).click();
      await expect(page.locator(".scan-screen")).toBeVisible();
      await page.getByRole("button", { name: t.enterManuallyValues }).click();
      await expect(page.locator(".soil-review-screen")).toBeVisible();
      await page.getByLabel("pH", { exact: true }).fill("6.8");
      await page.getByLabel("N", { exact: true }).fill("45");
      await page.getByLabel("P", { exact: true }).fill("28");
      await page.getByLabel("K", { exact: true }).fill("36");
      await page.getByRole("button", { name: t.looksRight }).click();
      await expect(page.locator(".home-screen")).toBeVisible();

      // 6. My Fields -> open real AddFieldSheet -> enter real name & crop recommendation -> SeasonCheckIn -> back home
      await page.getByTestId("home-more-btn").click();
      await page.locator(".home-more-drawer button", { hasText: t.myFields }).click();
      await expect(page.locator(".my-fields-screen")).toBeVisible();
      await page.getByRole("button", { name: t.addFirstField }).click();
      const addDialog = page.getByRole("dialog");
      await expect(addDialog).toBeVisible();
      await addDialog.locator('.add-field-input[type="text"]').fill("North Plot");
      await addDialog.getByRole("button", { name: t.addFieldSaveBtn }).click();
      await expect(page.locator(".saved-field-card").first()).toContainText("North Plot");
      await page
        .locator(".saved-field-card")
        .first()
        .getByRole("button", { name: t.seasonCheckIn })
        .click();
      await expect(page.locator(".check-in-screen")).toBeVisible();
      await page.locator(".feeling-grid > button").first().click();
      await page.getByRole("button", { name: t.save }).click();
      await expect(page.locator(".thanks-screen")).toBeVisible();
      await page.getByRole("button", { name: t.backToFields }).click();
      await page.locator(".inner-header button").first().click();

      // 7. Settings -> toggles + Push status provenance + How It Works + System States
      await page.getByRole("button", { name: t.settings }).click();
      await expect(page.locator(".settings-screen")).toBeVisible();
      await expect(page.locator(".push-status-card .provenance-chip")).toBeVisible();
      await page.locator(".big-switch-row").nth(1).click(); // high contrast
      await expect(page.locator(".app-shell.high-contrast")).toBeVisible();
      await page.locator(".big-switch-row").nth(1).click(); // back to normal contrast
      await page.getByRole("button", { name: t.howSuggestionsWork }).click();
      await expect(page.locator(".how-screen")).toBeVisible();
      await page.locator(".inner-header button").first().click();
      await page.getByRole("button", { name: t.connectionPermissions }).click();
      await expect(page.locator(".states-screen")).toBeVisible();
      await page.locator(".system-state-card button").last().click(); // install sheet
      await expect(page.getByRole("dialog")).toBeVisible();
      await page.getByRole("button", { name: t.gotIt }).click();
      await page.locator(".inner-header button").first().click();
      await page.locator(".inner-header button").first().click();

      // 8. Full Question Flow -> Soil test step (Skip) -> Review -> Results -> WhySheet -> Compare -> Share
      await page.getByRole("button", { name: t.findCrop, exact: true }).click();
      await expect(page.locator(".soil-test-step-screen")).toBeVisible();
      await page.locator(".tile-skip").click();
      await expect(page.locator(".question-screen")).toBeVisible();
      // Open & close SoilTestSheet on step 0
      await page.locator(".not-sure-button").click();
      await expect(page.getByRole("dialog")).toBeVisible();
      await page.getByRole("button", { name: t.soilTestAction }).click();
      // Select first soil option & proceed
      await page.locator(".question-options button").first().click();
      await page.locator(".question-primary button").click();
      await page.locator(".question-options button").first().click();
      await page.locator(".question-primary button").click();
      await page.locator(".question-options button").nth(1).click();
      await page.locator(".question-primary button").click();
      await page.locator(".question-options button").first().click();
      await page.locator(".question-primary button").click();

      await expect(page.locator(".answer-review-screen")).toBeVisible();
      await page.getByRole("button", { name: t.showMyCrops }).click();

      await expect(page.locator(".results-screen")).toBeVisible({ timeout: 15_000 });
      // Sources link opens friendly SourcesSheet without internal filenames
      await page.getByTestId("results-sources-link").click();
      await expect(page.getByTestId("sources-sheet-list")).toBeVisible();
      const sourcesText = await page.getByTestId("sources-sheet-list").innerText();
      expect(sourcesText).not.toMatch(/crops\.json|rules\.db|\.json/i);
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog")).toHaveCount(0);

      // Verify no raw placeholder strings leaked in UI body
      const bodyText = await page.locator("body").innerText();
      expect(bodyText).not.toMatch(/\{[a-zA-Z_]+\}/);
      expect(bodyText).not.toContain("undefined");

      // Top Crop Tabs + 2-Section Dynamic Breakdown (Reason + Single-Line Month-Filtered Graph) + More/Compare + WhySheet
      await page.locator(".result-fit-button").click();
      await expect(page.getByRole("dialog")).toBeVisible();
      await expect(page.getByTestId("breakdown-reason-section")).toBeVisible();
      await expect(page.getByTestId("breakdown-graph-section")).toBeVisible();
      await page.locator('[data-filter-month="7"]').click();
      await page.locator('[data-filter-rain="low"]').click();
      await expect(page.getByTestId("breakdown-graph-analysis")).toBeVisible();
      await page.locator('[data-graph-metric="rainfall"]').click();
      await expect(page.getByTestId("dynamic-breakdown-svg")).toBeVisible();
      await page.locator('[data-filter-month="all"]').click();
      await page.locator('[data-graph-window="5y"]').click();
      await page.getByTestId("graph-table-toggle").click();
      await expect(page.locator("table.cross-section-table")).toBeVisible();
      await page.locator('[data-graph-metric="price"]').click();
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog")).toHaveCount(0);

      await page.locator(".crop-top-tabs button").nth(1).click();
      await page.getByTestId("results-more-btn").click();
      await page
        .getByTestId("results-more-menu")
        .getByRole("menuitem", { name: t.compareAll3 })
        .click();
      await expect(page.getByRole("dialog")).toBeVisible();
      await page.keyboard.press("Escape");

      await page.locator(".why-handle").click();
      await expect(page.locator(".why-sheet.is-open")).toBeVisible();
      await expect(page.getByTestId("why-sheet-content")).toBeVisible();
      await expect(page.locator(".why-warnings-list .why-warning-item").first()).toBeVisible();

      guards.assertClean();
    });
  }

  test("home entry helper works cleanly", async ({ page }) => {
    await enterHome(page, "en");
    await expect(page.locator(".home-screen h1")).toBeVisible();
  });
});
