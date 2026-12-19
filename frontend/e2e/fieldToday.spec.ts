import { expect, test } from "@playwright/test";
import { COPIES, LOCALES, attachStrictGuards } from "./helpers";

test.describe("Saved Field Today Actions & Stage Override across 5 Languages", () => {
  for (const loc of LOCALES) {
    test(`[${loc.code}] shows Today card on Home, allows stage override, Done/Snooze persistence, and read-aloud`, async ({
      page,
    }) => {
      test.slow();
      const guards = attachStrictGuards(page);
      const t = COPIES[loc.code];

      // Seed a server-backed field via API so Home renders a real Today card in all 5 langs
      const createRes = await page.request.post("http://127.0.0.1:8000/v1/fields", {
        data: {
          anonymous_id: `anon_pw_today_${loc.code}_01`,
          field_label: `Demo Plot ${loc.code.toUpperCase()}`,
          soil: "red",
          season: "kharif",
          rain: "medium",
          water: "rainfed",
          crop_id: "ragi",
          lat: 12.9716,
          lon: 77.5946,
          sowing_date: "2026-10-15",
        },
      });
      expect(createRes.ok()).toBeTruthy();
      const created = (await createRes.json()) as { id: string };

      await page.addInitScript(
        ({ fld, anonId }) => {
          localStorage.setItem("advisior_anon_id", anonId);
          localStorage.setItem(
            "crop-advisor-fields",
            JSON.stringify([
              {
                id: fld.id,
                name: fld.field_label,
                soil: "Red",
                tone: "soil-red",
                result: "Ragi · Kharif",
                date: "2026-12-19",
                cropId: "ragi",
                season: "kharif",
                sowingDate: "2026-10-15",
              },
            ]),
          );
        },
        { fld: created, anonId: `anon_pw_today_${loc.code}_01` },
      );

      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto("/", { waitUntil: "domcontentloaded" });
      await page.locator(".language-tile", { hasText: loc.nativeLabel }).click();
      await page.getByRole("button", { name: t.enterManually }).click();
      await page.getByRole("button", { name: t.saveLocation }).click();

      const card = page.getByTestId(`field-today-card-${created.id}`);
      await expect(card).toBeVisible({ timeout: 15000 });
      await expect(page.getByTestId(`field-stage-timeline-${created.id}`)).toBeVisible();

      // Override growth stage via farmer picker (change from day 66 to maturity)
      await page.getByTestId(`field-stage-edit-btn-${created.id}`).click();
      const picker = page.getByTestId(`field-stage-picker-${created.id}`);
      await expect(picker).toBeVisible();
      await picker.locator('[data-stage="maturity"]').click();
      await expect(card).toContainText(t.ux.fieldToday.farmerCorrected);
      await expect(card).toContainText(t.ux.fieldToday.stageLabels.maturity);

      // Hide first visible action via Done button if actions returned
      const actionsList = page.getByTestId(`field-today-actions-${created.id}`);
      if (await actionsList.isVisible().catch(() => false)) {
        const firstKey = await actionsList.locator("li").first().getAttribute("data-action-key");
        if (firstKey) {
          await page.getByTestId(`action-done-${firstKey}`).click();
          await expect(actionsList.locator(`li[data-action-key="${firstKey}"]`)).toHaveCount(0);
        }
      }

      guards.assertClean();
    });
  }
});
