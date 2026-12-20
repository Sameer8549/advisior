import { expect, test, type Page } from "@playwright/test";
import { COPIES, LOCALES, attachStrictGuards } from "./helpers";

const WIDTHS = [320, 360, 390, 412] as const;

type GeometryIssue = {
  screen: string;
  overlaps: string[];
  clipped: string[];
  overflowX: boolean;
};

async function inspectNoOverlapOrClipping(page: Page, screen: string): Promise<GeometryIssue> {
  return page.evaluate((screenName) => {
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
        const overflowY = ps.overflowY;
        const overflowX = ps.overflowX;
        if (
          overflowY === "auto" ||
          overflowY === "scroll" ||
          overflowY === "hidden" ||
          overflowX === "auto" ||
          overflowX === "scroll"
        ) {
          const pr = parent.getBoundingClientRect();
          if (overflowY === "auto" || overflowY === "scroll" || overflowY === "hidden") {
            top = Math.max(top, pr.top);
            bottom = Math.min(bottom, pr.bottom);
          }
          if (overflowX === "auto" || overflowX === "scroll") {
            left = Math.max(left, pr.left);
            right = Math.min(right, pr.right);
          }
        }
        parent = parent.parentElement;
      }
      if (right - left < 2 || bottom - top < 2) return null;
      return new DOMRect(left, top, right - left, bottom - top);
    };

    // Gather visible interactive elements and leaf text nodes/headings/badges
    const candidates = Array.from(
      document.querySelectorAll<HTMLElement>(
        "button, a, input, select, textarea, h1, h2, h3, strong, p, small, .rank-pill, .source-pending-pill, .insights-summary-chip, .crop-top-tab, .data-furrow-row",
      ),
    ).filter((el) => {
      if (el.classList.contains("sr-only") || el.closest(".sr-only")) return false;
      const style = window.getComputedStyle(el);
      if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") {
        return false;
      }
      if (el.closest('[aria-hidden="true"]')) return false;
      const vis = getVisibleRect(el);
      if (!vis) return false;
      return true;
    });

    // Check horizontal clipping against viewport edge for elements inside active non-horizontal-scrollable containers.
    const clipped: string[] = [];
    for (const el of candidates) {
      if (el.closest(".crop-top-tabs") || el.closest(".compare-table-scroll")) continue;
      const r = el.getBoundingClientRect();
      if (r.left < -1.5 || r.right > vw + 1.5) {
        const tag = `${el.tagName.toLowerCase()}.${(el.className || "").toString().split(" ").slice(0, 2).join(".")}`;
        clipped.push(
          `${tag} ("${(el.innerText || el.getAttribute("aria-label") || "").slice(0, 24).trim()}") [left=${r.left.toFixed(1)}, right=${r.right.toFixed(1)}, vw=${vw}]`,
        );
      }
    }

    // Check pairwise overlap between sibling/independent visible items (buttons, interactive links, headings, badges, chips)
    const leafItems = candidates.filter((el) => {
      // If a <button> or <a> contains text, test the button/link itself rather than both button AND inner strong/small
      if (
        (el.tagName === "STRONG" ||
          el.tagName === "SMALL" ||
          el.tagName === "P" ||
          el.tagName === "SPAN") &&
        el.closest("button, a, .data-furrow-row, .source-pending-pill")
      ) {
        return false;
      }
      // If closed WhySheet handle is peeking at bottom, skip items strictly behind the why-sheet if collapsed vs open
      if (el.closest(".why-sheet:not(.is-open)") && el.tagName !== "BUTTON") return false;
      // Ignore elements inside background screens obscured by a modal dialog/sheet or open why-sheet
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
        // Skip two elements if one is strictly sticky-header and another scrolled under it
        if (
          (a.closest(".why-sticky-head") && !b.closest(".why-sticky-head")) ||
          (b.closest(".why-sticky-head") && !a.closest(".why-sticky-head"))
        ) {
          continue;
        }
        const rb = getVisibleRect(b);
        if (!rb) continue;
        const xOverlap = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
        const yOverlap = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
        if (xOverlap > 2.5 && yOverlap > 2.5) {
          const la = `${a.tagName.toLowerCase()}.${(a.className || "").toString().split(" ")[0]}("${(a.innerText || a.getAttribute("aria-label") || "").slice(0, 18).trim()}")`;
          const lb = `${b.tagName.toLowerCase()}.${(b.className || "").toString().split(" ")[0]}("${(b.innerText || b.getAttribute("aria-label") || "").slice(0, 18).trim()}")`;
          overlaps.push(`${la} <-> ${lb} (${xOverlap.toFixed(1)}x${yOverlap.toFixed(1)}px)`);
        }
      }
    }

    return { screen: screenName, overlaps, clipped, overflowX };
  }, screen);
}

async function assertCleanGeometry(page: Page, screen: string) {
  const res = await inspectNoOverlapOrClipping(page, screen);
  expect(res.overflowX, `Horizontal scroll on ${screen}`).toBe(false);
  expect(res.clipped, `Viewport clipping on ${screen}: ${res.clipped.join("; ")}`).toEqual([]);
  expect(res.overlaps, `Element overlap on ${screen}: ${res.overlaps.join("; ")}`).toEqual([]);

  // Fixed-position inventory: on phone widths (< 768px), only designed bottom action bars/overlays may be fixed
  const unexpectedFixed = await page.evaluate(() => {
    if (window.innerWidth >= 768) return [];
    const allowed = new Set([
      "sheet-backdrop",
      "why-sheet",
      "bottom-bar",
      "sticker-toast",
      "screen-flood",
      "action-loading",
      "loading-overlay",
      "dev-build-badge",
    ]);
    return Array.from(document.querySelectorAll<HTMLElement>("*"))
      .filter((el) => {
        const st = window.getComputedStyle(el);
        if (st.position !== "fixed" || st.display === "none" || st.visibility === "hidden") {
          return false;
        }
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) return false;
        return !Array.from(el.classList).some((c) => allowed.has(c));
      })
      .map((el) => `${el.tagName.toLowerCase()}.${Array.from(el.classList).join(".")}`);
  });
  expect(
    unexpectedFixed,
    `Unexpected position:fixed elements at phone width on ${screen}`,
  ).toEqual([]);
}

test.describe("Zero Overlap & Viewport Clipping across 320/360/390/412 px in All 5 Languages", () => {
  for (const loc of LOCALES) {
    test(`[${loc.code}] every screen has zero overlapping text/controls and zero edge clipping at 320, 360, 390, 412 px`, async ({
      page,
    }) => {
      test.setTimeout(360_000);
      const guards = attachStrictGuards(page);
      const t = COPIES[loc.code];

      for (const width of WIDTHS) {
        await page.setViewportSize({ width, height: 740 });
        await page.goto("/", { waitUntil: "domcontentloaded" });

        // 1. Language Screen
        await expect(page.locator(".language-screen")).toBeVisible();
        await assertCleanGeometry(page, `${loc.code}@${width}:Language`);
        await page.locator(".language-tile", { hasText: loc.nativeLabel }).click();

        // 2. Location Screen
        await expect(page.locator(".location-screen")).toBeVisible();
        await assertCleanGeometry(page, `${loc.code}@${width}:Location`);
        await page.getByRole("button", { name: t.enterManually }).click();
        await page.getByRole("button", { name: t.saveLocation }).click();

        // 3. Home Screen (closed & More drawer)
        await expect(page.locator(".home-screen")).toBeVisible();
        await assertCleanGeometry(page, `${loc.code}@${width}:Home`);
        await page.getByTestId("home-more-btn").click();
        await expect(page.getByTestId("home-more-drawer")).toBeVisible();
        await assertCleanGeometry(page, `${loc.code}@${width}:Home-MoreDrawer`);
        await page.getByTestId("home-more-btn").click();

        // Check Ask + Settings at 320 and 412 to keep total run fast & complete
        if (width === 320 || width === 412) {
          await page.locator(".home-secondary-row button", { hasText: t.askAdvisorTitle }).click();
          await expect(page.locator(".ask-screen")).toBeVisible();
          await assertCleanGeometry(page, `${loc.code}@${width}:Ask`);
          await page.locator(".inner-header button").first().click();

          await page.getByRole("button", { name: t.settings }).click();
          await expect(page.locator(".settings-screen")).toBeVisible();
          await assertCleanGeometry(page, `${loc.code}@${width}:Settings`);
          await page.locator(".inner-header button").first().click();
        }

        // 4. Soil Test Optional Step -> Questions -> Review -> Results
        await page.getByRole("button", { name: t.findCrop, exact: true }).click();
        await expect(page.locator(".soil-test-step-screen")).toBeVisible();
        await assertCleanGeometry(page, `${loc.code}@${width}:SoilTestStep`);
        await page.locator(".tile-skip").click();

        await expect(page.locator(".question-screen")).toBeVisible();
        await assertCleanGeometry(page, `${loc.code}@${width}:Question-0`);
        for (let s = 0; s < 4; s += 1) {
          await page.locator(".question-options button").first().click();
          await page.locator(".question-primary button").click();
        }

        await expect(page.locator(".answer-review-screen")).toBeVisible();
        await assertCleanGeometry(page, `${loc.code}@${width}:Review`);
        await page.getByRole("button", { name: t.showMyCrops }).click();

        // 5. Results Screen + More menu + Sources sheet
        await expect(page.locator(".results-screen")).toBeVisible({ timeout: 15_000 });
        await assertCleanGeometry(page, `${loc.code}@${width}:Results`);

        await page.getByTestId("results-sources-link").click();
        await expect(page.getByTestId("sources-sheet-list")).toBeVisible();
        await assertCleanGeometry(page, `${loc.code}@${width}:SourcesSheet`);
        await page.keyboard.press("Escape");

        // 6. Why This Crop Sheet
        await page.locator(".why-handle").click();
        await expect(page.locator(".why-sheet.is-open")).toBeVisible();
        await assertCleanGeometry(page, `${loc.code}@${width}:WhySheet`);
        await page.locator(".why-close-btn").click();

        // 7. Breakdown Sheet (2 sections: Reason + Single-Line Month-Filtered Graph)
        await page.locator(".result-fit-button").click();
        await expect(page.getByRole("dialog")).toBeVisible();
        await expect(page.getByTestId("breakdown-reason-section")).toBeVisible();
        await expect(page.getByTestId("breakdown-graph-section")).toBeVisible();
        await assertCleanGeometry(page, `${loc.code}@${width}:Breakdown-Fit`);
        await page.locator('[data-graph-metric="rainfall"]').click();
        await page.locator('[data-filter-month="7"]').click();
        await expect(page.getByTestId("dynamic-breakdown-svg")).toBeVisible();
        await assertCleanGeometry(page, `${loc.code}@${width}:Breakdown-Rainfall`);
        await page.locator('[data-graph-metric="price"]').click();
        await assertCleanGeometry(page, `${loc.code}@${width}:Breakdown-Price`);
        await page.keyboard.press("Escape");

        // Reset localStorage between widths so flow starts from Language cleanly
        await page.evaluate(() => window.localStorage.clear());
      }

      guards.assertClean();
    });
  }
});
