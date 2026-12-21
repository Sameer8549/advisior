import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import {
  WhatsAppChatCard,
  WhatsAppResultsLink,
  WhatsAppStickyButton,
} from "../components/WhatsAppStickyButton";
import { I18N_COPY, type Locale } from "../i18n";

afterEach(cleanup);

const LOCALES: Locale[] = ["en", "kn", "hi", "te", "ta"];

describe("WhatsApp in-flow UI & 5-language copy", () => {
  it.each<Locale>(LOCALES)(
    "renders production link and complete translated copy for %s without sandbox note",
    (loc) => {
      const copy = I18N_COPY[loc].ux.whatsappSticky;
      expect(copy.cardTitle.length).toBeGreaterThan(2);
      expect(copy.cardHint.length).toBeGreaterThan(4);
      expect(copy.cta.length).toBeGreaterThan(1);
      expect(copy.sandboxNote).toContain("72");
      expect(copy.resultsLine.length).toBeGreaterThan(4);
      expect(copy.shareMenuEntry.length).toBeGreaterThan(4);
      expect(copy.greeting.length).toBeGreaterThan(1);

      render(
        <WhatsAppChatCard
          config={{ enabled: true, mode: "production", number: "919876543210", prefill: "" }}
          locale={loc}
        />,
      );
      const card = screen.getByTestId("whatsapp-home-card") as HTMLAnchorElement;
      expect(card.getAttribute("href")).toBe(
        `https://wa.me/919876543210?text=${encodeURIComponent(copy.greeting)}`,
      );
      expect(card.getAttribute("target")).toBe("_blank");
      expect(card.getAttribute("rel")).toContain("noreferrer");
      expect(screen.queryByTestId("whatsapp-sandbox-note")).toBeNull();
    },
  );

  it.each<Locale>(LOCALES)("renders Results link and legacy button cleanly for %s", (loc) => {
    render(
      <WhatsAppResultsLink
        config={{ enabled: true, mode: "production", number: "919876543210", prefill: "hi" }}
        locale={loc}
      />,
    );
    const resLink = screen.getByTestId("whatsapp-results-link") as HTMLAnchorElement;
    expect(resLink.getAttribute("href")).toBe("https://wa.me/919876543210?text=hi");
    cleanup();

    render(<WhatsAppStickyButton enabled locale={loc} publicNumber="919876543210" />);
    const legacy = screen.getByTestId("whatsapp-sticky-btn") as HTMLAnchorElement;
    expect(legacy.getAttribute("href")).toBe(
      `https://wa.me/919876543210?text=${encodeURIComponent(I18N_COPY[loc].ux.whatsappSticky.greeting)}`,
    );
  });
});
