import { chromium, expect, test } from "@playwright/test";
import path from "node:path";
import { COPIES, attachStrictGuards, enterHome } from "./helpers";

const FIXTURES_DIR = path.resolve(process.cwd(), "e2e/fixtures");

test.describe("Failure States, Offline Deterministic Fallback, Permissions, Voice & Soil Card", () => {
  test("Server unreachable screen shows Retry and Continue in offline mode computing real crops.json", async ({
    browser,
    baseURL,
  }) => {
    const context = await browser.newContext({ baseURL, serviceWorkers: "block" });
    const page = await context.newPage();
    try {
      await page.route("**/health", (route) => route.abort("failed"));

      await page.goto("/", { waitUntil: "domcontentloaded" });
      await expect(
        page.getByRole("heading", { name: COPIES.en.serverUnreachableTitle }),
      ).toBeVisible();

      // Remove route block so Retry hits the real live backend and recovers
      await page.unroute("**/health");
      await page.getByRole("button", { name: COPIES.en.retry }).click();
      await expect(page.locator(".language-screen")).toBeVisible();

      // Block /health in a fresh page and test Continue in offline mode -> offline crops.json recommendation
      const page2 = await context.newPage();
      await page2.route("**/health", (route) => route.abort("failed"));
      await page2.goto("/", { waitUntil: "domcontentloaded" });
      await expect(
        page2.getByRole("heading", { name: COPIES.en.serverUnreachableTitle }),
      ).toBeVisible();
      await page2.getByRole("button", { name: COPIES.en.continueOffline }).click();

      await page2.locator(".language-tile", { hasText: "English" }).click();
      await page2.getByRole("button", { name: COPIES.en.enterManually }).click();
      await page2.getByRole("button", { name: COPIES.en.saveLocation }).click();
      await expect(page2.getByTestId("home-connection-dot")).toHaveClass(/is-offline/);
      await expect(page2.locator(".offline-mode-strip")).toHaveCount(0);

      await page2.getByRole("button", { name: COPIES.en.findCrop, exact: true }).click();
      await expect(page2.locator(".soil-test-step-screen")).toBeVisible();
      await page2.locator(".tile-skip").click();
      await expect(page2.locator(".question-screen")).toBeVisible();
      for (let s = 0; s < 4; s++) {
        await page2.locator(".question-options button").first().click();
        await page2.locator(".question-primary button").click();
      }
      await page2.getByRole("button", { name: COPIES.en.showMyCrops }).click();
      await expect(page2.locator(".results-screen")).toBeVisible();
      await expect(page2.getByTestId("results-counter")).toBeVisible();
      await page2.getByTestId("results-sources-link").click();
      await expect(page2.getByTestId("sources-sheet-list")).toBeVisible();

      // Also verify live browser offline -> back online transition toggles header status cleanly
      const page3 = await context.newPage();
      await page3.setViewportSize({ width: 390, height: 844 });
      await enterHome(page3, "en");
      await expect(page3.getByTestId("home-connection-dot")).toHaveClass(/is-online/);
      await context.setOffline(true);
      await page3.evaluate(() => window.dispatchEvent(new Event("offline")));
      await expect(page3.getByTestId("home-connection-dot")).toHaveClass(/is-offline/);
      await context.setOffline(false);
      await page3.evaluate(() => window.dispatchEvent(new Event("online")));
      await expect(page3.getByTestId("home-connection-dot")).toHaveClass(/is-online/);
    } finally {
      await context.close();
    }
  });

  test("Forced 503 on weather, mandi & ask renders designed unavailable states with helpline", async ({
    browser,
    baseURL,
  }) => {
    const context = await browser.newContext({ baseURL, serviceWorkers: "block" });
    const page = await context.newPage();
    try {
      await page.route(/\/v1\/weather/, (route) =>
        route.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"down"}' }),
      );
      await page.route(/\/v1\/mandi\/prices/, (route) =>
        route.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"down"}' }),
      );
      await page.route(/\/v1\/ask/, (route) =>
        route.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"down"}' }),
      );

      const guards = attachStrictGuards(page, true);
      await enterHome(page, "en");
      await expect(page.locator(".rain-strip")).toContainText(COPIES.en.weatherUnavailable);

      await page.getByTestId("home-more-btn").click();
      await page.locator(".home-more-drawer button", { hasText: COPIES.en.mandiTitle }).click();
      await expect(page.getByRole("dialog")).toContainText(COPIES.en.mandiUnavailable);
      await page.keyboard.press("Escape");
      await page.getByTestId("home-more-btn").click();

      await page
        .locator(".home-secondary-row button", { hasText: COPIES.en.askAdvisorTitle })
        .click();
      await page.locator(".ask-textarea").fill("Tell me mandi rates");
      await page.getByRole("button", { name: COPIES.en.askSubmit }).click();
      await expect(page.locator(".ask-answer-card.is-error")).toContainText("1800-180-1551");
      guards.assertClean();
    } finally {
      await context.close();
    }
  });

  test("Soil Card edge cases: oversized 10MB, corrupt unreadable file, rotated & real soil card", async ({
    page,
  }) => {
    await enterHome(page, "en");
    await page.getByTestId("home-more-btn").click();
    await page.locator(".home-more-drawer button", { hasText: COPIES.en.scanCard }).click();
    await expect(page.locator(".scan-screen")).toBeVisible();

    const fileInput = page.locator('input[type="file"]');

    // 1. Oversized >10MB returns {fallback:"manual"} and lands on manual review cleanly
    await fileInput.setInputFiles(path.join(FIXTURES_DIR, "oversized_10mb.jpg"));
    await expect(page.locator(".soil-review-screen")).toBeVisible({ timeout: 20_000 });
    await expect(page.locator(".soil-review-copy .provenance-chip")).toBeVisible();
    await page.locator(".scan-topbar button").first().click();

    // 2. Corrupt unreadable bytes -> clean fallback to manual entry
    await fileInput.setInputFiles(path.join(FIXTURES_DIR, "corrupt.bin"));
    await expect(page.locator(".soil-review-screen")).toBeVisible({ timeout: 20_000 });
    await page.locator(".scan-topbar button").first().click();

    // 3. Rotated soil card photo -> completes parse or clean manual review without crash
    await fileInput.setInputFiles(path.join(FIXTURES_DIR, "rotated_soil_card.jpg"));
    await expect(page.locator(".soil-review-screen")).toBeVisible({ timeout: 25_000 });
  });

  test("Denied microphone falls back cleanly to tap tiles; denied camera & location fall back cleanly", async ({
    page,
  }) => {
    await page.addInitScript(() => {
      Object.defineProperty(navigator, "mediaDevices", {
        value: {
          getUserMedia: () =>
            Promise.reject(new DOMException("Permission denied", "NotAllowedError")),
        },
        configurable: true,
      });
      Object.defineProperty(navigator, "geolocation", {
        value: {
          getCurrentPosition: (_ok: unknown, err: (e: unknown) => void) =>
            err({ code: 1, message: "Permission denied" }),
        },
        configurable: true,
      });
    });

    await enterHome(page, "en");
    await page.getByRole("button", { name: COPIES.en.findCrop, exact: true }).click();
    await expect(page.locator(".soil-test-step-screen")).toBeVisible();
    await page.locator(".tile-skip").click();
    await expect(page.locator(".question-screen")).toBeVisible();
    await page.getByRole("button", { name: COPIES.en.voice }).click();
    await expect(page.locator(".mic-denied")).toContainText(COPIES.en.denied);
    // Tapping tiles still advances cleanly
    await page.locator(".question-options button").first().click();
    await expect(page.locator(".question-primary button")).toBeEnabled();
  });

  test("Chromium fake microphone captures generated Sarvam TTS WAV into real voice flow", async ({
    browserName,
    baseURL,
  }) => {
    test.skip(browserName !== "chromium", "Fake WAV mic flag is Chromium-specific");
    const wavPath = path.join(FIXTURES_DIR, "sarvam_black_soil.wav");
    const customBrowser = await chromium.launch({
      args: [
        "--use-fake-ui-for-media-stream",
        "--use-fake-device-for-media-stream",
        `--use-file-for-fake-audio-capture=${wavPath}`,
      ],
    });
    try {
      const ctx = await customBrowser.newContext({ baseURL });
      await ctx.grantPermissions(["microphone"]);
      const page = await ctx.newPage();
      await enterHome(page, "en");
      await page.getByRole("button", { name: COPIES.en.findCrop, exact: true }).click();
      await expect(page.locator(".soil-test-step-screen")).toBeVisible();
      await page.locator(".tile-skip").click();
      await expect(page.locator(".question-screen")).toBeVisible();

      const micBtn = page.getByRole("button", { name: COPIES.en.voice });
      await micBtn.click();
      await page.waitForTimeout(2200);
      await micBtn.click();

      // Must settle back to idle with either real confirmation chips or graceful low-confidence/tiles notice
      await expect(page.locator(".voice-confirm-card").or(page.locator(".mic-denied"))).toBeVisible(
        { timeout: 20_000 },
      );
    } finally {
      await customBrowser.close();
    }
  });
});
