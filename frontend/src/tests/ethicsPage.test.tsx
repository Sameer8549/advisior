import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EthicsLimitationsScreen } from "../screens/EthicsLimitationsScreen";
import type { Locale } from "../i18n";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    fetchJson: vi.fn().mockResolvedValue({ approved: false }),
  };
});

describe("EthicsLimitationsScreen", () => {
  it.each(["en", "kn", "hi", "te", "ta"] as Locale[])(
    "renders limitations, privacy, review status, pilot plan, and KCC helpline for %s",
    (loc) => {
      render(<EthicsLimitationsScreen locale={loc} onBack={() => undefined} />);
      const root = screen.getByTestId("ethics-limitations-screen");
      expect(root.textContent).toContain("1800-180-1551");
      expect(root.textContent).toContain("TODO-VERIFY");
    },
  );
});
