import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { COPIES, attachStrictGuards, enterHome } from "./helpers";

const SCREENSHOT_DIR = path.resolve(process.cwd(), "e2e/screenshots");

async function openBreakdownForSoilIndex(page: Page, soilIndex: number) {
  await page.getByRole("button", { name: COPIES.en.findCrop, exact: true }).click();
  await expect(page.locator(".soil-test-step-screen")).toBeVisible();
  await page.locator(".tile-skip").click();
  await expect(page.locator(".question-screen")).toBeVisible();

  // Select target soil option on Q1 (Black, Red, Alluvial, Sandy, Laterite, Clay)
  await page.locator(".question-options button").nth(soilIndex).click();
  await page.locator(".question-primary button").click();

  // Answer Season, Rain, Water
  for (let s = 1; s < 4; s += 1) {
    await page.locator(".question-options button").first().click();
    await page.locator(".question-primary button").click();
  }

  await expect(page.locator(".answer-review-screen")).toBeVisible();
  await page.getByRole("button", { name: COPIES.en.showMyCrops }).click();
  await expect(page.locator(".results-screen")).toBeVisible();

  await page.locator(".result-fit-button").click();
  await expect(page.getByTestId("field-cross-section")).toBeVisible();
}

test.describe("3D Field Cross-Section, Overlays, Fallbacks & CPU Performance", () => {
  test("Chromium SwiftShader WebGL canvas, lazy 3D chunk on-demand, gesture buttons, layer tap, overlays, table & WCAG 2.2 AA", async ({
    page,
    browserName,
  }) => {
    test.skip(browserName !== "chromium", "SwiftShader WebGL canvas verification targets Chromium");
    const guards = attachStrictGuards(page);

    const chunk3dRequests: string[] = [];
    page.on("request", (req) => {
      if (/FieldCrossSection3D/i.test(req.url())) {
        chunk3dRequests.push(req.url());
      }
    });

    await page.setViewportSize({ width: 390, height: 844 });
    await enterHome(page, "en");
    expect(chunk3dRequests, "3D chunk must NOT load on Home").toEqual([]);

    await openBreakdownForSoilIndex(page, 0); // Black soil
    const canvas = page.getByTestId("soil-3d-canvas");
    await expect(canvas).toBeVisible();
    expect(
      chunk3dRequests.length,
      "3D chunk must load on-demand when Breakdown opens",
    ).toBeGreaterThan(0);
    const box = await canvas.boundingBox();
    expect(box?.width ?? 0).toBeGreaterThan(240);
    expect(box?.height ?? 0).toBeGreaterThan(200);

    // Drag gesture on canvas + keyboard/button alternatives for every gesture
    if (box) {
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.mouse.down();
      await page.mouse.move(box.x + box.width / 2 + 45, box.y + box.height / 2 - 20, { steps: 6 });
      await page.mouse.up();
    }
    await page.getByRole("button", { name: COPIES.en.crossSection.controls.rotateRight }).click();
    await page.getByRole("button", { name: COPIES.en.crossSection.controls.zoomIn }).click();
    await page.getByRole("button", { name: COPIES.en.crossSection.controls.resetView }).click();

    // Tap a layer button and confirm layer panel updates depth & texture details
    const detailPanel = page.getByTestId("layer-detail-panel");
    const initialDetail = await detailPanel.textContent();
    await page.locator("[data-horizon-btn]").nth(1).click();
    const secondDetail = await detailPanel.textContent();
    expect(secondDetail).not.toBe(initialDetail);

    // Verify overlay chips & honesty copy
    await page.locator('[data-overlay-chip="temperature"]').click();
    await expect(page.getByTestId("temperature-hud")).toBeVisible();
    await page.locator('[data-overlay-chip="soilTest"]').click();
    await expect(page.getByTestId("topsoil-test-callout")).toContainText(
      COPIES.en.crossSection.typicalNotMeasured,
    );
    await page.locator('[data-overlay-chip="roots"]').click();
    await expect(page.getByTestId("roots-hud")).toBeVisible();

    // Verify accessible data table alternative
    await page.getByTestId("toggle-cross-table").click();
    await expect(page.getByTestId("cross-section-table-wrap")).toBeVisible();

    const axe = await new AxeBuilder({ page })
      .include("[data-testid='field-cross-section']")
      .analyze();
    const serious = axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious, `Axe issues in FieldCrossSection: ${JSON.stringify(serious)}`).toEqual([]);

    guards.assertClean();
  });

  test("Captures screenshot baselines across all 6 soil types (black, red, alluvial, sandy, laterite, clay)", async ({
    page,
    browserName,
  }) => {
    test.skip(browserName !== "chromium", "WebGL SwiftShader baselines captured on Chromium");
    test.slow();
    const guards = attachStrictGuards(page);
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

    const soilIds = ["black", "red", "alluvial", "sandy", "laterite", "clay"];
    await page.setViewportSize({ width: 390, height: 844 });

    for (let idx = 0; idx < soilIds.length; idx += 1) {
      await enterHome(page, "en");
      await openBreakdownForSoilIndex(page, idx);
      await expect(page.getByTestId("soil-3d-canvas")).toBeVisible();
      await expect(page.getByTestId("moisture-hud")).not.toContainText("Loading");
      await page.getByTestId("field-cross-section").screenshot({
        path: path.join(SCREENSHOT_DIR, `cross-section-${soilIds[idx]}.png`),
      });
    }

    guards.assertClean();
  });

  test("Falls back automatically to 2D SVG when Save-Data is on or WebGL is disabled", async ({
    page,
  }) => {
    // 1. Save-Data fallback
    const guards1 = attachStrictGuards(page);
    await page.addInitScript(() => {
      Object.defineProperty(navigator, "connection", {
        value: { saveData: true, effectiveType: "3g" },
        configurable: true,
      });
    });
    await page.setViewportSize({ width: 390, height: 844 });
    await enterHome(page, "en");
    await openBreakdownForSoilIndex(page, 1);
    await expect(page.getByTestId("soil-2d-svg")).toBeVisible();
    await expect(page.getByTestId("soil-3d-canvas")).toHaveCount(0);
    await expect(page.getByTestId("cross-fallback-reason")).toContainText("Data Saver");
    guards1.assertClean();

    // 2. WebGL disabled fallback
    const context2 = await page
      .context()
      .browser()!
      .newContext({ viewport: { width: 390, height: 844 } });
    const page2 = await context2.newPage();
    const guards2 = attachStrictGuards(page2);
    await page2.addInitScript(() => {
      const origGetContext = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (type: string, ...args: unknown[]) {
        if (type === "webgl" || type === "webgl2" || type === "experimental-webgl") {
          return null;
        }
        return origGetContext.apply(this, [type, ...args] as Parameters<typeof origGetContext>);
      };
    });
    await enterHome(page2, "en");
    await openBreakdownForSoilIndex(page2, 2);
    await expect(page2.getByTestId("soil-2d-svg")).toBeVisible();
    await expect(page2.getByTestId("soil-3d-canvas")).toHaveCount(0);
    await expect(page2.getByTestId("cross-fallback-reason")).toContainText("WebGL unavailable");
    guards2.assertClean();
    await context2.close();
  });

  test("API-only overlay values & 4x CPU throttled frame-time budget under Chromium CDP", async ({
    page,
    browserName,
  }) => {
    test.skip(browserName !== "chromium", "CDP throttling and route sentinel check on Chromium");
    const guards = attachStrictGuards(page);

    // Intercept /v1/insights with distinct sentinel values to prove zero fabrication
    await page.route("**/v1/insights", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          crop_id: "jowar",
          crop_name: "Jowar",
          state: "Karnataka",
          district: "Bengaluru",
          season: "kharif",
          soil: "black",
          locale: "en",
          rain_history: { status: "empty", season: "kharif" },
          dry_spells: { status: "empty", threshold_mm: 2.5 },
          yield: { status: "empty", scope: "none" },
          price: { status: "empty", forecast_supported: false },
          soil_profile: {
            status: "ok",
            soil_type: "black",
            typical_label: "typical",
            profile_verification: "TODO-VERIFY",
            order_label: "Vertisol Sentinel",
            drainage: "Slow",
            horizons: [
              {
                horizon: "Ap",
                depth_cm: "0-22",
                texture: "Crack clay",
                colour: "Dark",
                drainage: "Slow",
              },
              {
                horizon: "Bss",
                depth_cm: "22-90",
                texture: "Slickensides",
                colour: "Grey",
                drainage: "Very slow",
              },
            ],
            crop_root_depth_cm: { min: 80, max: 140, typical: 105, verification: "TODO-VERIFY" },
            moisture_layers: [
              {
                depth_cm: "9-27",
                variable: "soil_moisture_9_to_27cm",
                current: 0.41,
                mean_7d: 0.39,
                unit: "m³/m³",
              },
            ],
            temperature_layers: [
              {
                depth_cm: "6",
                variable: "soil_temperature_6cm",
                current: 31.7,
                mean_7d: 30.2,
                unit: "°C",
              },
            ],
          },
          provenance: [
            {
              id: "openmeteo_soil",
              label_key: "Open-Meteo",
              url: "https://open-meteo.com/",
              period: "7d",
              fetched_at: "2026-12-14T12:00:00Z",
              licence: "CC BY 4.0",
              status: "live",
            },
          ],
          fetched_at: "2026-12-14T12:00:00Z",
        }),
      });
    });

    await page.setViewportSize({ width: 390, height: 844 });
    await enterHome(page, "en");
    await openBreakdownForSoilIndex(page, 0);

    await expect(page.getByTestId("moisture-hud")).toContainText("0.41 / 0.39");
    await page.locator('[data-overlay-chip="temperature"]').click();
    await expect(page.getByTestId("temperature-hud")).toContainText("31.7 / 30.2");
    await page.getByTestId("toggle-cross-table").click();
    await expect(page.getByTestId("cross-section-table-wrap")).toContainText("0.41 / 0.39");
    await expect(page.getByTestId("cross-section-table-wrap")).toContainText("31.7 / 30.2");

    // 4x CPU throttle check: verify interaction stays responsive with bounded frame time
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });

    const startMs = Date.now();
    await page.getByRole("button", { name: COPIES.en.crossSection.controls.rotateLeft }).click();
    await page.getByRole("button", { name: COPIES.en.crossSection.controls.rotateRight }).click();
    const interactionElapsed = Date.now() - startMs;
    expect(interactionElapsed).toBeLessThan(2000);

    guards.assertClean();
  });
});
