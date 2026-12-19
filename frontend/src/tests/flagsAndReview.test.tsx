import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ReviewedBadge } from "../components/ReviewedBadge";
import * as client from "../api/client";

describe("ReviewedBadge", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
  });

  it("stays hidden when review sign-off is not approved", async () => {
    vi.spyOn(client, "fetchJson").mockResolvedValue({ approved: false });
    const { container } = render(<ReviewedBadge locale="en" />);
    await waitFor(() => expect(container.textContent).toBe(""));
    expect(screen.queryByTestId("reviewed-signoff-badge")).toBeNull();
  });

  it("renders reviewer name, institution, and date only after approval", async () => {
    vi.spyOn(client, "fetchJson").mockResolvedValue({
      approved: true,
      reviewer_name: "Dr. Meera Rao",
      institution: "UAS Bengaluru",
      reviewed_at: "2026-12-19T12:00:00Z",
      rules_version: "2026.12.1",
    });
    render(<ReviewedBadge locale="en" />);
    const badge = await screen.findByTestId("reviewed-signoff-badge");
    expect(badge.textContent).toContain("Dr. Meera Rao");
    expect(badge.textContent).toContain("UAS Bengaluru");
    expect(badge.textContent).toContain("2026-12-19");
  });
});
