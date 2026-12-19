import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { COPIES, LOCALES, attachStrictGuards } from "./helpers";

const MATRIX_VIEWPORTS = [
  { name: "320x568", width: 320, height: 568 },
  { name: "360x640", width: 360, height: 640 },
  { name: "375x667", width: 375, height: 667 },
  { name: "390x844", width: 390, height: 844 },
  { name: "412x915", width: 412, height: 915 },
  { name: "768x1024", width: 768, height: 1024 },
  { name: "844x390-landscape", width: 844, height: 390 },
] as const;

const TEXT_SIZES = [0, 1, 2] as const;
const CONTRAST_MODES = [false, true] as const;

async function checkGeometryClean(page: Page, label: string) {
  const res = await page.evaluate((screenName) => {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const overflowX = document.documentElement.scrollWidth > vw + 1;

    const getVisibleRect = (el: HTMLElement): DOMRect | null => {
      const r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return null;
      let left = Math.max(0, r.left);
      let top = Math.max(0, r.top);
      let right = Math.min(vw, r.right);
      let bottom = Math.min(vh, r.bottom);

      let parent = el.parentElement;
      while (parent) {
        const ps = window.getComputedStyle(parent);
        if (ps.overflowY === "auto" || ps.overflowY === "scroll" || ps.overflowY === "hidden") {
          const pr = parent.getBoundingClientRect();
          top = Math.max(top, pr.top);
          bottom = Math.min(bottom, pr.bottom);
        }
        if (ps.overflowX === "auto" || ps.overflowX === "scroll") {
          const pr = parent.getBoundingClientRect();
          left = Math.max(left, pr.left);
          right = Math.min(right, pr.right);
        }
        parent = parent.parentElement;
      }
      if (right - left < 2 || bottom - top < 2) return null;
      return new DOMRect(left, top, right - left, bottom - top);
    };

    const candidates = Array.from(
      document.querySelectorAll<HTMLElement>(
        "button, a, input, select, textarea, h1, h2, h3, strong, p, small, .rank-pill, .source-pending-pill, .insights-summary-chip, .crop-top-tab, .data-furrow-row",
      ),
    ).filter((el) => {
      if (el.classList.contains("sr-only") || el.closest(".sr-only")) return false;
      const st = window.getComputedStyle(el);
      if (st.display === "none" || st.visibility === "hidden" || st.opacity === "0") return false;
      if (el.closest('[aria-hidden="true"]')) return false;
      return getVisibleRect(el) !== null;
    });

    const clipped: string[] = [];
    for (const el of candidates) {
      if (el.closest(".crop-top-tabs") || el.closest(".compare-table-scroll")) continue;
      const r = el.getBoundingClientRect();
      if (r.left < -1.5 || r.right > vw + 1.5) {
        clipped.push(
          `${el.tagName.toLowerCase()}("${(el.innerText || "").slice(0, 20).trim()}")[${r.left.toFixed(1)},${r.right.toFixed(1)}/${vw}]`,
        );
      }
    }

    const leafItems = candidates.filter((el) => {
      if (
        (el.tagName === "STRONG" ||
          el.tagName === "SMALL" ||
          el.tagName === "P" ||
          el.tagName === "SPAN") &&
        el.closest("button, a, .data-furrow-row, .source-pending-pill")
      ) {
        return false;
      }
      if (el.closest(".why-sheet:not(.is-open)") && el.tagName !== "BUTTON") return false;
      const openModal = document.querySelector(
        ".sheet-backdrop, .modal-backdrop, [role='dialog'], .why-sheet.is-open",
      );
      if (openModal && !openModal.contains(el)) return false;
      return true;
    });

    const overlaps: string[] = [];
    for (let i = 0; i < leafItems.length; i += 1) {
      const a = leafItems[i];
      const ra = getVisibleRect(a);
      if (!ra) continue;
      for (let j = i + 1; j < leafItems.length; j += 1) {
        const b = leafItems[j];
        if (a.contains(b) || b.contains(a)) continue;
        if (
          (a.closest(".why-sticky-head") && !b.closest(".why-sticky-head")) ||
          (b.closest(".why-sticky-head") && !a.closest(".why-sticky-head"))
        ) {
          continue;
        }
        const rb = getVisibleRect(b);
        if (!rb) continue;
        const xOv = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
        const yOv = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
        if (xOv > 2.5 && yOv > 2.5) {
          overlaps.push(
            `${a.tagName.toLowerCase()}.${(a.className || "").toString().split(" ")[0]}<->${b.tagName.toLowerCase()}.${(b.className || "").toString().split(" ")[0]}`,
          );
        }
      }
    }
    return { screenName, overflowX, clipped, overlaps };
  }, label);

  expect(res.overflowX, `Horizontal overflow at ${res.screenName}`).toBe(false);
  expect(res.clipped, `Viewport clipping at ${res.screenName}: ${res.clipped.join("; ")}`).toEqual(
    [],
  );
  expect(res.overlaps, `Element overlap at ${res.screenName}: ${res.overlaps.join("; ")}`).toEqual(
    [],
  );
}

async function applyTextSizeAndContrast(page: Page, size: 0 | 1 | 2, highContrast: boolean) {
  await page.evaluate(
    ({ sz, hc }) => {
      const shell = document.querySelector<HTMLElement>(".app-shell");
      if (!shell) return;
      shell.classList.remove("text-size-0", "text-size-1", "text-size-2");
      shell.classList.add(`text-size-${sz}`);
      if (hc) shell.classList.add("high-contrast");
      else shell.classList.remove("high-contrast");
    },
    { sz: size, hc: highContrast },
  );
}

test.describe("Performance Budgets & Full Mobile Matrix (Zero Sampling)", () => {
  test("Warm /v1/insights < 1.5s & Slow 3G + 4x CPU Results interactive < 2s on Chromium", async ({
    page,
    browserName,
  }) => {
    test.skip(browserName !== "chromium", "CDP throttling budget verification targets Chromium");
    const guards = attachStrictGuards(page);

    // 1. Measure warm /v1/insights first-byte/response under 1500 ms
    await page.goto("/", { waitUntil: "domcontentloaded" });
    const coldCheck = await page.evaluate(async () => {
      const apiBase =
        window.location.hostname === "127.0.0.1"
          ? "http://127.0.0.1:8000"
          : `${window.location.protocol}//${window.location.hostname}:8000`;
      const url = `${apiBase}/v1/insights?crop_id=rice&lat=15.46&lon=75.01&state=Karnataka&district=Dharwad&season=kharif&soil=black`;
      await fetch(url);
      const t0 = performance.now();
      const resp = await fetch(url);
      await resp.text();
      return { status: resp.status, warmMs: performance.now() - t0 };
    });
    expect(coldCheck.status).toBe(200);
    expect(
      coldCheck.warmMs,
      `Warm /v1/insights took ${coldCheck.warmMs.toFixed(1)}ms`,
    ).toBeLessThan(1500);

    // 2. Complete questions up to AnswerReview on normal speed, then enable Slow 3G + 4x CPU for Results transition
    await page.setViewportSize({ width: 360, height: 640 });
    await page.locator(".language-tile", { hasText: "English" }).click();
    await page.getByRole("button", { name: COPIES.en.enterManually }).click();
    await page.getByRole("button", { name: COPIES.en.saveLocation }).click();
    await page.getByRole("button", { name: COPIES.en.findCrop, exact: true }).click();
    await page.locator(".tile-skip").click();
    for (let s = 0; s < 4; s += 1) {
      await page.locator(".question-options button").first().click();
      await page.locator(".question-primary button").click();
    }
    await expect(page.locator(".answer-review-screen")).toBeVisible();

    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    await cdp.send("Network.enable");
    await cdp.send("Network.emulateNetworkConditions", {
      offline: false,
      downloadThroughput: (400 * 1024) / 8,
      uploadThroughput: (400 * 1024) / 8,
      latency: 150,
    });

    const startMs = Date.now();
    await page.getByRole("button", { name: COPIES.en.showMyCrops }).click();
    await expect(page.locator(".results-screen .result-fit-button")).toBeVisible({ timeout: 8000 });
    const interactiveMs = Date.now() - startMs;
    console.log(`[perf] Slow 3G + 4x CPU Results interactive: ${interactiveMs} ms`);
    expect(interactiveMs).toBeLessThan(2000);

    guards.assertClean();
  });

  for (const loc of LOCALES) {
    test(`[${loc.code}] Full 7 viewports x 3 text sizes x normal & high-contrast matrix + axe AA`, async ({
      page,
    }) => {
      test.setTimeout(300_000);
      const guards = attachStrictGuards(page);
      const t = COPIES[loc.code];

      await page.goto("/", { waitUntil: "domcontentloaded" });
      await page.locator(".language-tile", { hasText: loc.nativeLabel }).click();
      await page.getByRole("button", { name: t.enterManually }).click();
      await page.getByRole("button", { name: t.saveLocation }).click();
      await expect(page.locator(".home-screen")).toBeVisible();

      // Verify actual Settings UI buttons for text sizes 0, 1, 2 and high-contrast toggle work cleanly
      await page.getByRole("button", { name: t.settings }).click();
      await expect(page.locator(".settings-screen")).toBeVisible();
      for (const sz of TEXT_SIZES) {
        await page.locator(".text-size-setting button").nth(sz).click();
        await expect(page.locator(`.app-shell.text-size-${sz}`)).toBeVisible();
      }
      await page.locator(".big-switch-row").nth(1).click();
      await expect(page.locator(".app-shell.high-contrast")).toBeVisible();
      await page.locator(".big-switch-row").nth(1).click();
      await page.locator(".text-size-setting button").nth(1).click();
      await page.locator(".inner-header button").first().click();
      await expect(page.locator(".sticker-toast")).toHaveCount(0);

      const AXE_VIEWPORTS = new Set(["320x568", "768x1024", "844x390-landscape"]);

      // Sweep ALL 7 viewports x 3 text sizes x 2 contrast modes on Home (42 combinations)
      for (const vp of MATRIX_VIEWPORTS) {
        await page.setViewportSize({ width: vp.width, height: vp.height });
        for (const sz of TEXT_SIZES) {
          for (const hc of CONTRAST_MODES) {
            await applyTextSizeAndContrast(page, sz, hc);
            await checkGeometryClean(page, `${loc.code}|Home|${vp.name}|sz=${sz}|hc=${hc}`);
          }
        }
        if (AXE_VIEWPORTS.has(vp.name)) {
          for (const hc of CONTRAST_MODES) {
            await applyTextSizeAndContrast(page, 1, hc);
            const axe = await new AxeBuilder({ page }).analyze();
            const severe = axe.violations.filter(
              (v) => v.impact === "serious" || v.impact === "critical",
            );
            expect(severe, `Axe ${loc.code} Home ${vp.name} hc=${hc}`).toEqual([]);
          }
        }
      }

      // Restore normal settings and sweep Questions across ALL 7 viewports x 3 sizes x 2 contrasts
      await applyTextSizeAndContrast(page, 1, false);
      await page.setViewportSize({ width: 390, height: 844 });
      await page.getByRole("button", { name: t.findCrop, exact: true }).click();
      await page.locator(".tile-skip").click();
      await expect(page.locator(".question-screen")).toBeVisible();
      for (const vp of MATRIX_VIEWPORTS) {
        await page.setViewportSize({ width: vp.width, height: vp.height });
        for (const sz of TEXT_SIZES) {
          for (const hc of CONTRAST_MODES) {
            await applyTextSizeAndContrast(page, sz, hc);
            await checkGeometryClean(page, `${loc.code}|Question0|${vp.name}|sz=${sz}|hc=${hc}`);
          }
        }
      }

      await applyTextSizeAndContrast(page, 1, false);
      await page.setViewportSize({ width: 390, height: 844 });
      for (let s = 0; s < 4; s += 1) {
        await page.locator(".question-options button").first().click();
        await page.locator(".question-primary button").click();
      }
      await page.getByRole("button", { name: t.showMyCrops }).click();
      await expect(page.locator(".results-screen")).toBeVisible({ timeout: 15_000 });

      // Sweep ALL 7 viewports x 3 text sizes x 2 contrast modes on Results (42 combinations)
      for (const vp of MATRIX_VIEWPORTS) {
        await page.setViewportSize({ width: vp.width, height: vp.height });
        for (const sz of TEXT_SIZES) {
          for (const hc of CONTRAST_MODES) {
            await applyTextSizeAndContrast(page, sz, hc);
            await checkGeometryClean(page, `${loc.code}|Results|${vp.name}|sz=${sz}|hc=${hc}`);
          }
        }
        if (AXE_VIEWPORTS.has(vp.name)) {
          for (const hc of CONTRAST_MODES) {
            await applyTextSizeAndContrast(page, 1, hc);
            const axe = await new AxeBuilder({ page }).analyze();
            const severe = axe.violations.filter(
              (v) => v.impact === "serious" || v.impact === "critical",
            );
            expect(severe, `Axe ${loc.code} Results ${vp.name} hc=${hc}`).toEqual([]);
          }
        }
      }

      // Sweep WhySheet & Breakdown-Now across all 7 viewports (normal & high contrast, text size 0..2)
      await applyTextSizeAndContrast(page, 1, false);
      await page.setViewportSize({ width: 390, height: 844 });
      await page.locator(".why-handle").click();
      await expect(page.locator(".why-sheet.is-open")).toBeVisible();
      for (const vp of MATRIX_VIEWPORTS) {
        await page.setViewportSize({ width: vp.width, height: vp.height });
        for (const sz of TEXT_SIZES) {
          for (const hc of CONTRAST_MODES) {
            await applyTextSizeAndContrast(page, sz, hc);
            await checkGeometryClean(page, `${loc.code}|WhySheet|${vp.name}|sz=${sz}|hc=${hc}`);
          }
        }
      }
      await page.locator(".why-close-btn").click();

      await applyTextSizeAndContrast(page, 1, false);
      await page.setViewportSize({ width: 390, height: 844 });
      await page.locator(".result-fit-button").click();
      await expect(page.getByRole("dialog")).toBeVisible();
      for (const vp of MATRIX_VIEWPORTS) {
        await page.setViewportSize({ width: vp.width, height: vp.height });
        for (const sz of TEXT_SIZES) {
          for (const hc of CONTRAST_MODES) {
            await applyTextSizeAndContrast(page, sz, hc);
            await checkGeometryClean(page, `${loc.code}|Breakdown|${vp.name}|sz=${sz}|hc=${hc}`);
          }
        }
      }

      guards.assertClean();
    });
  }
});
