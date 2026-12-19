import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { WhatsAppCropAdvisorScreen } from "../screens/WhatsAppCropAdvisorScreen";
import type { Locale } from "../i18n";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    fetchRecommend: vi.fn().mockRejectedValue(new Error("offline test")),
    fetchWeather: vi.fn().mockRejectedValue(new Error("offline test")),
  };
});

describe("WhatsAppCropAdvisorScreen (/whatsapp)", () => {
  it("renders visual image-option tiles across soil, season, rain, and water and updates recommendations dynamically", async () => {
    const onLocaleChange = vi.fn();
    const onBack = vi.fn();

    render(
      <WhatsAppCropAdvisorScreen
        locale="en"
        location={{ state: "Karnataka", district: "Bengaluru", lat: 12.97, lon: 77.59 }}
        onBack={onBack}
        onLocaleChange={onLocaleChange}
      />,
    );

    expect(screen.getByTestId("whatsapp-advisor-page")).toBeTruthy();
    expect(screen.getByTestId("wa-tile-soil-black")).toBeTruthy();
    expect(screen.getByTestId("wa-tile-season-kharif")).toBeTruthy();
    expect(screen.getByTestId("wa-tile-rain-medium")).toBeTruthy();
    expect(screen.getByTestId("wa-tile-water-rainfed")).toBeTruthy();

    const beforeLink = screen.getByTestId("wa-open-bot-link").getAttribute("href") || "";
    expect(beforeLink).toContain("https://wa.me/14155238886?text=");

    // Switch to clay + high rain + canal -> dynamic crop match & preview update
    fireEvent.click(screen.getByTestId("wa-tile-soil-clay"));
    fireEvent.click(screen.getByTestId("wa-tile-rain-high"));
    fireEvent.click(screen.getByTestId("wa-tile-water-canal"));

    await waitFor(() => {
      const afterLink = screen.getByTestId("wa-open-bot-link").getAttribute("href") || "";
      expect(afterLink).not.toBe(beforeLink);
      expect(decodeURIComponent(afterLink)).toContain("Clay");
      expect(decodeURIComponent(afterLink)).toContain("1800-180-1551");
    });

    fireEvent.click(screen.getByTestId("wa-lang-kn"));
    expect(onLocaleChange).toHaveBeenCalledWith("kn");
  });

  it.each(["en", "kn", "hi", "te", "ta"] as Locale[])(
    "renders localized copy cleanly for %s",
    (loc) => {
      render(
        <WhatsAppCropAdvisorScreen
          locale={loc}
          location={{ state: "Karnataka", district: "Bengaluru", lat: 12.97, lon: 77.59 }}
          onBack={() => undefined}
          onLocaleChange={() => undefined}
        />,
      );
      expect(screen.getByTestId("whatsapp-advisor-page").textContent).toContain("1800-180-1551");
    },
  );
});
