import { useEffect, useRef, useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import { submitFeedback, uploadAudioForTranscript } from "../api/client";
import { type SavedField, getAnonymousId } from "../engine/advisor";
import { pickRecorderMimeType } from "../utils/audio";
import { Icon } from "../components/Icons";
import { InnerHeader, PrimaryButton } from "../components/Chrome";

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

export function MyFieldsScreen({
  locale,
  fields,
  onBack,
  onAdd,
  onCheckIn,
  onOpenPlanner,
}: {
  locale: Locale;
  fields: SavedField[];
  onBack: () => void;
  onAdd: () => void;
  onCheckIn: (field: SavedField) => void;
  onOpenPlanner: (cropId: string, season?: string) => void;
}) {
  const t = I18N_COPY[locale];
  return (
    <section className="my-fields-screen screen">
      <InnerHeader
        action={
          fields.length ? (
            <button aria-label={t.addField} className="header-add" onClick={onAdd} type="button">
              +
            </button>
          ) : undefined
        }
        backLabel={t.back}
        onBack={onBack}
        title={t.myFields}
      />
      {fields.length === 0 ? (
        <EmptyFields locale={locale} onAdd={onAdd} />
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
                {field.checkIn && (
                  <div className="check-in-saved">
                    <Icon name="check" size={17} /> {t.lastCheckIn}: {field.checkIn.answer}
                  </div>
                )}
                <button
                  onClick={() => onOpenPlanner(field.cropId || "ragi", field.season)}
                  type="button"
                >
                  {t.plannerTitle} <Icon name="calendar" size={19} />
                </button>
                <button onClick={() => onCheckIn(field)} type="button">
                  {t.seasonCheckIn} <Icon name="chevron" size={19} />
                </button>
              </article>
            ))}
          </div>
        </div>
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
        <p>{t.checkInSaved}</p>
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
          onClick={() => {
            const selectedChoice = choices.find((c) => c.label === answer);
            const rating =
              selectedChoice?.key === "great" ? 5 : selectedChoice?.key === "okay" ? 3 : 1;
            void submitFeedback({
              anonymous_id: getAnonymousId(),
              rating,
              helpful: selectedChoice?.key !== "bad",
              crop_id: field.cropId || null,
              lang: locale,
              category: "recommendation",
            }).catch(() => undefined);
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
