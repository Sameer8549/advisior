import { useEffect, useRef, useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import {
  type SoilEstimateResponse,
  fetchSoilEstimate,
  parseSoilCard,
  speakText,
  understandVoiceTranscript,
  uploadAudioForTranscript,
} from "../api/client";
import type { SoilTest } from "../api/types";
import {
  type Answers,
  ENUM_TO_UI,
  type FieldLocation,
  type IconName,
  type VoiceState,
} from "../engine/advisor";
import {
  MAX_AUDIO_BYTES,
  MAX_AUDIO_SECONDS,
  convertBlobTo16kMonoWav,
  pickRecorderMimeType,
} from "../utils/audio";
import { Icon } from "../components/Icons";
import { ActionLoading, PrimaryButton } from "../components/Chrome";
import { SoilTestSheet } from "../components/FieldSheets";
import { SoilTestEntrySheet } from "../components/SoilTestEntrySheet";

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
  location,
  startStep,
  soilTest,
  setSoilTest,
  cardRecommendations,
  setCardRecommendations,
  onStepChange,
  onBack,
  onReview,
}: {
  locale: Locale;
  answers: Answers;
  setAnswers: (answers: Answers) => void;
  location?: FieldLocation;
  startStep: number;
  soilTest?: SoilTest | null;
  setSoilTest?: (test: SoilTest | null) => void;
  cardRecommendations?: string[];
  setCardRecommendations?: (lines: string[]) => void;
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

  // ISRIC SoilGrids optional global-map auto-detect state (never auto-selects silently)
  const [soilEstimate, setSoilEstimate] = useState<SoilEstimateResponse | null>(null);
  const [soilEstimating, setSoilEstimating] = useState(false);
  const [soilEstimateUnavailable, setSoilEstimateUnavailable] = useState(false);

  // Soil test entry sheet & parsing state
  const [soilTestEntryOpen, setSoilTestEntryOpen] = useState(false);
  const [pendingScannedTest, setPendingScannedTest] = useState<SoilTest | null>(null);
  const [parsingCard, setParsingCard] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const recordTimerRef = useRef<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const t = I18N_COPY[locale];
  const keys: Array<keyof Answers> = ["soil", "season", "rain", "water"];
  const key = step >= 0 ? keys[step] : "soil";
  const selected = step >= 0 ? answers[key] : "";
  const currentOptions =
    step >= 0
      ? t.options[key].map((opt) => ({
          ...opt,
          tone: OPTION_TONES[key][opt.value] ?? "indigo",
        }))
      : [];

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

  const resolvedLocation: FieldLocation = location ?? {
    state: "Karnataka",
    district: "Bengaluru",
    lat: 12.9716,
    lon: 77.5946,
  };

  const runSoilAutoDetect = async () => {
    setSoilEstimating(true);
    setSoilEstimateUnavailable(false);
    try {
      const est = await fetchSoilEstimate(resolvedLocation.lat, resolvedLocation.lon);
      if (est.status !== "ok" || !est.suggested_soil) {
        setSoilEstimate(null);
        setSoilEstimateUnavailable(true);
      } else {
        setSoilEstimate(est);
      }
    } catch {
      setSoilEstimate(null);
      setSoilEstimateUnavailable(true);
    } finally {
      setSoilEstimating(false);
    }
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
    if (step === 0) {
      setStep(-1);
      onStepChange?.(-1);
    } else if (step === -1) {
      onBack();
    } else {
      const prevStep = step - 1;
      setStep(prevStep);
      onStepChange?.(prevStep);
    }
  };

  if (parsingCard) {
    return <ActionLoading label={t.readingCard || "Reading card…"} safeNote={t.loadingWorkSafe} />;
  }

  if (step === -1) {
    return (
      <section className="soil-test-step-screen screen">
        <header className="soil-test-step-header">
          <button aria-label={t.back} onClick={onBack} type="button">
            <Icon name="back" />
          </button>
        </header>
        <div className="soil-test-step-body">
          <div className="soil-test-step-title">
            <h1>{t.haveSoilTestQuestion}</h1>
            <p>{t.haveSoilTestSubtitle}</p>
          </div>

          {soilTest && (
            <div className="soil-test-status-chip">
              <button
                type="button"
                className="soil-test-chip-btn"
                onClick={() => {
                  setPendingScannedTest(soilTest);
                  setSoilTestEntryOpen(true);
                }}
              >
                <Icon name="check" size={16} />
                <span>{t.soilTestAddedChip}</span>
                <Icon name="edit" size={14} />
              </button>
              <button
                type="button"
                className="soil-test-chip-remove"
                aria-label={t.removeSoilTest}
                onClick={() => {
                  setSoilTest?.(null);
                  setCardRecommendations?.([]);
                }}
              >
                <Icon name="close" size={14} />
              </button>
            </div>
          )}

          <div className="soil-test-step-tiles">
            <button
              type="button"
              className="soil-test-tile tile-scan"
              onClick={() => fileInputRef.current?.click()}
            >
              <div className="tile-icon-badge">
                <Icon name="scan" size={28} />
              </div>
              <div className="tile-copy">
                <strong>{t.tileScanCard}</strong>
                <small>{t.tileScanCardDesc}</small>
              </div>
              <div className="tile-arrow">
                <Icon name="chevron" size={20} />
              </div>
            </button>

            <button
              type="button"
              className="soil-test-tile tile-enter"
              onClick={() => {
                setPendingScannedTest(soilTest || null);
                setSoilTestEntryOpen(true);
              }}
            >
              <div className="tile-icon-badge">
                <Icon name="edit" size={26} />
              </div>
              <div className="tile-copy">
                <strong>{t.tileEnterValues}</strong>
                <small>{t.tileEnterValuesDesc}</small>
              </div>
              <div className="tile-arrow">
                <Icon name="chevron" size={20} />
              </div>
            </button>

            <button
              type="button"
              className="soil-test-tile tile-skip"
              onClick={() => {
                setStep(0);
                onStepChange?.(0);
              }}
            >
              <div className="tile-icon-badge">
                <Icon name="chevron" size={24} />
              </div>
              <div className="tile-copy">
                <strong>{t.tileSkip}</strong>
                <small>{t.tileSkipDesc}</small>
              </div>
              <div className="tile-arrow">
                <Icon name="chevron" size={20} />
              </div>
            </button>
          </div>
        </div>

        <input
          ref={fileInputRef}
          type="file"
          accept="image/*,.pdf"
          style={{ display: "none" }}
          onChange={async (e) => {
            const file = e.target.files?.[0];
            if (!file) return;
            e.target.value = "";
            setParsingCard(true);
            try {
              const res = await parseSoilCard(file, locale);
              if (res.soil_type && ENUM_TO_UI.soil[res.soil_type]) {
                setAnswers({ ...answers, soil: ENUM_TO_UI.soil[res.soil_type] });
              }
              setCardRecommendations?.(res.card_recommendations ?? []);
              const parsed: SoilTest = {
                ph: res.ph ?? null,
                ec: res.ec ?? null,
                oc: res.organic_carbon ?? null,
                n: res.n ?? null,
                p: res.p ?? null,
                k: res.k ?? null,
                n_rating: null,
                p_rating: null,
                k_rating: null,
                micronutrients: null,
              };
              setPendingScannedTest(parsed);
              setSoilTestEntryOpen(true);
            } catch {
              setPendingScannedTest(soilTest || null);
              setSoilTestEntryOpen(true);
            } finally {
              setParsingCard(false);
            }
          }}
        />

        {soilTestEntryOpen && (
          <SoilTestEntrySheet
            cardRecommendations={cardRecommendations}
            locale={locale}
            initialValues={pendingScannedTest}
            onClose={() => setSoilTestEntryOpen(false)}
            onSave={(test) => {
              setSoilTest?.(test);
              setSoilTestEntryOpen(false);
              setStep(0);
              onStepChange?.(0);
            }}
            onRemove={() => {
              setSoilTest?.(null);
              setCardRecommendations?.([]);
              setSoilTestEntryOpen(false);
            }}
          />
        )}
      </section>
    );
  }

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
        {soilTest && (
          <div className="soil-test-status-chip">
            <button
              type="button"
              className="soil-test-chip-btn"
              onClick={() => {
                setPendingScannedTest(soilTest);
                setSoilTestEntryOpen(true);
              }}
            >
              <Icon name="check" size={16} />
              <span>{t.soilTestAddedChip}</span>
              <Icon name="edit" size={14} />
            </button>
            <button
              type="button"
              className="soil-test-chip-remove"
              aria-label={t.removeSoilTest}
              onClick={() => {
                setSoilTest?.(null);
              }}
            >
              <Icon name="close" size={14} />
            </button>
          </div>
        )}
        <h1>{t.questions[step]}</h1>
        {step === 0 && (
          <div className="soil-autodetect-wrap">
            <button
              className="soil-autodetect-btn"
              data-testid="auto-detect-soil-btn"
              disabled={soilEstimating}
              onClick={() => void runSoilAutoDetect()}
              type="button"
            >
              <Icon name="field" size={16} />
              <span>
                {soilEstimating ? t.ux.soilAutoDetect.loading : t.ux.soilAutoDetect.button}
              </span>
            </button>

            {soilEstimateUnavailable && (
              <p className="offline-question-note" data-testid="soil-estimate-unavailable">
                {t.ux.soilAutoDetect.unavailable}
              </p>
            )}

            {soilEstimate?.status === "ok" &&
              soilEstimate.suggested_soil &&
              (() => {
                const sad = t.ux.soilAutoDetect;
                const uiVal = ENUM_TO_UI.soil[soilEstimate.suggested_soil] ?? "Black / Regur";
                const soilLabel = t.options.soil.find((o) => o.value === uiVal)?.label ?? uiVal;
                const confLabel =
                  soilEstimate.confidence === "high"
                    ? sad.confidenceHigh
                    : soilEstimate.confidence === "medium"
                      ? sad.confidenceMedium
                      : sad.confidenceLow;
                const topDepth = soilEstimate.depths?.[0]?.properties;
                const phEst = topDepth?.phh2o;
                const alts = (soilEstimate.alternatives ?? []).filter(
                  (a) => a.soil !== soilEstimate.suggested_soil,
                );
                return (
                  <div
                    className="soil-estimate-card"
                    data-testid="soil-estimate-card"
                    role="region"
                    aria-label={sad.disclaimer}
                  >
                    <span className="soil-est-disclaimer">{sad.disclaimer}</span>
                    <div className="soil-est-header">
                      <strong>
                        {sad.suggestionLabel.replace("{district}", resolvedLocation.district)}:{" "}
                        {soilLabel}
                      </strong>
                      <span className="soil-est-conf">{confLabel}</span>
                    </div>
                    <div className="soil-est-meta">
                      {soilEstimate.texture_class && (
                        <span>
                          {sad.textureLabel}: <b>{soilEstimate.texture_class}</b>
                        </span>
                      )}
                      {phEst?.mean != null && (
                        <span>
                          pH <b>{phEst.mean.toFixed(1)}</b>{" "}
                          {phEst.q05 != null && phEst.q95 != null
                            ? `(${sad.uncertaintyLabel}: ${phEst.q05.toFixed(1)}–${phEst.q95.toFixed(1)})`
                            : ""}
                        </span>
                      )}
                      {soilEstimate.distance_km != null && (
                        <span>
                          {sad.distanceLabel.replace("{km}", String(soilEstimate.distance_km))}
                        </span>
                      )}
                    </div>
                    {soilEstimate.uncertainty_summary && (
                      <p className="soil-est-uncertainty">{soilEstimate.uncertainty_summary}</p>
                    )}
                    <div className="soil-est-actions">
                      <button
                        className="soil-est-confirm-btn"
                        data-testid="use-suggested-soil-btn"
                        onClick={() => {
                          choose(uiVal);
                          setSoilEstimate(null);
                        }}
                        type="button"
                      >
                        {sad.useButton.replace("{soil}", soilLabel)}
                      </button>
                      {alts.map((alt) => {
                        const altUi = ENUM_TO_UI.soil[alt.soil] ?? alt.soil;
                        const altLabel =
                          t.options.soil.find((o) => o.value === altUi)?.label ?? altUi;
                        return (
                          <button
                            className="soil-est-alt-btn"
                            data-alt-soil={alt.soil}
                            key={alt.soil}
                            onClick={() => {
                              choose(altUi);
                              setSoilEstimate(null);
                            }}
                            type="button"
                          >
                            {altLabel}
                          </button>
                        );
                      })}
                      <button
                        className="soil-est-dismiss-btn"
                        onClick={() => setSoilEstimate(null)}
                        type="button"
                      >
                        {sad.dismiss}
                      </button>
                    </div>
                  </div>
                );
              })()}
          </div>
        )}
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
      {soilTestEntryOpen && (
        <SoilTestEntrySheet
          cardRecommendations={cardRecommendations}
          locale={locale}
          initialValues={pendingScannedTest || soilTest}
          onClose={() => setSoilTestEntryOpen(false)}
          onSave={(test) => {
            setSoilTest?.(test);
            setSoilTestEntryOpen(false);
          }}
          onRemove={() => {
            setSoilTest?.(null);
            setCardRecommendations?.([]);
            setSoilTestEntryOpen(false);
          }}
        />
      )}
      {soilHelp && <SoilTestSheet locale={locale} onClose={() => setSoilHelp(false)} />}
    </section>
  );
}

export function AnswerReviewScreen({
  locale,
  answers,
  soilTest,
  setSoilTest,
  onBack,
  onEdit,
  onSubmit,
}: {
  locale: Locale;
  answers: Answers;
  soilTest?: SoilTest | null;
  setSoilTest?: (test: SoilTest | null) => void;
  onBack: () => void;
  onEdit: (step: number) => void;
  onSubmit: () => void;
}) {
  const [soilTestEntryOpen, setSoilTestEntryOpen] = useState(false);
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
      {soilTest && (
        <div className="soil-test-review-card">
          <div className="soil-test-status-chip">
            <button
              type="button"
              className="soil-test-chip-btn"
              onClick={() => setSoilTestEntryOpen(true)}
            >
              <Icon name="check" size={16} />
              <span>{t.soilTestAddedChip}</span>
              <Icon name="edit" size={14} />
            </button>
            <button
              type="button"
              className="soil-test-chip-remove"
              aria-label={t.removeSoilTest}
              onClick={() => {
                setSoilTest?.(null);
              }}
            >
              <Icon name="close" size={14} />
            </button>
          </div>
        </div>
      )}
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
      {soilTestEntryOpen && (
        <SoilTestEntrySheet
          locale={locale}
          initialValues={soilTest}
          onClose={() => setSoilTestEntryOpen(false)}
          onSave={(test) => {
            setSoilTest?.(test);
            setSoilTestEntryOpen(false);
          }}
          onRemove={() => {
            setSoilTest?.(null);
            setSoilTestEntryOpen(false);
          }}
        />
      )}
    </section>
  );
}
