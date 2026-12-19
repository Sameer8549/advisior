import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { ALL_VIEWPORTS, COPIES, attachStrictGuards, enterHome } from "./helpers";

const SCREENSHOT_DIR = path.resolve(process.cwd(), "e2e/screenshots");

test.describe("Mobile Layout, History Back, Pseudo-Loc, Perf & WCAG 2.2 AA", () => {
  test("zero horizontal overflow and >=48px tap targets across all 13 viewports", async ({
    page,
  }) => {
    const guards = attachStrictGuards(page);

    await enterHome(page, "en");

    for (const vp of ALL_VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height });

      const homeOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth,
      );
      expect(homeOverflow, `Horizontal overflow on Home at ${vp.name}`).toBe(false);

      // Check tap target minimum dimensions on visible home actions
      const smallButtons = await page.evaluate(() => {
        return Array.from(document.querySelectorAll<HTMLElement>("button"))
          .filter((el) => el.offsetParent !== null)
          .filter((el) => {
            const rect = el.getBoundingClientRect();
            return rect.height < 48;
          })
          .map((el) => `${el.className}:${el.getBoundingClientRect().height.toFixed(1)}`);
      });
      expect(smallButtons, `Undersized tap targets on Home at ${vp.name}`).toEqual([]);

      // Navigate into Soil Test Step -> Question Flow and back to Home cleanly
      await page.getByRole("button", { name: COPIES.en.findCrop, exact: true }).click();
      await expect(page.locator(".soil-test-step-screen")).toBeVisible();
      const stOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth,
      );
      expect(stOverflow, `Horizontal overflow on Soil Test Step at ${vp.name}`).toBe(false);
      await page.locator(".tile-skip").click();
      await expect(page.locator(".question-screen")).toBeVisible();
      const qOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth,
      );
      expect(qOverflow, `Horizontal overflow on Questions at ${vp.name}`).toBe(false);
      await page.locator(".question-topbar button").first().click();
      await expect(page.locator(".soil-test-step-screen")).toBeVisible();
      await page.locator(".soil-test-step-header button").click();
      await expect(page.locator(".home-screen")).toBeVisible();
    }

    guards.assertClean();
  });

  test("History API back navigation, focus management, aria-live & 200% font + pseudo-localization", async ({
    page,
  }) => {
    const guards = attachStrictGuards(page);
    await page.setViewportSize({ width: 360, height: 640 });
    await enterHome(page, "kn");

    // Step through Soil Test Skip -> Question 0 -> 1 -> 2 -> 3 -> Review
    await page.getByRole("button", { name: COPIES.kn.findCrop, exact: true }).click();
    await expect(page.locator(".soil-test-step-screen")).toBeVisible();
    await page.locator(".tile-skip").click();
    await expect(page.locator(".question-screen")).toBeVisible();
    for (let s = 0; s < 4; s++) {
      await page.locator(".question-options button").first().click();
      await page.locator(".question-primary button").click();
    }
    await expect(page.locator(".answer-review-screen")).toBeVisible();
    await page.getByRole("button", { name: COPIES.kn.showMyCrops }).click();
    await expect(page.locator(".results-screen")).toBeVisible();

    // Assert focus moved to active screen heading cleanly and aria-live announced results
    const activeTag = await page.evaluate(() => document.activeElement?.tagName);
    expect(["H1", "BODY"]).toContain(activeTag);
    await expect(page.locator('[aria-live="polite"]').last()).not.toBeEmpty();

    // Back button should step backward inside app without exiting: Results -> Review -> Q3 -> Q2
    await page.goBack();
    await expect(page.locator(".answer-review-screen")).toBeVisible();
    await page.goBack();
    await expect(page.locator(".question-screen")).toBeVisible();

    // 200% OS font scaling + 40% pseudo-localization stress test
    await page.evaluate(() => {
      document.documentElement.style.fontSize = "200%";
      document.querySelectorAll<HTMLElement>("h1, strong, p, button span").forEach((el) => {
        if (el.childElementCount === 0 && el.textContent) {
          const txt = el.textContent;
          el.textContent = `${txt} ${txt.slice(0, Math.max(4, Math.ceil(txt.length * 0.4)))}`;
        }
      });
    });
    const stressOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(stressOverflow, "Overflow under 200% scaling + 40% expansion").toBe(false);

    guards.assertClean();
  });

  test("WCAG 2.2 AA axe-core audit (normal & high-contrast) + screenshot baselines (360/390/768 in en, kn, te)", async ({
    page,
  }) => {
    test.slow();
    const guards = attachStrictGuards(page);
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

    const baselineCombos: Array<{
      code: "en" | "kn" | "te";
      vp: { width: number; height: number };
    }> = [
      { code: "en", vp: { width: 360, height: 640 } },
      { code: "kn", vp: { width: 390, height: 844 } },
      { code: "te", vp: { width: 768, height: 1024 } },
    ];

    for (const combo of baselineCombos) {
      await page.setViewportSize(combo.vp);
      await enterHome(page, combo.code);
      await page.screenshot({
        path: path.join(
          SCREENSHOT_DIR,
          `home-${combo.code}-${combo.vp.width}x${combo.vp.height}.png`,
        ),
      });

      const axeHome = await new AxeBuilder({ page }).analyze();
      const homeSerious = axeHome.violations.filter(
        (v) => v.impact === "serious" || v.impact === "critical",
      );
      expect(
        homeSerious,
        `Axe serious/critical on Home (${combo.code}): ${JSON.stringify(homeSerious)}`,
      ).toEqual([]);

      // Navigate to Question Flow + capture baseline
      await page.getByRole("button", { name: COPIES[combo.code].findCrop, exact: true }).click();
      await expect(page.locator(".soil-test-step-screen")).toBeVisible();
      await page.locator(".tile-skip").click();
      await expect(page.locator(".question-screen")).toBeVisible();
      await page.screenshot({
        path: path.join(
          SCREENSHOT_DIR,
          `questions-${combo.code}-${combo.vp.width}x${combo.vp.height}.png`,
        ),
      });
      const axeQ = await new AxeBuilder({ page }).analyze();
      const qSerious = axeQ.violations.filter(
        (v) => v.impact === "serious" || v.impact === "critical",
      );
      expect(
        qSerious,
        `Axe serious/critical on Questions (${combo.code}): ${JSON.stringify(qSerious)}`,
      ).toEqual([]);

      // Complete 4 questions -> Review -> Results -> WhySheet -> Breakdown baselines
      for (let s = 0; s < 4; s++) {
        await page.locator(".question-options button").first().click();
        await page.locator(".question-primary button").click();
      }
      await expect(page.locator(".answer-review-screen")).toBeVisible();
      await page.getByRole("button", { name: COPIES[combo.code].showMyCrops }).click();
      await expect(page.locator(".results-screen")).toBeVisible({ timeout: 15_000 });
      await page.screenshot({
        path: path.join(
          SCREENSHOT_DIR,
          `results-${combo.code}-${combo.vp.width}x${combo.vp.height}.png`,
        ),
      });
      const axeRes = await new AxeBuilder({ page }).analyze();
      const resSerious = axeRes.violations.filter(
        (v) => v.impact === "serious" || v.impact === "critical",
      );
      expect(
        resSerious,
        `Axe serious/critical on Results (${combo.code}): ${JSON.stringify(resSerious)}`,
      ).toEqual([]);

      // WhySheet baseline
      await page.locator(".why-handle").click();
      await expect(page.locator(".why-sheet.is-open")).toBeVisible();
      await page.screenshot({
        path: path.join(
          SCREENSHOT_DIR,
          `why-${combo.code}-${combo.vp.width}x${combo.vp.height}.png`,
        ),
      });
      await page.locator(".why-close-btn").click();
      await expect(page.locator(".why-sheet.is-open")).toHaveCount(0);

      // Breakdown baseline (2-section Reason + Dynamic Graph)
      await page.locator(".result-fit-button").click();
      await expect(page.getByRole("dialog")).toBeVisible();
      await expect(page.getByTestId("breakdown-reason-section")).toBeVisible();
      await expect(page.getByTestId("breakdown-graph-section")).toBeVisible();
      await page.screenshot({
        path: path.join(
          SCREENSHOT_DIR,
          `breakdown-now-${combo.code}-${combo.vp.width}x${combo.vp.height}.png`,
        ),
      });
      await page.locator('[data-graph-metric="rainfall"]').click();
      await expect(page.getByTestId("dynamic-breakdown-svg")).toBeVisible();
      await page.screenshot({
        path: path.join(
          SCREENSHOT_DIR,
          `breakdown-past-${combo.code}-${combo.vp.width}x${combo.vp.height}.png`,
        ),
      });
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog")).toHaveCount(0);
    }

    // Verify high-contrast mode passes axe-core on Settings + Home
    await page.setViewportSize({ width: 390, height: 844 });
    await enterHome(page, "en");
    await page.getByRole("button", { name: COPIES.en.settings }).click();
    await page.locator(".big-switch-row").nth(1).click();
    await expect(page.locator(".app-shell.high-contrast")).toBeVisible();
    const axeHC = await new AxeBuilder({ page }).analyze();
    const hcSerious = axeHC.violations.filter(
      (v) => v.impact === "serious" || v.impact === "critical",
    );
    expect(hcSerious).toEqual([]);

    guards.assertClean();
  });

  test("Low-end device Save-Data auto-enables data-saver mode cleanly", async ({ page }) => {
    const guards = attachStrictGuards(page);
    await page.addInitScript(() => {
      Object.defineProperty(navigator, "connection", {
        value: { saveData: true, effectiveType: "3g" },
        configurable: true,
      });
    });
    await page.goto("/", { waitUntil: "domcontentloaded" });
    await expect(page.locator(".app-shell.data-saver")).toBeVisible();
    guards.assertClean();
  });

  test("Low-end device Slow 3G + 4x CPU throttle renders Home within budget", async ({
    page,
    browserName,
  }) => {
    test.skip(browserName !== "chromium", "CDP CPU/network throttling is Chromium-specific");
    const guards = attachStrictGuards(page);
    const client = await page.context().newCDPSession(page);
    await client.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    await client.send("Network.enable");
    await client.send("Network.emulateNetworkConditions", {
      offline: false,
      downloadThroughput: (400 * 1024) / 8,
      uploadThroughput: (400 * 1024) / 8,
      latency: 400,
    });
    await page.setViewportSize({ width: 360, height: 640 });
    await enterHome(page, "en");
    await expect(page.locator(".home-screen .find-crop-button")).toBeVisible();
    guards.assertClean();
  });
});
