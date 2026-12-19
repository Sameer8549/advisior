import { useEffect, useState } from "react";
import { fetchFieldToday, speakText, updateFieldStage } from "../api/client";
import {
  enqueueAndSyncActionState,
  flushFieldActionQueue,
  getLocalActionStates,
  type FieldActionStatus,
} from "../api/fieldActionQueue";
import type { FieldTodayResponse } from "../api/types";
import type { GrowthStageId } from "./plants/types";

type GrowthStageName = GrowthStageId;
import type { SavedField } from "../engine/advisor";
import { GROWTH_STAGE_ORDER, normalizeCropId } from "../engine/growthStages";
import { I18N_COPY, type Locale } from "../i18n";
import { Icon } from "./Icons";
import { CropPlant } from "./plants/CropPlant";
import { ProvenanceChip } from "./ProvenanceChip";

function formatDataPointsSummary(dp: Record<string, number | string | null | undefined>): string {
  const parts: string[] = [];
  if (dp.rain_mm != null) parts.push(`${dp.rain_mm} mm`);
  if (dp.temp_max_c != null) parts.push(`${dp.temp_max_c}°C`);
  if (dp.temp_min_c != null) parts.push(`${dp.temp_min_c}°C`);
  if (dp.wind_max_kmh != null) parts.push(`${dp.wind_max_kmh} km/h`);
  if (dp.soil_moisture_0_1 != null) parts.push(`SM ${dp.soil_moisture_0_1}`);
  if (dp.et0_mm != null) parts.push(`ET0 ${dp.et0_mm}`);
  return parts.join(" · ");
}

export function FieldTodayCard({
  field,
  locale,
  isOnline,
  onFieldUpdate,
  onOpenCheckIn,
  initialData,
}: {
  field: SavedField;
  locale: Locale;
  isOnline: boolean;
  onFieldUpdate?: (fieldId: string | number, patch: Partial<SavedField>) => void;
  onOpenCheckIn?: (field: SavedField) => void;
  initialData?: FieldTodayResponse | null;
}) {
  const t = I18N_COPY[locale];
  const tft = t.ux.fieldToday;
  const fieldIdStr = String(field.id);
  const isLocalOnly = fieldIdStr.startsWith("local_");

  const [data, setData] = useState<FieldTodayResponse | null>(initialData ?? null);
  const [loading, setLoading] = useState(!initialData && isOnline && !isLocalOnly);
  const [hiddenKeys, setHiddenKeys] = useState<Set<string>>(() =>
    getLocalActionStates(fieldIdStr),
  );
  const [editingStage, setEditingStage] = useState(false);
  const [sowingInput, setSowingInput] = useState(field.sowingDate || "");
  const [queuedNotice, setQueuedNotice] = useState(false);
  const [speaking, setSpeaking] = useState(false);

  useEffect(() => {
    setHiddenKeys(getLocalActionStates(fieldIdStr));
  }, [fieldIdStr]);

  useEffect(() => {
    if (initialData !== undefined) {
      setData(initialData);
      setLoading(false);
      return;
    }
    if (!isOnline || isLocalOnly) {
      setLoading(false);
      return;
    }
    const ac = new AbortController();
    setLoading(true);
    void flushFieldActionQueue()
      .catch(() => 0)
      .then(() => fetchFieldToday(fieldIdStr, locale, ac.signal))
      .then((res) => {
        if (!ac.signal.aborted) {
          setData(res);
          setLoading(false);
        }
      })
      .catch(() => {
        if (!ac.signal.aborted) setLoading(false);
      });
    return () => ac.abort();
  }, [fieldIdStr, locale, isOnline, isLocalOnly, field.sowingDate, field.stageOverride, initialData]);

  const cropId = normalizeCropId(data?.crop_id || field.cropId || "ragi");
  const resolvedStage: GrowthStageName | null =
    data?.stage ?? field.stageOverride ?? null;
  const resolvedSowing = data?.sowing_date ?? field.sowingDate ?? null;
  const daysSince = data?.days_since_sowing ?? null;
  const stageSource = data?.stage_source ?? (resolvedStage ? "farmer_override" : "missing_sowing_date");

  const visibleActions = (data?.actions ?? []).filter((a) => !hiddenKeys.has(a.key)).slice(0, 3);

  const handleActionState = async (actionKey: string, status: FieldActionStatus) => {
    setHiddenKeys((prev) => {
      const next = new Set(prev);
      next.add(actionKey);
      return next;
    });
    const res = await enqueueAndSyncActionState(fieldIdStr, actionKey, status, { isOnline });
    if (!res.synced) {
      setQueuedNotice(true);
    }
  };

  const handleSaveSowingDate = async () => {
    const trimmed = sowingInput.trim();
    if (!trimmed) return;
    onFieldUpdate?.(field.id, { sowingDate: trimmed });
    if (isOnline && !isLocalOnly) {
      try {
        await updateFieldStage(fieldIdStr, { sowing_date: trimmed });
        const refreshed = await fetchFieldToday(fieldIdStr, locale);
        setData(refreshed);
      } catch {
        // Keep local update optimistically.
      }
    }
  };

  const handleStageOverride = async (stage: GrowthStageName | null) => {
    setEditingStage(false);
    onFieldUpdate?.(field.id, { stageOverride: stage });
    if (isOnline && !isLocalOnly) {
      try {
        await updateFieldStage(fieldIdStr, { stage_override: stage });
        const refreshed = await fetchFieldToday(fieldIdStr, locale);
        setData(refreshed);
      } catch {
        // Keep optimistic local override.
      }
    } else if (data) {
      setData({
        ...data,
        stage,
        stage_override: stage,
        stage_source: stage ? "farmer_override" : "computed_from_sowing_date",
      });
    }
  };

  const readActionsAloud = () => {
    const text =
      visibleActions.length > 0
        ? `${field.name}. ${visibleActions.map((a) => `${a.title}. ${a.reason}`).join(" ")}`
        : `${field.name}. ${tft.allClear}`;
    setSpeaking(true);
    void speakText(text, locale, () => setSpeaking(false));
  };

  return (
    <article
      className="field-today-card"
      data-field-id={fieldIdStr}
      data-testid={`field-today-card-${fieldIdStr}`}
    >
      <header className="field-today-head">
        <div className="field-today-title">
          <span className="field-today-badge">{tft.title}</span>
          <strong>{field.name}</strong>
          <small>{field.result}</small>
        </div>
        <button
          aria-label={tft.readAloud}
          className={`field-today-listen ${speaking ? "is-speaking" : ""}`}
          data-testid={`field-today-listen-${fieldIdStr}`}
          onClick={readActionsAloud}
          type="button"
        >
          <Icon name="speaker" size={16} />
          <span>{speaking ? tft.reading : tft.readAloud}</span>
        </button>
      </header>

      {/* Growth stage timeline + botanical plant visual */}
      {resolvedSowing || resolvedStage ? (
        <div className="field-stage-box" data-testid={`field-stage-timeline-${fieldIdStr}`}>
          <div className="field-stage-plant">
            <CropPlant
              cropId={cropId}
              day={daysSince ?? 15}
              locale={locale}
              size="sm"
              stage={resolvedStage ?? "germination"}
            />
          </div>
          <div className="field-stage-meta">
            <div className="field-stage-top">
              <strong>
                {resolvedStage
                  ? tft.stageLabels[resolvedStage as keyof typeof tft.stageLabels] || resolvedStage
                  : "--"}
                {daysSince != null ? ` · ${tft.dayOf.replace("{day}", String(daysSince))}` : ""}
              </strong>
              <button
                className="stage-override-toggle"
                data-testid={`field-stage-edit-btn-${fieldIdStr}`}
                onClick={() => setEditingStage((v) => !v)}
                type="button"
              >
                {tft.changeStage}
              </button>
            </div>
            <small className="field-stage-source">
              {stageSource === "farmer_override" ? tft.farmerCorrected : tft.computedFromSowing}
              {data?.stage_verification === "TODO-VERIFY"
                ? ` · ${t.ux.sourcesSheet.expertReviewPending}`
                : ""}
            </small>
            <div className="stage-timeline-dots" role="list">
              {GROWTH_STAGE_ORDER.map((st) => {
                const isActive = st === resolvedStage;
                return (
                  <span
                    aria-current={isActive ? "step" : undefined}
                    className={`stage-step-pill ${isActive ? "is-active" : ""}`}
                    key={st}
                    role="listitem"
                  >
                    {tft.stageLabels[st as keyof typeof tft.stageLabels] || st}
                  </span>
                );
              })}
            </div>
            {editingStage && (
              <div className="stage-override-chips" data-testid={`field-stage-picker-${fieldIdStr}`}>
                {GROWTH_STAGE_ORDER.map((st) => (
                  <button
                    aria-pressed={resolvedStage === st}
                    className="voice-chip"
                    data-stage={st}
                    key={st}
                    onClick={() => void handleStageOverride(st)}
                    type="button"
                  >
                    {tft.stageLabels[st as keyof typeof tft.stageLabels] || st}
                  </button>
                ))}
                {field.stageOverride && (
                  <button
                    className="voice-chip"
                    onClick={() => void handleStageOverride(null)}
                    type="button"
                  >
                    {tft.clearOverride}
                  </button>
                )}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="field-missing-sowing" data-testid={`field-missing-sowing-${fieldIdStr}`}>
          <p>{tft.addSowingDatePrompt}</p>
          <div className="field-sowing-row">
            <input
              aria-label={tft.sowingDateLabel}
              className="add-field-input"
              onChange={(e) => setSowingInput(e.target.value)}
              type="date"
              value={sowingInput}
            />
            <button
              className="field-sowing-save-btn"
              disabled={!sowingInput}
              onClick={() => void handleSaveSowingDate()}
              type="button"
            >
              {tft.saveDate}
            </button>
          </div>
        </div>
      )}

      {/* Actions (max 3, deterministic weather-only) */}
      {loading ? (
        <p className="field-today-note">{t.weatherLoading}</p>
      ) : data?.forecast_status === "unavailable" ? (
        <p className="field-today-note" data-testid={`field-forecast-unavailable-${fieldIdStr}`}>
          {tft.forecastUnavailable}
        </p>
      ) : visibleActions.length > 0 ? (
        <ul className="field-today-actions" data-testid={`field-today-actions-${fieldIdStr}`}>
          {visibleActions.map((act) => {
            const dpText = formatDataPointsSummary(act.data_points ?? {});
            return (
              <li
                className={`field-action-item severity-${act.severity}`}
                data-action-key={act.key}
                key={act.key}
              >
                <div className="field-action-head">
                  <strong>{act.title}</strong>
                  {act.verification === "TODO-VERIFY" && (
                    <span className="income-review-pill">
                      {t.ux.sourcesSheet.expertReviewPending}
                    </span>
                  )}
                </div>
                <p>{act.reason}</p>
                {dpText && <small className="field-action-data">{dpText}</small>}
                <div className="field-action-controls">
                  <button
                    data-testid={`action-done-${act.key}`}
                    onClick={() => void handleActionState(act.key, "done")}
                    type="button"
                  >
                    {tft.done}
                  </button>
                  <button
                    data-testid={`action-snooze-${act.key}`}
                    onClick={() => void handleActionState(act.key, "snoozed")}
                    type="button"
                  >
                    {tft.snooze}
                  </button>
                  <button
                    data-testid={`action-dismiss-${act.key}`}
                    onClick={() => void handleActionState(act.key, "dismissed")}
                    type="button"
                  >
                    {tft.notRelevant}
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="field-today-note" data-testid={`field-today-clear-${fieldIdStr}`}>
          {tft.allClear}
        </p>
      )}

      {queuedNotice && (
        <p className="field-today-queued" data-testid={`field-today-queued-${fieldIdStr}`}>
          {tft.offlineQueued}
        </p>
      )}

      {data?.harvest_checkin_due && onOpenCheckIn && (
        <div className="field-harvest-prompt" data-testid={`field-harvest-checkin-${fieldIdStr}`}>
          <div>
            <strong>{tft.harvestCheckInTitle}</strong>
            <small>{tft.harvestCheckInBody}</small>
          </div>
          <button onClick={() => onOpenCheckIn(field)} type="button">
            {tft.openCheckIn}
          </button>
        </div>
      )}

      {data && (
        <ProvenanceChip
          cacheAgeSeconds={data.forecast_cache_age_seconds}
          cached={data.forecast_cached}
          compact
          fetchedAt={data.forecast_fetched_at || undefined}
          locale={locale}
          source="Open-Meteo 7-day forecast"
          unavailable={data.forecast_status === "unavailable"}
        />
      )}
    </article>
  );
}
