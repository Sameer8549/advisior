import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { I18N_COPY, type Locale } from "../i18n";
import { SeasonCheckInScreen } from "../screens/FieldsScreens";

const mockSubmitFeedback = vi.fn();

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    submitFeedback: (...args: unknown[]) => mockSubmitFeedback(...args),
  };
});

describe("Honest pilot feedback UI (stored=false)", () => {
  it("never claims saved when backend returns stored=false and provides copy in all 5 langs", async () => {
    const locales: Locale[] = ["en", "kn", "hi", "te", "ta"];
    for (const loc of locales) {
      expect(I18N_COPY[loc].ux.pilotFeedbackNotStored.length).toBeGreaterThan(10);
    }

    mockSubmitFeedback.mockResolvedValueOnce({
      ok: true,
      stored: false,
      id: "not-stored",
      created_at: "2026-12-19T12:00:00Z",
      note: "Not stored in this pilot",
    });

    render(
      <SeasonCheckInScreen
        field={{
          id: "f1",
          name: "North Plot",
          soil: "Black / Regur",
          season: "kharif",
          cropId: "jowar",
          result: "Jowar",
          tone: "crop-jowar",
          date: "2026-12-19",
        }}
        locale="en"
        onBack={() => undefined}
        onSaved={() => undefined}
        onSubmit={() => undefined}
      />,
    );

    const firstChoice = screen.getByRole("button", { name: new RegExp(I18N_COPY.en.checkInChoices[0].label, "i") });
    fireEvent.click(firstChoice);
    fireEvent.click(screen.getByRole("button", { name: I18N_COPY.en.save }));

    await waitFor(() => {
      expect(screen.getByText(/not stored in this pilot/i)).toBeTruthy();
    });
    expect(screen.queryByText(I18N_COPY.en.checkInSaved)).toBeNull();
    expect(mockSubmitFeedback).toHaveBeenCalledTimes(1);
  });
});
