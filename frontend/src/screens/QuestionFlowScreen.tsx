import { useEffect, useRef, useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import { speakText, understandVoiceTranscript, uploadAudioForTranscript } from "../api/client";
import { type Answers, ENUM_TO_UI, type IconName, type VoiceState } from "../engine/advisor";
import {
  MAX_AUDIO_BYTES,
  MAX_AUDIO_SECONDS,
  convertBlobTo16kMonoWav,
  pickRecorderMimeType,
} from "../utils/audio";
import { Icon } from "../components/Icons";
import { PrimaryButton } from "../components/Chrome";
import { SoilTestSheet } from "../components/FieldSheets";

const OPTION_TONES: Record<keyof Answers, Record<string, string>> = {
  soil: {
    "Black / Regur": "soil-black",
    Red: "soil-red",
    Alluvial: "soil-alluvial",
    Sandy: "soil-sandy",
    Laterite: "soil-laterite",
    Clay: "soil-clay",
  },
  season: {
    Kharif: "indigo",
    Rabi: "marigold",
    Zaid: "bougainvillea",
  },
  rain: {
    Low: "soil-sandy",
    Medium: "cyan",
    High: "indigo",
  },
  water: {
    "Rainfed only": "indigo",
    Borewell: "cyan",
    Canal: "cyan",
    "Tank or pond": "cyan",
    "Drip or sprinkler": "paddy",
  },
};

function ProgressFurrow({ step, locale }: { step: number; locale: Locale }) {
  const t = I18N_COPY[locale];
  return (
    <div className="question-progress">
      <div className="progress-label">
        <strong>{t.questionCounter.replace("{step}", String(step + 1))}</strong>
        <span>{Math.round(((step + 1) / 4) * 100)}%</span>
      </div>
      <div className="progress-furrow">
        {[0, 1, 2, 3].map((item) => (
          <span className={item <= step ? "is-grown" : ""} key={item}>
            <Icon name="sprout" size={18} />
          </span>
        ))}
      </div>
    </div>
  );
}

function FieldArt({ step, answer }: { step: number; answer: string }) {
  return (
    <div className={`question-art art-${step} answer-${answer.toLowerCase().replace(/ /g, "-")}`}>
      {step === 0 && (
        <div className="soil-pour">
          {Array.from({ length: 18 }).map((_, index) => (
            <i key={index} />
          ))}
        </div>
      )}
      {step === 1 && (
        <>
          <span className="season-sun">
            <Icon name={answer === "Kharif" ? "cloud" : "sun"} size={62} />
          </span>
          {answer === "Kharif" && <div className="sky-rain" />}
        </>
      )}
      {step === 2 && (
        <div className={`rainfall rain-${answer.toLowerCase()}`}>
          {Array.from({ length: answer === "High" ? 30 : answer === "Low" ? 8 : 18 }).map(
            (_, index) => (
              <i key={index} />
            ),
          )}
        </div>
      )}
      {step === 3 && (
        <div className="water-scene">
          <Icon name="water" size={74} />
          <span />
          <span />
          <span />
        </div>
      )}
      <div className="field-furrows">
        <span />
        <span />
        <span />
      </div>
    </div>
  );
}

type PendingVoiceConfirm = {
  slots: Partial<Answers>;
  included: Record<keyof Answers, boolean>;
  lowConfidence: boolean;
  needsConfirmation: boolean;
  notice?: string;
};

export function QuestionFlowScreen({
  locale,
  answers,
  setAnswers,
  startStep,
  onStepChange,
  onBack,
  onReview,
}: {
  locale: Locale;
  answers: Answers;
  setAnswers: (answers: Answers) => void;
  startStep: number;
  onStepChange?: (step: number) => void;
  onBack: () => void;
  onReview: () => void;
}) {
  const [step, setStep] = useState(startStep);
  useEffect(() => {
    setStep(startStep);
  }, [startStep]);
  const [voiceState, setVoiceState] = useState<VoiceState>("idle");
  const [speaking, setSpeaking] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [voiceNotice, setVoiceNotice] = useState("");
  const [pendingConfirm, setPendingConfirm] = useState<PendingVoiceConfirm | null>(null);
  const [soilHelp, setSoilHelp] = useState(false);
  const [morphKey, setMorphKey] = useState(0);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const recordTimerRef = useRef<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const t = I18N_COPY[locale];
  const keys: Array<keyof Answers> = ["soil", "season", "rain", "water"];
  const key = keys[step];
  const selected = answers[key];
  const currentOptions = t.options[key].map((opt) => ({
    ...opt,
    tone: OPTION_TONES[key][opt.value] ?? "indigo",
  }));

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
      if (recordTimerRef.current !== null) window.clearTimeout(recordTimerRef.current);
      if (recorderRef.current && recorderRef.current.state !== "inactive") {
        recorderRef.current.stop();
      }
    };
  }, []);

  const choose = (value: string) => {
    setAnswers({ ...answers, [key]: value });
    setMorphKey((current) => current + 1);
  };

  const startVoice = async () => {
    if (
      voiceState === "listening" &&
      recorderRef.current &&
      recorderRef.current.state !== "inactive"
    ) {
      recorderRef.current.stop();
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setVoiceState("denied");
      return;
    }
    setVoiceNotice("");
    setTranscript("");
    setPendingConfirm(null);

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setVoiceState("denied");
      return;
    }

    const mimeType = pickRecorderMimeType();
    const ext = mimeType.includes("mp4") ? "mp4" : mimeType.includes("aac") ? "aac" : "webm";
    const chunks: Blob[] = [];
    const startedAt = Date.now();
    const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
    recorderRef.current = recorder;
    setVoiceState("listening");

    recorder.ondataavailable = (ev) => {
      if (ev.data.size > 0) chunks.push(ev.data);
    };

    recorder.onstop = async () => {
      if (recordTimerRef.current !== null) {
        window.clearTimeout(recordTimerRef.current);
        recordTimerRef.current = null;
      }
      stream.getTracks().forEach((track) => track.stop());
      recorderRef.current = null;

      try {
        const durationSec = Math.min(MAX_AUDIO_SECONDS, (Date.now() - startedAt) / 1000);
        let blob = new Blob(chunks, { type: mimeType || "audio/webm" });
        if (blob.size > MAX_AUDIO_BYTES) {
          setVoiceNotice(t.voiceFallbackTiles);
          setVoiceState("idle");
          return;
        }
        let trRes = await uploadAudioForTranscript(blob, locale, durationSec, ext);
        if (trRes.format_rejected) {
          blob = await convertBlobTo16kMonoWav(blob);
          trRes = await uploadAudioForTranscript(blob, locale, durationSec, "wav");
        }
        if (!trRes.transcript || trRes.fallback === "tiles") {
          setVoiceNotice(t.voiceFallbackTiles);
          setVoiceState("idle");
          return;
        }

        setTranscript(trRes.transcript);
        abortRef.current?.abort();
        abortRef.current = new AbortController();
        const und = await understandVoiceTranscript(
          trRes.transcript,
          locale,
          abortRef.current.signal,
        );
        const slots: Partial<Answers> = {};
        if (und.soil && ENUM_TO_UI.soil[und.soil]) slots.soil = ENUM_TO_UI.soil[und.soil];
        if (und.season && ENUM_TO_UI.season[und.season])
          slots.season = ENUM_TO_UI.season[und.season];
        if (und.rain && ENUM_TO_UI.rain[und.rain]) slots.rain = ENUM_TO_UI.rain[und.rain];
        if (und.water && ENUM_TO_UI.water[und.water]) slots.water = ENUM_TO_UI.water[und.water];

        if (Object.keys(slots).length === 0) {
          setVoiceNotice(t.voiceLowConfidence);
        } else {
          const lowConf = Boolean(trRes.low_confidence);
          const needsConf = Boolean(und.needs_confirmation || lowConf);
          setPendingConfirm({
            slots,
            included: {
              soil: Boolean(slots.soil),
              season: Boolean(slots.season),
              rain: Boolean(slots.rain),
              water: Boolean(slots.water),
            },
            lowConfidence: lowConf,
            needsConfirmation: needsConf,
            notice: needsConf ? t.voiceLowConfidence : undefined,
          });
        }
      } catch {
        setVoiceNotice(t.voiceFallbackTiles);
      } finally {
        setVoiceState("idle");
      }
    };

    recorder.start();
    recordTimerRef.current = window.setTimeout(() => {
      if (recorder.state !== "inactive") {
        setVoiceNotice(t.voiceRecordingTooLong);
        recorder.stop();
      }
    }, MAX_AUDIO_SECONDS * 1000);
  };

  const applyConfirmedVoice = () => {
    if (!pendingConfirm) return;
    const updated = { ...answers };
    for (const k of keys) {
      if (pendingConfirm.included[k] && pendingConfirm.slots[k]) {
        updated[k] = pendingConfirm.slots[k] as string;
      }
    }
    setAnswers(updated);
    setPendingConfirm(null);
    setMorphKey((current) => current + 1);
  };

  const next = () => {
    if (step === 3) onReview();
    else {
      const nextStep = step + 1;
      setStep(nextStep);
      onStepChange?.(nextStep);
      setTranscript("");
      setVoiceNotice("");
      setPendingConfirm(null);
      setVoiceState("idle");
    }
  };

  const back = () => {
    if (step === 0) onBack();
    else {
      const prevStep = step - 1;
      setStep(prevStep);
      onStepChange?.(prevStep);
    }
  };

  const fieldTone =
    step === 0
      ? selected
          .toLowerCase()
          .replace(/[^a-z]+/g, "-")
          .replace(/^-|-$/g, "")
      : step === 1
        ? selected.toLowerCase()
        : step === 2
          ? selected.toLowerCase()
          : "water";

  const selectedLabel =
    currentOptions.find((opt) => opt.value === selected)?.label || selected || t.chooseBelow;

  return (
    <section className={`question-screen screen field-tone-${fieldTone}`}>
      <div className="question-field">
        <span className="field-reveal" key={morphKey} />
        <header className="question-topbar">
          <button aria-label={t.back} onClick={back} type="button">
            <Icon name="back" />
          </button>
          <div>
            <button
              aria-label={t.speak}
              className={speaking ? "is-speaking" : ""}
              onClick={() => {
                setSpeaking(true);
                void speakText(t.questions[step], locale, () => setSpeaking(false));
              }}
              type="button"
            >
              <Icon name="speaker" />
            </button>
            <button
              aria-label={t.voice}
              className={voiceState === "listening" ? "is-listening" : ""}
              onClick={() => void startVoice()}
              type="button"
            >
              <Icon name="mic" />
            </button>
          </div>
        </header>
        <div className="question-field-label">
          <span>{t.fieldLabels[key]}</span>
          <strong>{selectedLabel}</strong>
        </div>
        <FieldArt answer={selected || "none"} step={step} />
        {transcript && <div className="transcript-pill">“{transcript}”</div>}
        {voiceState === "listening" && <div className="listening-pill">{t.listening}</div>}
      </div>

      <div className="answer-sheet">
        <ProgressFurrow locale={locale} step={step} />
        <h1>{t.questions[step]}</h1>
        {step === 2 && <p className="forecast-note">{t.forecast}</p>}
        {step === 2 && !navigator.onLine && (
          <p className="offline-question-note">
            <Icon name="cloud" size={17} /> {t.offlineQuestionNote}
          </p>
        )}
        {voiceState === "denied" && (
          <div className="mic-denied">
            <Icon name="mic" size={18} />
            {t.denied}
          </div>
        )}
        {voiceNotice && !pendingConfirm && <div className="mic-denied">{voiceNotice}</div>}
        {pendingConfirm && (
          <div className="voice-confirm-card">
            <h3>{t.voiceConfirmTitle}</h3>
            <p>{pendingConfirm.notice || t.voiceConfirmHint}</p>
            <div className="voice-confirm-chips">
              {keys.map((k) => {
                const val = pendingConfirm.slots[k];
                if (!val) return null;
                const optLabel = t.options[k].find((o) => o.value === val)?.label || val;
                const pressed = pendingConfirm.included[k];
                return (
                  <button
                    aria-pressed={pressed}
                    className="voice-chip"
                    key={k}
                    onClick={() =>
                      setPendingConfirm({
                        ...pendingConfirm,
                        included: { ...pendingConfirm.included, [k]: !pressed },
                      })
                    }
                    type="button"
                  >
                    {t.fieldLabels[k]}: {optLabel}
                  </button>
                );
              })}
            </div>
            <PrimaryButton onClick={applyConfirmedVoice}>{t.voiceConfirmApply}</PrimaryButton>
          </div>
        )}
        <div className={`question-options options-${step}`}>
          {currentOptions.map((option) => (
            <button
              aria-pressed={selected === option.value}
              className={`question-option ${option.tone} ${selected === option.value ? "is-selected" : ""}`}
              key={option.value}
              onClick={() => choose(option.value)}
              type="button"
            >
              <span className="option-swatch">
                {step === 0 ? (
                  <i />
                ) : (
                  <Icon name={step === 3 ? "water" : step === 2 ? "rain" : "sprout"} size={24} />
                )}
              </span>
              <span>
                <strong>{option.label}</strong>
                <small>{option.detail}</small>
              </span>
              {selected === option.value && (
                <b>
                  <Icon name="check" size={16} />
                </b>
              )}
            </button>
          ))}
        </div>
        {step === 0 && (
          <button className="not-sure-button" onClick={() => setSoilHelp(true)} type="button">
            {t.notSureSoil} <Icon name="chevron" size={18} />
          </button>
        )}
        <div className="question-primary">
          <PrimaryButton
            disabled={!selected}
            extraClass={!selected ? "is-disabled" : ""}
            onClick={next}
          >
            {step === 3 ? t.review : t.continue}
          </PrimaryButton>
        </div>
      </div>
      {soilHelp && <SoilTestSheet locale={locale} onClose={() => setSoilHelp(false)} />}
    </section>
  );
}

export function AnswerReviewScreen({
  locale,
  answers,
  onBack,
  onEdit,
  onSubmit,
}: {
  locale: Locale;
  answers: Answers;
  onBack: () => void;
  onEdit: (step: number) => void;
  onSubmit: () => void;
}) {
  const t = I18N_COPY[locale];
  const labelFor = (k: keyof Answers, v: string) =>
    t.options[k].find((o) => o.value === v)?.label || v;
  const rows: Array<[string, string, string, IconName]> = [
    [t.soilLabel, labelFor("soil", answers.soil), "soil-red", "field"],
    [t.seasonLabel, labelFor("season", answers.season), "indigo", "sprout"],
    [t.rainfallLabel, labelFor("rain", answers.rain), "cyan", "rain"],
    [t.waterLabel, labelFor("water", answers.water), "paddy", "water"],
  ];
  return (
    <section className="answer-review-screen screen">
      <header className="review-header">
        <button aria-label={t.back} onClick={onBack} type="button">
          <Icon name="back" />
        </button>
        <span>{t.readyToMatch}</span>
      </header>
      <div className="review-copy">
        <h1>{t.checkYourField}</h1>
        <p>{t.tapAnswerToChange}</p>
      </div>
      <div className="answer-stack">
        {rows.map(([label, value, tone, icon], index) => (
          <button className={tone} key={label} onClick={() => onEdit(index)} type="button">
            <span>
              <Icon name={icon} size={27} />
            </span>
            <span>
              <small>{label}</small>
              <strong>{value}</strong>
            </span>
            <Icon name="edit" size={21} />
          </button>
        ))}
      </div>
      <div className="review-primary">
        <PrimaryButton onClick={onSubmit}>{t.showMyCrops}</PrimaryButton>
      </div>
    </section>
  );
}
