import { expect, test } from "@playwright/test";
import { COPIES, type LocaleCode, attachStrictGuards, enterHome } from "./helpers";

const ASK_PROMPTS: Record<LocaleCode, { sow: string; pmKisan: string }> = {
  en: { sow: "Should I sow tomorrow?", pmKisan: "What is PM-KISAN?" },
  kn: { sow: "ನಾಳೆ ಬಿತ್ತನೆ ಮಾಡಬಹುದೇ?", pmKisan: "PM-KISAN ಎಂದರೇನು?" },
  hi: { sow: "क्या मुझे कल बुवाई करनी चाहिए?", pmKisan: "PM-KISAN क्या है?" },
  te: { sow: "రేపు విత్తనాలు వేయవచ్చా?", pmKisan: "PM-KISAN అంటే ఏమిటి?" },
  ta: { sow: "நாளை விதைக்கலாமா?", pmKisan: "PM-KISAN என்றால் என்ன?" },
};

const LANGUAGES: LocaleCode[] = ["en", "kn", "hi", "te", "ta"];

test.describe("Ask-the-Advisor Live Streaming, Context & Failure Drills", () => {
  test.setTimeout(180_000);

  for (const lang of LANGUAGES) {
    test(`[${lang}] streams grounded answers with citations for "Should I sow tomorrow?" and "What is PM-KISAN?"`, async ({
      page,
    }) => {
      const guards = attachStrictGuards(page);
      const t = COPIES[lang];
      const prompts = ASK_PROMPTS[lang];

      const askNetworkLog: Array<{
        status: number;
        requestId: string | null;
        cacheControl: string | null;
        xAccelBuffering: string | null;
      }> = [];

      page.on("response", async (resp) => {
        if (resp.url().includes("/v1/ask") && resp.request().method() === "POST") {
          const headers = await resp.allHeaders();
          askNetworkLog.push({
            status: resp.status(),
            requestId: headers["x-request-id"] ?? null,
            cacheControl: headers["cache-control"] ?? null,
            xAccelBuffering: headers["x-accel-buffering"] ?? null,
          });
        }
      });

      await enterHome(page, lang);
      await page.locator(".quiet-actions button", { hasText: t.askAdvisorTitle }).click();
      await expect(page.locator(".ask-screen")).toBeVisible();

      for (const q of [prompts.sow, prompts.pmKisan]) {
        await page.locator(".ask-textarea").fill(q);
        const submitAt = Date.now();
        await page.getByRole("button", { name: t.askSubmit }).click();

        // Wait for live streaming answer or final card; track when first tokens appear in DOM
        await expect(page.locator(".ask-answer-body")).toBeVisible({ timeout: 25_000 });
        const firstRenderMs = Date.now() - submitAt;

        // Wait for streaming to finish and citations card header to mount
        await expect(page.locator(".ask-citations .filter-chip").first()).toBeVisible({
          timeout: 25_000,
        });
        const bodyText = (await page.locator(".ask-answer-body").textContent()) ?? "";
        console.log(
          `[ask:${lang}] firstRender=${firstRenderMs}ms net=${JSON.stringify(askNetworkLog.at(-1))} body=${bodyText.slice(0, 90)}`,
        );

        expect(bodyText.length).toBeGreaterThan(20);
        expect(bodyText).not.toContain("Showing verified source passages");
        expect(bodyText).not.toContain("temporarily unavailable");
        expect(bodyText).not.toMatch(/\[(?:scheme|tool|helpline|source_chunk):/);
        expect(await page.locator(".ask-degraded-banner").count()).toBe(0);
        expect(askNetworkLog.at(-1)?.status).toBe(200);
        expect(askNetworkLog.at(-1)?.xAccelBuffering).toBe("no");
        expect(askNetworkLog.at(-1)?.cacheControl).toContain("no-store");
        if (lang === "en" && q === prompts.pmKisan) {
          expect(firstRenderMs).toBeLessThan(3500);
        }
        // Respect Groq's 8,000 TPM rolling 60s limit across 5x2 live browser queries
        await page.waitForTimeout(7500);
      }

      guards.assertClean();
    });
  }

  test("Ask about this crop from ResultsScreen forwards crop/soil/season/location context", async ({
    page,
  }) => {
    const guards = attachStrictGuards(page);
    const t = COPIES.en;
    let capturedBody: Record<string, unknown> | null = null;

    page.on("request", (req) => {
      if (req.url().includes("/v1/ask") && req.method() === "POST") {
        capturedBody = JSON.parse(req.postData() || "{}") as Record<string, unknown>;
      }
    });

    await enterHome(page, "en");
    await page.locator(".find-crop-button").click();
    await expect(page.locator(".soil-test-step-screen")).toBeVisible();
    await page.locator(".tile-skip").click();
    await expect(page.locator(".question-screen")).toBeVisible();
    await page.locator(".question-options button", { hasText: t.options.soil[0].label }).click();
    await page.locator(".question-primary button").click();
    await page.locator(".question-options button", { hasText: t.options.season[0].label }).click();
    await page.locator(".question-primary button").click();
    await page.locator(".question-options button", { hasText: t.options.rain[1].label }).click();
    await page.locator(".question-primary button").click();
    await page.locator(".question-options button", { hasText: t.options.water[0].label }).click();
    await page.locator(".question-primary button").click();
    await expect(page.locator(".answer-review-screen")).toBeVisible();
    await page.getByRole("button", { name: t.showMyCrops }).click();
    await expect(page.locator(".results-screen")).toBeVisible({ timeout: 20_000 });

    await page.getByRole("button", { name: t.askAboutCrop }).click();
    await expect(page.locator(".ask-screen")).toBeVisible();
    await expect(page.locator(".ask-context-bar")).toBeVisible();

    await page.locator(".ask-textarea").fill("Is this crop safe to sow tomorrow?");
    await page.getByRole("button", { name: t.askSubmit }).click();
    await expect(page.locator(".ask-citations .filter-chip").first()).toBeVisible({
      timeout: 25_000,
    });

    expect(capturedBody).not.toBeNull();
    const ctx = (capturedBody as unknown as { context?: Record<string, unknown> }).context;
    expect(ctx?.crop_id).toBeTruthy();
    expect(ctx?.soil).toBe("black");
    expect(ctx?.season).toBe("kharif");

    guards.assertClean();
  });

  test("UI shows sources-only banner on degraded mode and Retry recovers from stream error", async ({
    browser,
    baseURL,
  }) => {
    const context = await browser.newContext({ baseURL, serviceWorkers: "block" });
    const page = await context.newPage();
    try {
      const guards = attachStrictGuards(page, true);
      const t = COPIES.en;
      await enterHome(page, "en");
      await page.locator(".quiet-actions button", { hasText: t.askAdvisorTitle }).click();
      await expect(page.locator(".ask-screen")).toBeVisible();

      // 1. Simulated server 503 -> error card + working Retry recovery
      let failNext = true;
      await page.route(/\/v1\/ask/, async (route) => {
        if (route.request().method() === "OPTIONS") {
          await route.continue();
          return;
        }
        if (failNext) {
          failNext = false;
          await route.fulfill({
            status: 503,
            headers: {
              "Content-Type": "application/json",
              "Access-Control-Allow-Origin": "*",
            },
            body: '{"detail":"unavailable"}',
          });
          return;
        }
        const degradedSse =
          'event: status\ndata: {"stage":"starting"}\n\n' +
          "event: done\ndata: " +
          JSON.stringify({
            answer: "PM-KISAN provides Rs 6000 per year [scheme:pm_kisan].",
            language: "en",
            detected_language: "en",
            safety_decision: "in_scope",
            safety_category: "degraded_fallback",
            grounded: true,
            refused: false,
            escalated: false,
            degraded: true,
            fallback_to_english: false,
            citations: [
              {
                id: "scheme:pm_kisan",
                title: "PM-KISAN",
                source: "schemes.json",
                url: "https://pmkisan.gov.in",
              },
            ],
            tools_used: [],
            helpline: "1800-180-1551",
            latency_ms: 42,
          }) +
          "\n\n";
        await route.fulfill({
          status: 200,
          headers: {
            "Content-Type": "text/event-stream",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
          },
          body: degradedSse,
        });
      });

      await page.locator(".ask-textarea").fill("What is PM-KISAN?");
      await page.getByRole("button", { name: t.askSubmit }).click();
      await expect(page.locator(".ask-answer-card.is-error")).toBeVisible();
      await expect(page.locator(".ask-retry-btn")).toBeVisible();

      await page.locator(".ask-retry-btn").click();
      await expect(page.locator(".ask-degraded-banner")).toBeVisible();
      await expect(page.locator(".ask-degraded-banner")).toContainText(t.askSourcesOnlyNotice);
      await expect(page.locator(".ask-citations .filter-chip").first()).toBeVisible();

      await page.unroute(/\/v1\/ask/);
      guards.assertClean();
    } finally {
      await context.close();
    }
  });
});
