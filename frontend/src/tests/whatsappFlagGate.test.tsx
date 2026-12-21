import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { WhatsAppStickyButton } from "../components/WhatsAppStickyButton";

afterEach(() => {
  cleanup();
});

describe("WhatsAppStickyButton feature-flag & WHATSAPP_PUBLIC_NUMBER gate", () => {
  it("renders nothing when the WhatsApp feature flag is off (default)", () => {
    const { container } = render(<WhatsAppStickyButton locale="en" publicNumber="919876543210" />);
    expect(container.innerHTML).toBe("");
    expect(screen.queryByTestId("whatsapp-sticky-btn")).toBeNull();
  });

  it("renders nothing when flag is ON but WHATSAPP_PUBLIC_NUMBER is missing or invalid", () => {
    const empty = render(<WhatsAppStickyButton enabled locale="en" publicNumber="" />);
    expect(empty.container.innerHTML).toBe("");
    cleanup();
    const short = render(<WhatsAppStickyButton enabled locale="en" publicNumber="123" />);
    expect(short.container.innerHTML).toBe("");
  });

  it("never defaults to Twilio sandbox 14155238886", () => {
    const { container } = render(<WhatsAppStickyButton enabled locale="en" />);
    expect(container.innerHTML).not.toContain("14155238886");
  });

  it("renders the WhatsApp link only when flag is ON and a valid public number is set", () => {
    render(<WhatsAppStickyButton enabled locale="en" publicNumber="+91 98765-43210" />);
    const link = screen.getByTestId("whatsapp-sticky-btn");
    expect(link).toHaveAttribute("href", "https://wa.me/919876543210?text=hi");
  });
});
