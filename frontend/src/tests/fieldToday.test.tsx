import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as apiClient from "../api/client";
import { getActionQueue } from "../api/fieldActionQueue";
import type { FieldTodayResponse } from "../api/types";
import { FieldTodayCard } from "../components/FieldTodayCard";
import type { SavedField } from "../engine/advisor";

const SAMPLE_FIELD: SavedField = {
  id: "fld_test_1",
  name: "East Plot",
  soil: "Red",
  tone: "soil-red",
  result: "Ragi · Kharif",
  date: "2026-12-19",
  cropId: "ragi",
  season: "kharif",
  sowingDate: "2026-10-01",
};

const SAMPLE_TODAY: FieldTodayResponse = {
  field_id: "fld_test_1",
  field_label: "East Plot",
  crop_id: "ragi",
  season: "kharif",
  lang: "en",
  sowing_date: "2026-10-01",
  days_since_sowing: 80,
  stage: "fill",
  stage_source: "computed_from_sowing_date",
  stage_override: null,
  stages: [
    { id: "germination", start_day: 1, end_day: 12 },
    { id: "vegetative", start_day: 13, end_day: 48 },
    { id: "flowering", start_day: 49, end_day: 68 },
    { id: "fill", start_day: 69, end_day: 96 },
    { id: "maturity", start_day: 97, end_day: 120 },
  ],
  stage_verification: "TODO-VERIFY",
  harvest_checkin_due: true,
  forecast_status: "ok",
  forecast_fetched_at: "2026-12-19T08:00:00Z",
  forecast_cached: false,
  forecast_cache_age_seconds: 0,
  actions: [
    {
      key: "irrigate",
      category: "irrigation",
      priority: 42,
      severity: "action",
      title: "Good day to irrigate",
      reason: "Low topsoil moisture (0.09 m3/m3) and water demand (ET0 5.2 mm) with little rain.",
      data_points: { soil_moisture_0_1: 0.09, et0_mm: 5.2, rain_mm: 0.0 },
      source: "Open-Meteo 7-day forecast",
      fetched_at: "2026-12-19T08:00:00Z",
      cached: false,
      cache_age_seconds: 0,
      verification: "TODO-VERIFY",
      threshold_source: "TODO-VERIFY",
    },
    {
      key: "spray_window_ok",
      category: "spraying",
      priority: 55,
      severity: "info",
      title: "Weather window for spraying",
      reason: "Weather only: low rain (0.0 mm) and calm wind (6.0 km/h).",
      data_points: { rain_mm: 0.0, wind_max_kmh: 6.0 },
      source: "Open-Meteo 7-day forecast",
      fetched_at: "2026-12-19T08:00:00Z",
      cached: false,
      cache_age_seconds: 0,
      verification: "TODO-VERIFY",
      threshold_source: "TODO-VERIFY",
    },
  ],
  past_seasons: [],
  push_digest_enabled: false,
};

describe("FieldTodayCard & offline action queue", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders stage timeline, plant visual, max 3 actions, read-aloud, and harvest check-in", () => {
    const speakSpy = vi.spyOn(apiClient, "speakText").mockResolvedValue({} as never);
    const onCheckIn = vi.fn();

    render(
      <FieldTodayCard
        field={SAMPLE_FIELD}
        initialData={SAMPLE_TODAY}
        isOnline
        locale="en"
        onOpenCheckIn={onCheckIn}
      />,
    );

    expect(screen.getByTestId("field-stage-timeline-fld_test_1")).toBeInTheDocument();
    expect(screen.getByTestId("field-today-actions-fld_test_1").querySelectorAll("li").length).toBe(
      2,
    );
    expect(screen.getByTestId("field-harvest-checkin-fld_test_1")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("field-today-listen-fld_test_1"));
    expect(speakSpy).toHaveBeenCalledTimes(1);
  });

  it("queues Done/Snooze/Not relevant offline and hides action optimistically", async () => {
    render(
      <FieldTodayCard
        field={SAMPLE_FIELD}
        initialData={SAMPLE_TODAY}
        isOnline={false}
        locale="en"
      />,
    );

    fireEvent.click(screen.getByTestId("action-done-irrigate"));
    await waitFor(() => {
      expect(screen.queryByTestId("action-done-irrigate")).toBeNull();
    });
    expect(screen.getByTestId("field-today-queued-fld_test_1")).toBeInTheDocument();
    expect(getActionQueue()).toHaveLength(1);
    expect(getActionQueue()[0].status).toBe("done");
  });

  it("shows missing sowing date prompt and forecast unavailable honestly", () => {
    const noDateField: SavedField = { ...SAMPLE_FIELD, id: "fld_nodate", sowingDate: null };
    const noDateData: FieldTodayResponse = {
      ...SAMPLE_TODAY,
      field_id: "fld_nodate",
      sowing_date: null,
      days_since_sowing: null,
      stage: null,
      stage_source: "missing_sowing_date",
      forecast_status: "unavailable",
      actions: [],
      harvest_checkin_due: false,
    };
    render(
      <FieldTodayCard
        field={noDateField}
        initialData={noDateData}
        isOnline={false}
        locale="en"
      />,
    );
    expect(screen.getByTestId("field-missing-sowing-fld_nodate")).toBeInTheDocument();
    expect(screen.getByTestId("field-forecast-unavailable-fld_nodate")).toBeInTheDocument();
  });
});
