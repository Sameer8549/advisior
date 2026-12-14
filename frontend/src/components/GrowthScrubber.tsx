import { useId } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import {
  getCalendarMonthForDay,
  getCropGrowthMeta,
  getLocalizedStageLabel,
  getStageForDay,
} from "../engine/growthStages";
import type { CropId } from "./plants/types";

export function GrowthScrubber({
  cropId,
  day,
  seasonKey = "kharif",
  locale,
  onChangeDay,
}: {
  cropId: CropId;
  day: number;
  seasonKey?: string;
  locale: Locale;
  onChangeDay: (nextDay: number) => void;
}) {
  const inputId = useId();
  const t = I18N_COPY[locale];
  const meta = getCropGrowthMeta(cropId);
  const info = getStageForDay(cropId, day);
  const cal = getCalendarMonthForDay(cropId, info.day, seasonKey, locale);
  const activeStageLabel = getLocalizedStageLabel(cropId, info.stage, locale);
  const dayReadout = t.growthDayReadout
    .replace("{day}", String(info.day))
    .replace("{max}", String(info.maxDay));

  return (
    <section aria-label={t.growthScrubberLabel} className="growth-scrubber">
      <div className="growth-scrubber-head">
        <div className="growth-scrubber-stage">
          <strong>{activeStageLabel}</strong>
          <small>{dayReadout}</small>
        </div>
        <span className="growth-month-pill" data-testid="growth-month-pill">
          {cal.monthLabel}
        </span>
      </div>

      <div className="growth-slider-wrap">
        <label className="sr-only" htmlFor={inputId}>
          {t.growthScrubberLabel}
        </label>
        <input
          aria-valuetext={`${activeStageLabel}, ${dayReadout}, ${cal.monthLabel}`}
          className="growth-range-input"
          id={inputId}
          max={info.maxDay}
          min={1}
          onChange={(ev) => onChangeDay(Number(ev.target.value))}
          type="range"
          value={info.day}
        />
      </div>

      <div className="growth-stage-pills" role="group" aria-label={t.growthScrubberLabel}>
        {meta.stages.map((span) => {
          const isCurrent = span.id === info.stage;
          const label = getLocalizedStageLabel(cropId, span.id, locale);
          const midDay = Math.round((span.start_day + span.end_day) / 2);
          return (
            <button
              aria-pressed={isCurrent}
              className={`growth-stage-pill ${isCurrent ? "is-active" : ""}`}
              key={span.id}
              onClick={() => onChangeDay(midDay)}
              type="button"
            >
              <span>{label}</span>
              <small>
                {span.start_day}–{span.end_day}d
              </small>
            </button>
          );
        })}
      </div>
    </section>
  );
}
