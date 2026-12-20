import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { WhatsAppStickyButton } from "../components/WhatsAppStickyButton";
import type { Locale } from "../i18n";

describe("WhatsAppStickyButton", () => {
  it.each(["en", "kn", "hi", "te", "ta"] as Locale[])(
    "links directly to WhatsApp with pre-loaded 'hi' for %s",
    (loc) => {
      render(<WhatsAppStickyButton enabled locale={loc} />);
      const link = screen.getByTestId("whatsapp-sticky-btn") as HTMLAnchorElement;
      expect(link.getAttribute("href")).toBe("https://wa.me/14155238886?text=hi");
      expect(link.getAttribute("target")).toBe("_blank");
      expect(link.getAttribute("aria-label")?.length).toBeGreaterThan(5);
      expect(link.textContent?.trim().length).toBeGreaterThan(2);
    },
  );
});
