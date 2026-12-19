import fs from "node:fs";
import path from "node:path";
import { test } from "@playwright/test";

// Opt-in real-run recorder only (never mocks providers, skipped unless RECORD_DEMO=1).
const ENABLED = process.env.RECORD_DEMO === "1";
const DEMO_LOCALE = (process.env.DEMO_LOCALE || "kn") as "en" | "kn" | "hi" | "te" | "ta";
const MEDIA_DIR = path.resolve(process.cwd(), "..", "docs", "media");
const SHOTS_DIR = path.join(MEDIA_DIR, "screenshots");

const LANG_BUTTON_LABELS: Record<typeof DEMO_LOCALE, string> = {
  en: "English",
  kn: "ಕನ್ನಡ",
  hi: "हिन्दी",
  te: "తెలుగు",
  ta: "தமிழ்",
};

test.describe("Real-Run Phone Demo Recorder", () => {
  test.skip(!ENABLED, "Set RECORD_DEMO=1 to record a real-backend phone walkthrough.");

  test("captures main flow video and screenshots without mocking", async ({ browser }) => {
    fs.mkdirSync(SHOTS_DIR, { recursive: true });
    const rawVideoDir = path.join(MEDIA_DIR, "raw");
    fs.mkdirSync(rawVideoDir, { recursive: true });

    const context = await browser.newContext({
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 2,
      recordVideo: { dir: rawVideoDir, size: { width: 390, height: 844 } },
    });
    const page = await context.newPage();
    const baseUrl = process.env.E2E_BASE_URL || "http://127.0.0.1:4173";
    const captured: string[] = [];

    const snap = async (name: string) => {
      const file = path.join(SHOTS_DIR, `${DEMO_LOCALE}_${name}.png`);
      await page.screenshot({ path: file, fullPage: false });
      captured.push(`screenshots/${DEMO_LOCALE}_${name}.png`);
    };

    try {
      await page.goto(baseUrl, { waitUntil: "networkidle", timeout: 30_000 });
      await snap("01_language");

      const langBtn = page.getByRole("button", { name: new RegExp(LANG_BUTTON_LABELS[DEMO_LOCALE], "i") }).first();
      if (await langBtn.isVisible({ timeout: 5_000 }).catch(() => false)) {
        await langBtn.click();
        await page.waitForTimeout(800);
      }
      await snap("02_location_or_home");

      // Continue through location step if shown
      const contBtn = page.locator("button.primary-button").first();
      if (await contBtn.isVisible({ timeout: 4_000 }).catch(() => false)) {
        await contBtn.click();
        await page.waitForTimeout(1200);
      }
      await snap("03_home");

      // Offline indicator check (toggle network offline briefly & back)
      await context.setOffline(true);
      await page.waitForTimeout(600);
      await snap("04_offline_state");
      await context.setOffline(false);
      await page.waitForTimeout(600);

      // Navigate into Find my crop flow if visible
      const findBtn = page.locator(".find-crop-button").first();
      if (await findBtn.isVisible({ timeout: 4_000 }).catch(() => false)) {
        await findBtn.click();
        await page.waitForTimeout(1000);
        await snap("05_questions_or_soil_test");
      }

      await page.waitForTimeout(600);
    } finally {
      const video = page.video();
      await context.close();
      let videoOut = "";
      if (video) {
        const src = await video.path();
        const dst = path.join(MEDIA_DIR, `advisior_demo_${DEMO_LOCALE}.webm`);
        fs.copyFileSync(src, dst);
        videoOut = path.basename(dst);
      }
      fs.writeFileSync(
        path.join(MEDIA_DIR, "manifest.json"),
        JSON.stringify(
          {
            recorded_at: new Date().toISOString(),
            locale: DEMO_LOCALE,
            viewport: "390x844",
            mocked_providers: false,
            base_url: baseUrl,
            video: videoOut,
            screenshots: captured,
          },
          null,
          2,
        ) + "\n",
        "utf-8",
      );
    }
  });
});
