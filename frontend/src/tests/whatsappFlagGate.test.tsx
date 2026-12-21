import { cleanup, render, renderHook, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  DISABLED_WHATSAPP_CONFIG,
  type PublicWhatsAppConfig,
  usePublicConfig,
} from "../api/usePublicConfig";
import {
  WhatsAppChatCard,
  WhatsAppResultsLink,
  WhatsAppStickyButton,
  buildWhatsAppChatUrl,
} from "../components/WhatsAppStickyButton";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("WhatsApp runtime public-config gate", () => {
  it("renders nothing when disabled (default)", () => {
    const { container } = render(
      <WhatsAppChatCard config={DISABLED_WHATSAPP_CONFIG} locale="en" />,
    );
    expect(container.innerHTML).toBe("");
    const res = render(<WhatsAppResultsLink config={DISABLED_WHATSAPP_CONFIG} locale="en" />);
    expect(res.container.innerHTML).toBe("");
    const legacy = render(
      <WhatsAppStickyButton enabled={false} locale="en" publicNumber="919876543210" />,
    );
    expect(legacy.container.innerHTML).toBe("");
  });

  it("renders nothing when enabled but number is missing or invalid", () => {
    const badEmpty: PublicWhatsAppConfig = {
      enabled: true,
      mode: "production",
      number: "",
      prefill: "hi",
    };
    expect(render(<WhatsAppChatCard config={badEmpty} locale="en" />).container.innerHTML).toBe("");
    cleanup();
    const badShort: PublicWhatsAppConfig = {
      enabled: true,
      mode: "production",
      number: "123",
      prefill: "hi",
    };
    expect(render(<WhatsAppChatCard config={badShort} locale="en" />).container.innerHTML).toBe("");
  });

  it("never defaults to Twilio sandbox 14155238886", () => {
    expect(buildWhatsAppChatUrl(null)).toBeNull();
    const { container } = render(<WhatsAppStickyButton enabled locale="en" />);
    expect(container.innerHTML).not.toContain("14155238886");
  });

  it("encodes join phrase and shows 72-hour note only in sandbox mode", () => {
    const sandboxCfg: PublicWhatsAppConfig = {
      enabled: true,
      mode: "sandbox",
      number: "14155238886",
      prefill: "join alpha-beta",
    };
    render(<WhatsAppChatCard config={sandboxCfg} locale="en" />);
    const card = screen.getByTestId("whatsapp-home-card");
    expect(card).toHaveAttribute(
      "href",
      "https://wa.me/14155238886?text=join%20alpha-beta",
    );
    expect(screen.getByTestId("whatsapp-sandbox-note").textContent).toContain("72");
    expect(card.style.position).not.toBe("fixed");
  });

  it("returns null in sandbox mode if join phrase is missing", () => {
    const missingJoin: PublicWhatsAppConfig = {
      enabled: true,
      mode: "sandbox",
      number: "14155238886",
      prefill: "   ",
    };
    expect(buildWhatsAppChatUrl(missingJoin)).toBeNull();
    expect(render(<WhatsAppChatCard config={missingJoin} locale="en" />).container.innerHTML).toBe(
      "",
    );
  });

  it("falls back safely to disabled when /v1/config/public fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new Error("network down")),
    );
    const { result } = renderHook(() => usePublicConfig());
    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.whatsapp).toEqual(DISABLED_WHATSAPP_CONFIG);
  });
});
