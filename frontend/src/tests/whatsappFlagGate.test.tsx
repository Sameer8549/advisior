import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { WhatsAppStickyButton } from "../components/WhatsAppStickyButton";

afterEach(() => {
  cleanup();
});

describe("WhatsAppStickyButton feature-flag gate", () => {
  it("renders nothing when the WhatsApp feature flag is off (default)", () => {
    const { container } = render(<WhatsAppStickyButton locale="en" />);
    expect(container.innerHTML).toBe("");
    expect(screen.queryByTestId("whatsapp-sticky-btn")).toBeNull();
    expect(screen.queryByRole("link", { name: /whatsapp/i })).toBeNull();
  });

  it("renders nothing when explicitly disabled", () => {
    const { container } = render(<WhatsAppStickyButton enabled={false} locale="kn" />);
    expect(container.innerHTML).toBe("");
    expect(screen.queryByTestId("whatsapp-sticky-btn")).toBeNull();
  });

  it("renders the WhatsApp link only when the flag is explicitly enabled", () => {
    render(<WhatsAppStickyButton enabled locale="en" />);
    const link = screen.getByTestId("whatsapp-sticky-btn");
    expect(link).toHaveAttribute("href", expect.stringContaining("https://wa.me/"));
  });
});
