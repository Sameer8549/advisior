import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { COPIES, LOCALES, type LocaleCode, attachStrictGuards } from "./helpers";

const VIEWPORTS = [
  { name: "320x568", width: 320, height: 568 },
  { name: "360x640", width: 360, height: 640 },
  { name: "390x844", width: 390, height: 844 },
  { name: "768x1024", width: 768, height: 1024 },
] as const;

async function mockPublicConfig(
  page: Page,
  cfg: { status?: number; body?: object; abort?: boolean },
) {
  await page.route("**/health", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ status: "ok" }),
    }),
  );
  await page.route("**/ready", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ status: "ok", providers: {} }),
    }),
  );
  await page.route("**/v1/flags", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ version: "1", updated_at: "", flags: { whatsapp_webhook: true } }),
    }),
  );
  await page.route("**/v1/weather**", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ status: "ok", source: "Open-Meteo", daily: [] }),
    }),
  );
  await page.route("**/v1/outlook**", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ status: "ok", mean_precipitation_mm: 620, rain_level: "medium" }),
    }),
  );
  await page.route("**/v1/fields**", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ fields: [] }),
    }),
  );
  await page.route("**/v1/insights**", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        crop_id: "jowar",
        crop_name: "Jowar",
        state: "Karnataka",
        district: "Mysuru",
        season: "kharif",
        soil: "black",
        rain_history: { status: "empty" },
        dry_spells: { status: "empty" },
        yield: { status: "empty" },
        price: { status: "empty" },
        soil_profile: { status: "empty" },
        takeaways: [],
        provenance: [],
        latency_ms: 1,
        fetched_at: "2026-12-21T00:00:00Z",
      }),
    }),
  );
  await page.route("**/v1/recommend", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        recommendations: [
          {
            name: "Jowar",
            local: { en: "Jowar", kn: "ಜೋಳ", hi: "ज्वार", te: "జొన్న", ta: "சோளம்" },
            tone: "crop-jowar",
            score: 5,
            fit: "Very good fit",
            water: "Low",
            duration: "100-120 d",
            risk: "Low",
            reason: "Good fit for black soil and kharif rain.",
            why: ["Matches black soil and moderate rain."],
            cautions: [],
          },
        ],
        no_strong_match: false,
        improve: [],
        ml_used: false,
        sources: [],
      }),
    }),
  );
  await page.route("**/v1/config/public", (route) => {
    if (cfg.abort) return route.abort("failed");
    return route.fulfill({
      status: cfg.status ?? 200,
      contentType: "application/json",
      body: JSON.stringify(cfg.body ?? {}),
    });
  });
}

async function navigateToHome(page: Page, loc: { code: LocaleCode; nativeLabel: string }) {
  const t = COPIES[loc.code];
  await page.goto("/", { waitUntil: "domcontentloaded" });
  await expect(page.locator(".language-screen")).toBeVisible();
  await page.locator(".language-tile", { hasText: loc.nativeLabel }).click();
  await expect(page.locator(".location-screen")).toBeVisible();
  await page.getByRole("button", { name: t.enterManually }).click();
  await page.getByRole("button", { name: t.saveLocation }).click();
  await expect(page.locator(".home-screen")).toBeVisible();
}

async function navigateHomeToResults(page: Page, loc: { code: LocaleCode; nativeLabel: string }) {
  const t = COPIES[loc.code];
  await page.getByRole("button", { name: t.findCrop, exact: true }).click();
  await expect(page.locator(".soil-test-step-screen")).toBeVisible();
  await page.locator(".tile-skip").click();
  await expect(page.locator(".question-screen")).toBeVisible();
  for (let s = 0; s < 4; s += 1) {
    await page.locator(".question-options button").first().click();
    await page.locator(".question-primary button").click();
  }
  await expect(page.locator(".answer-review-screen")).toBeVisible();
  await page.getByRole("button", { name: t.showMyCrops }).click();
  await expect(page.locator(".results-screen")).toBeVisible({ timeout: 15_000 });
}

test.describe("WhatsApp runtime config UI (Home card & Results link)", () => {
  test("hides card & results link when disabled or when /v1/config/public fails", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await mockPublicConfig(page, {
      body: { whatsapp: { enabled: false, mode: "production", number: "", prefill: "" } },
    });
    await navigateToHome(page, LOCALES[0]);
    await expect(page.getByTestId("whatsapp-home-card")).toHaveCount(0);
    await navigateHomeToResults(page, LOCALES[0]);
    await expect(page.getByTestId("whatsapp-results-link")).toHaveCount(0);

    await page.unroute("**/v1/config/public");
    await mockPublicConfig(page, { abort: true });
    await navigateToHome(page, LOCALES[0]);
    await expect(page.getByTestId("whatsapp-home-card")).toHaveCount(0);
  });

  for (const vp of VIEWPORTS) {
    for (const loc of LOCALES) {
      const highContrast = vp.width === 360 && (loc.code === "kn" || loc.code === "hi");
      test(`sandbox ON Home card & geometry (${vp.name}, ${loc.code}, hc=${highContrast})`, async ({
        page,
      }) => {
        await page.setViewportSize({ width: vp.width, height: vp.height });
        const guards = attachStrictGuards(page, true);
        await mockPublicConfig(page, {
          body: {
            whatsapp: {
              enabled: true,
              mode: "sandbox",
              number: "14155238886",
              prefill: "join alpha-beta",
            },
          },
        });
        await navigateToHome(page, loc);
        if (highContrast) {
          await page.evaluate(() => {
            document.documentElement.dataset.contrast = "high";
          });
        }

        const card = page.getByTestId("whatsapp-home-card");
        await expect(card).toBeVisible();
        await expect(card).toHaveAttribute(
          "href",
          "https://wa.me/14155238886?text=join%20alpha-beta",
        );
        await expect(page.getByTestId("whatsapp-sandbox-note")).toBeVisible();

        const geom = await page.evaluate(() => {
          const el = document.querySelector<HTMLElement>('[data-testid="whatsapp-home-card"]')!;
          const cs = getComputedStyle(el);
          const r = el.getBoundingClientRect();
          const fixedEls =
            window.innerWidth >= 768
              ? []
              : Array.from(document.querySelectorAll<HTMLElement>("*"))
                  .filter((n) => {
                    const st = getComputedStyle(n);
                    if (st.position !== "fixed" || st.display === "none" || st.visibility === "hidden") {
                      return false;
                    }
                    const nr = n.getBoundingClientRect();
                    return nr.width >= 2 && nr.height >= 2 && !n.classList.contains("dev-build-badge");
                  })
                  .map((n) => `${n.tagName.toLowerCase()}.${Array.from(n.classList).join(".")}`);
          return {
            position: cs.position,
            height: r.height,
            left: r.left,
            right: r.right,
            vw: window.innerWidth,
            overflowX: document.documentElement.scrollWidth > window.innerWidth + 1,
            fixedEls,
          };
        });

        expect(geom.position).not.toBe("fixed");
        expect(geom.height).toBeGreaterThanOrEqual(48);
        expect(geom.left).toBeGreaterThanOrEqual(-1);
        expect(geom.right).toBeLessThanOrEqual(geom.vw + 1);
        expect(geom.overflowX).toBe(false);
        expect(geom.fixedEls, `Unexpected fixed elements on ${vp.name}`).toEqual([]);

        const axe = await new AxeBuilder({ page })
          .include('[data-testid="whatsapp-home-card"]')
          .withRules(["color-contrast"])
          .analyze();
        expect(axe.violations, JSON.stringify(axe.violations, null, 2)).toEqual([]);

        if (vp.width === 390 && (loc.code === "en" || loc.code === "kn")) {
          await page.screenshot({
            path: `test-results/whatsapp-home-sandbox-${loc.code}-390x844.png`,
            fullPage: false,
          });
        }
        if (vp.width === 390 && loc.code === "en") {
          await navigateHomeToResults(page, loc);
          const resLink = page.getByTestId("whatsapp-results-link");
          await expect(resLink).toBeVisible();
          await expect(resLink).toHaveAttribute(
            "href",
            "https://wa.me/14155238886?text=join%20alpha-beta",
          );
          const rh = (await resLink.boundingBox())?.height ?? 0;
          expect(rh).toBeGreaterThanOrEqual(48);
          await page.screenshot({
            path: "test-results/whatsapp-results-sandbox-en-390x844.png",
            fullPage: false,
          });
        }
        guards.assertClean();
      });
    }
  }
});
