import { useEffect, useMemo, useRef, useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import { fetchRecommend, submitFeedback, uploadAudioForTranscript } from "../api/client";
import type { RainLevel, Season, SoilTest, SoilType, WaterSource } from "../api/types";
import {
  type Answers,
  RAIN_UI_TO_ENUM,
  SEASON_UI_TO_ENUM,
  SOIL_UI_TO_ENUM,
  type SavedField,
  type SoilCardValues,
  WATER_UI_TO_ENUM,
  getAnonymousId,
} from "../engine/advisor";
import { recommendCropsOffline } from "../engine/offlineRecommend";
import { pickRecorderMimeType } from "../utils/audio";
import { BottomSheet } from "../components/BottomSheet";
import { Icon } from "../components/Icons";
import { InnerHeader, PrimaryButton } from "../components/Chrome";
import { ProvenanceChip } from "../components/ProvenanceChip";
import { useFeatureFlags } from "../api/useFeatureFlags";
import { SatelliteNdviSheet } from "../components/map/SatelliteNdviSheet";

function EmptyFields({ locale, onAdd }: { locale: Locale; onAdd: () => void }) {
  const t = I18N_COPY[locale];
  return (
    <div className="fields-empty">
      <div className="empty-field-art">
        <span className="empty-sun" />
        <Icon name="sprout" size={84} />
        <i />
        <i />
        <i />
      </div>
      <h1>{t.myFieldsEmptyTitle}</h1>
      <p>{t.myFieldsEmptyHint}</p>
      <PrimaryButton onClick={onAdd}>{t.addFirstField}</PrimaryButton>
    </div>
  );
}

function AddFieldSheet({
  locale,
  defaultAnswers,
  soilCard,
  soilTest,
  offlineMode,
  onClose,
  onSave,
}: {
  locale: Locale;
  defaultAnswers: Answers;
  soilCard: SoilCardValues | null;
  soilTest?: SoilTest | null;
  offlineMode: boolean;
  onClose: () => void;
  onSave: (draft: {
    name: string;
    answers: Answers;
    cropId: string;
    cropLabel: string;
    cropTone: string;
    sowingDate?: string | null;
    soilTest?: SoilTest | null;
  }) => Promise<void> | void;
}) {
  const t = I18N_COPY[locale];
  const [name, setName] = useState("");
  const [sowingDate, setSowingDate] = useState("");
  const [soil, setSoil] = useState(
    defaultAnswers.soil || t.options.soil[0]?.value || "Black / Regur",
  );
  const [season, setSeason] = useState(
    defaultAnswers.season || t.options.season[0]?.value || "Kharif",
  );
  const [rain, setRain] = useState(defaultAnswers.rain || t.options.rain[1]?.value || "Medium");
  const [water, setWater] = useState(
    defaultAnswers.water || t.options.water[0]?.value || "Rainfed only",
  );
  const [saving, setSaving] = useState(false);

  const soilEnum = (SOIL_UI_TO_ENUM[soil] || "black") as SoilType;
  const seasonEnum = (SEASON_UI_TO_ENUM[season] || "kharif") as Season;
  const rainEnum = (RAIN_UI_TO_ENUM[rain] || "medium") as RainLevel;
  const waterEnum = (WATER_UI_TO_ENUM[water] || "rainfed") as WaterSource;

  const offlinePreview = useMemo(
    () =>
      recommendCropsOffline({
        soil: soilEnum,
        season: seasonEnum,
        rain: rainEnum,
        water: waterEnum,
        locale,
        ...(soilCard ? { soil_card: soilCard } : {}),
        ...(soilTest ? { soil_test: soilTest } : {}),
      }),
    [soilEnum, seasonEnum, rainEnum, waterEnum, locale, soilCard, soilTest],
  );
  const [livePreview, setLivePreview] = useState(offlinePreview);
  const [usingLiveApi, setUsingLiveApi] = useState(false);

  useEffect(() => {
    setLivePreview(offlinePreview);
    if (offlineMode) {
      setUsingLiveApi(false);
      return;
    }
    const ac = new AbortController();
    fetchRecommend(
      {
        soil: soilEnum,
        season: seasonEnum,
        rain: rainEnum,
        water: waterEnum,
        locale,
        ...(soilCard ? { soil_card: soilCard } : {}),
        ...(soilTest ? { soil_test: soilTest } : {}),
      },
      ac.signal,
    )
      .then((res) => {
        if (!ac.signal.aborted && res.recommendations.length > 0) {
          setLivePreview(res);
          setUsingLiveApi(true);
        }
      })
      .catch(() => {
        if (!ac.signal.aborted) setUsingLiveApi(false);
      });
    return () => ac.abort();
  }, [
    offlinePreview,
    offlineMode,
    soilEnum,
    seasonEnum,
    rainEnum,
    waterEnum,
    locale,
    soilCard,
    soilTest,
  ]);

  const topCrop = livePreview.recommendations[0];
  const topCropDisplay = topCrop ? topCrop.local[locale] || topCrop.name : "Ragi";
  const topCropId = topCrop ? topCrop.name.toLowerCase() : "ragi";

  const handleSubmit = async (ev?: React.FormEvent) => {
    ev?.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return;
    setSaving(true);
    try {
      await onSave({
        name: trimmed,
        answers: { soil, season, rain, water },
        cropId: topCropId,
        cropLabel: topCropDisplay,
        cropTone: `soil-${soilEnum}`,
        sowingDate: sowingDate.trim() || null,
        soilTest: soilTest ?? null,
      });
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return (
    <BottomSheet
      icon="field"
      locale={locale}
      onClose={onClose}
      sheetClass="info-sheet-scroll"
      title={t.addFieldSheetTitle}
    >
      <form className="add-field-form" onSubmit={handleSubmit}>
        <label className="add-field-label">
          <span>{t.fieldNameLabel}</span>
          <input
            className="add-field-input"
            onChange={(e) => setName(e.target.value)}
            placeholder={t.fieldNamePlaceholder}
            required
            type="text"
            value={name}
          />
        </label>

        <label className="add-field-label">
          <span>{t.ux.fieldToday.sowingDateLabel}</span>
          <input
            className="add-field-input"
            onChange={(e) => setSowingDate(e.target.value)}
            type="date"
            value={sowingDate}
          />
        </label>

        <div className="add-field-label">
          <span>{t.soilLabel}</span>
          <div className="chip-row">
            {t.options.soil.map((opt) => (
              <button
                aria-pressed={soil === opt.value}
                className="filter-chip"
                key={opt.value}
                onClick={() => setSoil(opt.value)}
                type="button"
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        <div className="add-field-label">
          <span>{t.seasonLabel}</span>
          <div className="chip-row">
            {t.options.season.map((opt) => (
              <button
                aria-pressed={season === opt.value}
                className="filter-chip"
                key={opt.value}
                onClick={() => setSeason(opt.value)}
                type="button"
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        <div className="add-field-label">
          <span>{t.rainfallLabel}</span>
          <div className="chip-row">
            {t.options.rain.map((opt) => (
              <button
                aria-pressed={rain === opt.value}
                className="filter-chip"
                key={opt.value}
                onClick={() => setRain(opt.value)}
                type="button"
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        <div className="add-field-label">
          <span>{t.waterLabel}</span>
          <div className="chip-row">
            {t.options.water.map((opt) => (
              <button
                aria-pressed={water === opt.value}
                className="filter-chip"
                key={opt.value}
                onClick={() => setWater(opt.value)}
                type="button"
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {topCrop && (
          <div className="add-field-preview">
            <small>{t.addFieldPreviewLabel}</small>
            <strong>
              {topCropDisplay} — {topCrop.fit} ({topCrop.score}/5)
            </strong>
            <ProvenanceChip
              compact
              fetchedAt={new Date().toISOString()}
              locale={locale}
              offlineResult={!usingLiveApi}
              source={usingLiveApi ? "Crop Advisor API" : "crops.json"}
            />
          </div>
        )}

        <PrimaryButton
          disabled={!name.trim() || saving}
          icon="check"
          onClick={() => void handleSubmit()}
        >
          {saving ? t.working : t.addFieldSaveBtn}
        </PrimaryButton>
      </form>
    </BottomSheet>
  );
}

export function MyFieldsScreen({
  locale,
  fields,
  defaultAnswers,
  soilCard,
  soilTest,
  offlineMode = false,
  onBack,
  onCreateField,
  onCheckIn,
  onOpenPlanner,
}: {
  locale: Locale;
  fields: SavedField[];
  defaultAnswers: Answers;
  soilCard: SoilCardValues | null;
  soilTest?: SoilTest | null;
  offlineMode?: boolean;
  onBack: () => void;
  onCreateField: (draft: {
    name: string;
    answers: Answers;
    cropId: string;
    cropLabel: string;
    cropTone: string;
    sowingDate?: string | null;
    soilTest?: SoilTest | null;
  }) => Promise<void> | void;
  onCheckIn: (field: SavedField) => void;
  onOpenPlanner: (cropId: string, season?: string) => void;
}) {
  const t = I18N_COPY[locale];
  const { isEnabled } = useFeatureFlags();
  const ndviEnabled = isEnabled("satellite_ndvi_plot");
  const [addOpen, setAddOpen] = useState(false);
  const [ndviField, setNdviField] = useState<SavedField | null>(null);

  return (
    <section className="my-fields-screen screen">
      <InnerHeader
        action={
          fields.length ? (
            <button
              aria-label={t.addField}
              className="header-add"
              onClick={() => setAddOpen(true)}
              type="button"
            >
              +
            </button>
          ) : undefined
        }
        backLabel={t.back}
        onBack={onBack}
        title={t.myFields}
      />
      {fields.length === 0 ? (
        <EmptyFields locale={locale} onAdd={() => setAddOpen(true)} />
      ) : (
        <div className="fields-content">
          <div className="fields-heading">
            <h1>{t.savedOnPhone}</h1>
            <p>{t.neverLeaveDevice}</p>
          </div>
          <div className="field-card-list">
            {fields.map((field) => (
              <article className={`saved-field-card ${field.tone}`} key={field.id}>
                <div className="saved-field-top">
                  <span>
                    <Icon name="field" size={27} />
                  </span>
                  <small>{field.soil}</small>
                </div>
                <h2>{field.name}</h2>
                <div className="field-last-result">
                  <span>{t.lastResult}</span>
                  <strong>{field.result}</strong>
                  <small>{field.date}</small>
                </div>
                {field.soilTest && (
                  <div className="check-in-saved field-soil-test-badge">
                    <Icon name="sprout" size={16} /> {t.soilTestAddedChip}
                    {field.soilTest.ph != null ? ` · pH ${field.soilTest.ph}` : ""}
                  </div>
                )}
                {field.checkIn && (
                  <div className="check-in-saved">
                    <Icon name="check" size={17} /> {t.lastCheckIn}: {field.checkIn.answer}
                  </div>
                )}
                {field.pastSeasons && field.pastSeasons.length > 0 && (
                  <div className="field-past-seasons" data-testid={`field-past-seasons-${field.id}`}>
                    <small>{t.ux.fieldToday.pastSeasonsTitle}</small>
                    <ul>
                      {field.pastSeasons.slice(0, 3).map((ps) => (
                        <li key={ps.id}>
                          {ps.cropId} · {ps.season} · {ps.outcomeRating}
                          {ps.harvestDate ? ` (${ps.harvestDate})` : ""}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                <button
                  onClick={() => onOpenPlanner(field.cropId || "ragi", field.season)}
                  type="button"
                >
                  {t.plannerTitle} <Icon name="calendar" size={19} />
                </button>
                {ndviEnabled && (
                  <button
                    data-testid={`open-ndvi-${field.id}`}
                    onClick={() => setNdviField(field)}
                    type="button"
                  >
                    {t.ux.satelliteNdvi.openButton} <Icon name="field" size={19} />
                  </button>
                )}
                <button onClick={() => onCheckIn(field)} type="button">
                  {t.seasonCheckIn} <Icon name="chevron" size={19} />
                </button>
              </article>
            ))}
          </div>
        </div>
      )}
      {addOpen && (
        <AddFieldSheet
          defaultAnswers={defaultAnswers}
          locale={locale}
          offlineMode={offlineMode}
          onClose={() => setAddOpen(false)}
          onSave={onCreateField}
          soilCard={soilCard}
          soilTest={soilTest}
        />
      )}
      {ndviField && (
        <SatelliteNdviSheet
          field={ndviField}
          locale={locale}
          onClose={() => setNdviField(null)}
        />
      )}
    </section>
  );
}

export function SeasonCheckInScreen({
  locale,
  field,
  onBack,
  onSubmit,
  onSaved,
}: {
  locale: Locale;
  field: SavedField;
  onBack: () => void;
  onSubmit: (answer: string, note: string) => void;
  onSaved: () => void;
}) {
  const t = I18N_COPY[locale];
  const [answer, setAnswer] = useState("");
  const [recording, setRecording] = useState(false);
  const [note, setNote] = useState("");
  const [thanks, setThanks] = useState(false);
  const [feedbackNotStored, setFeedbackNotStored] = useState(false);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    };
  }, []);

  const choiceStyles: Record<string, { face: string; tone: string }> = {
    great: { face: "smile", tone: "lime" },
    okay: { face: "flat", tone: "marigold" },
    bad: { face: "sad", tone: "chilli" },
  };
  const choices = t.checkInChoices.map((c) => ({
    ...c,
    face: choiceStyles[c.key]?.face ?? "smile",
    tone: choiceStyles[c.key]?.tone ?? "lime",
  }));

  const record = async () => {
    if (recording) return;
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = pickRecorderMimeType();
      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);
      const chunks: BlobPart[] = [];
      const started = Date.now();
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunks.push(ev.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        setRecording(false);
        const blob = new Blob(chunks, { type: mimeType || "audio/webm" });
        const dur = (Date.now() - started) / 1000;
        const trRes = await uploadAudioForTranscript(blob, locale, dur).catch(() => null);
        if (trRes?.transcript) {
          setNote(trRes.transcript);
        }
      };
      setRecording(true);
      recorder.start();
      timerRef.current = window.setTimeout(() => {
        if (recorder.state !== "inactive") recorder.stop();
      }, 6000);
    } catch {
      setRecording(false);
    }
  };

  if (thanks) {
    return (
      <section className="thanks-screen screen">
        <div className="thanks-sprout">
          <Icon name="sprout" size={86} />
        </div>
        <h1>{t.thankYou}</h1>
        <p>
          {feedbackNotStored
            ? t.ux.pilotFeedbackNotStored
            : t.checkInSaved}
        </p>
        <PrimaryButton onClick={onSaved}>{t.backToFields}</PrimaryButton>
      </section>
    );
  }

  return (
    <section className="check-in-screen screen">
      <InnerHeader backLabel={t.back} onBack={onBack} title={field.name} />
      <div className="check-in-copy">
        <span>{t.seasonCheckIn}</span>
        <h1>{t.checkInQuestion}</h1>
        <p>
          {field.result} · {field.date}
        </p>
      </div>
      <div className="feeling-grid">
        {choices.map((choice) => (
          <button
            aria-pressed={answer === choice.label}
            className={`${choice.tone} ${answer === choice.label ? "is-selected" : ""}`}
            key={choice.key}
            onClick={() => setAnswer(choice.label)}
            type="button"
          >
            <span className={`folk-face face-${choice.face}`}>
              <i />
              <i />
              <b />
            </span>
            <strong>{choice.label}</strong>
            <small>{choice.detail}</small>
            {answer === choice.label && (
              <em>
                <Icon name="check" size={16} />
              </em>
            )}
          </button>
        ))}
      </div>
      <div className="voice-note">
        <div>
          <strong>{t.addVoiceNote}</strong>
          <small>{t.voiceNoteOptional}</small>
        </div>
        <button className={recording ? "is-recording" : ""} onClick={record} type="button">
          <Icon name="mic" />
          {recording ? t.listening : t.record}
        </button>
        <input
          aria-label={t.addVoiceNote}
          className="ask-text-input"
          onChange={(e) => setNote(e.target.value)}
          placeholder={t.optionalNotePlaceholder}
          type="text"
          value={note}
        />
      </div>
      <div className="check-in-action">
        <PrimaryButton
          disabled={!answer}
          onClick={async () => {
            const selectedChoice = choices.find((c) => c.label === answer);
            const rating =
              selectedChoice?.key === "great" ? 5 : selectedChoice?.key === "okay" ? 3 : 1;
            const res = await submitFeedback({
              anonymous_id: getAnonymousId(),
              rating,
              helpful: selectedChoice?.key !== "bad",
              crop_id: field.cropId || null,
              lang: locale,
              category: "recommendation",
            }).catch(() => null);
            if (res && res.stored === false) {
              // Pilot mode without verified persistent store: never claim stored, do not retry/queue
              setFeedbackNotStored(true);
            } else {
              setFeedbackNotStored(false);
            }
            onSubmit(answer, note);
            setThanks(true);
          }}
        >
          {t.save}
        </PrimaryButton>
      </div>
    </section>
  );
}
