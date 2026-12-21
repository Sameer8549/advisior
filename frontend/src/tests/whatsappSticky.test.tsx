import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { WhatsAppStickyButton } from "../components/WhatsAppStickyButton";
import type { Locale } from "../i18n";

afterEach(cleanup);

describe("WhatsAppStickyButton", () => {
  it.each<Locale>(["en", "kn", "hi", "te", "ta"])(
    "links directly to configured WHATSAPP_PUBLIC_NUMBER with pre-loaded 'hi' for %s",
    (loc) => {
      render(<WhatsAppStickyButton enabled locale={loc} publicNumber="919876543210" />);
      const link = screen.getByTestId("whatsapp-sticky-btn") as HTMLAnchorElement;
      expect(link.getAttribute("href")).toBe("https://wa.me/919876543210?text=hi");
      expect(link.getAttribute("target")).toBe("_blank");
      expect(link.getAttribute("rel")).toContain("noreferrer");
      expect(link.getAttribute("aria-label")?.length).toBeGreaterThan(5);
    },
  );
});
