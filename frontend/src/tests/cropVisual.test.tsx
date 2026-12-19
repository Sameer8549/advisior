import { fireEvent, render, screen } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";
import cropsData from "../data/crops.json";
import { SUPPORTED_LOCALES, ensureLocaleLoaded } from "../i18n";
import {
  GROWTH_STAGE_ORDER,
  getCalendarMonthForDay,
  getCropGrowthMeta,
  getPlantAccessibleName,
  getStageForDay,
} from "../engine/growthStages";
import { CropIcon } from "../components/plants/CropIcon";
import { CropPlant } from "../components/plants/CropPlant";
import { cropVisual, getCropVisual } from "../components/plants/cropVisual";
import type { CropId, PlantSize } from "../components/plants/types";
import { GrowthScrubber } from "../components/GrowthScrubber";

describe("cropVisual registry & botanical growth stages", () => {
  beforeAll(async () => {
    await Promise.all(SUPPORTED_LOCALES.map((loc) => ensureLocaleLoaded(loc)));
  });

  it("maps every crop in crops.json without falling back to a generic plant", () => {
    const jsonIds = cropsData.crops.map((c) => c.id).sort();
    const visualIds = Object.keys(cropVisual).sort();
    expect(visualIds).toEqual(jsonIds);

    for (const id of jsonIds) {
      const entry = getCropVisual(id);
      expect(entry.cropId).toBe(id);
      expect(typeof entry.Plant).toBe("function");
      expect(typeof entry.Icon).toBe("function");
    }

    expect(() => getCropVisual("unknown-generic-crop")).toThrow();
  });

  it("validates contiguous 5-stage ranges and TODO-VERIFY provenance per crop", () => {
    for (const raw of cropsData.crops) {
      const cropId = raw.id as CropId;
      const meta = getCropGrowthMeta(cropId);
      expect(meta.stages.map((s) => s.id)).toEqual([...GROWTH_STAGE_ORDER]);
      expect(meta.verification).toBe("TODO-VERIFY");
      expect(meta.source.length).toBeGreaterThan(10);

      let expectedStart = 1;
      for (const span of meta.stages) {
        expect(span.start_day).toBe(expectedStart);
        expect(span.end_day).toBeGreaterThanOrEqual(span.start_day);
        expectedStart = span.end_day + 1;
      }
      expect(expectedStart - 1).toBe(meta.durationMax);
    }
  });

  it("formats accessible names cleanly including exact Rice flowering day 70 example", () => {
    expect(getPlantAccessibleName("rice", "flowering", 70, "en")).toBe(
      "Rice plant at flowering stage, day 70",
    );

    for (const loc of SUPPORTED_LOCALES) {
      const label = getPlantAccessibleName("groundnut", "fill", 85, loc);
      expect(label.trim().length).toBeGreaterThan(8);
      expect(label).toContain("85");
    }
  });

  it("renders every crop × stage × size combination plus icons and soil roots", () => {
    const sizes: PlantSize[] = ["sm", "md", "lg"];
    for (const raw of cropsData.crops) {
      const cropId = raw.id as CropId;
      const meta = getCropGrowthMeta(cropId);
      const { unmount: unmountIcon } = render(<CropIcon cropId={cropId} size={20} />);
      unmountIcon();

      for (const span of meta.stages) {
        const day = Math.floor((span.start_day + span.end_day) / 2);
        for (const sz of sizes) {
          const { unmount } = render(
            <CropPlant
              cropId={cropId}
              day={day}
              showRoots={sz === "md"}
              size={sz}
              soilType="black"
              stage={span.id}
            />,
          );
          const svg = screen.getByRole("img");
          expect(svg.getAttribute("data-crop")).toBe(cropId);
          expect(svg.getAttribute("data-size")).toBe(sz);
          expect(svg.getAttribute("aria-label")).toBe(
            getPlantAccessibleName(cropId, span.id, day, "en"),
          );
          unmount();
        }
      }
    }
  }, 15000);

  it("updates GrowthScrubber stage, day, and calendar month only on user interaction", () => {
    const onChangeDay = vi.fn();
    render(
      <GrowthScrubber
        cropId="rice"
        day={70}
        locale="en"
        onChangeDay={onChangeDay}
        seasonKey="kharif"
      />,
    );

    expect(screen.getByRole("slider")).toHaveAttribute("value", "70");
    const monthEarly = getCalendarMonthForDay("rice", 10, "kharif", "en");
    const monthLate = getCalendarMonthForDay("rice", 130, "kharif", "en");
    expect(monthLate.monthIndex).not.toBe(monthEarly.monthIndex);
    expect(getStageForDay("rice", 130).stage).toBe("maturity");

    const maturityBtn = screen.getByRole("button", { name: /Maturity/i });
    fireEvent.click(maturityBtn);
    expect(onChangeDay).toHaveBeenCalledTimes(1);
    expect(onChangeDay.mock.calls[0][0]).toBeGreaterThanOrEqual(126);

    const slider = screen.getByRole("slider");
    fireEvent.change(slider, { target: { value: "8" } });
    expect(onChangeDay).toHaveBeenLastCalledWith(8);
  });
});
