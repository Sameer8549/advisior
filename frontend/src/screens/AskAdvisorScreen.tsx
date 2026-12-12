import { useEffect, useRef, useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import {
  AskTimeoutError,
  speakText,
  streamAskAdvisor,
  uploadAudioForTranscript,
} from "../api/client";
import {
  type AskCropContextInput,
  type AskStreamResult,
  type FieldLocation,
  SEASON_UI_TO_ENUM,
} from "../engine/advisor";
import { MAX_AUDIO_SECONDS, pickRecorderMimeType } from "../utils/audio";
import { Icon } from "../components/Icons";
import { InnerHeader, PrimaryButton } from "../components/Chrome";
import { ProvenanceChip } from "../components/ProvenanceChip";

const INTERNAL_CITE_TAG_RE =
  /\s*\[(?:source_chunk:|chunk_id:|chunk:|tool:|scheme:|crop:|msp:|rules:|helpline:)[a-zA-Z0-9_:-]+\]/g;

function cleanDisplayAnswer(raw: string): string {
  return raw
    .replace(INTERNAL_CITE_TAG_RE, "")
    .replace(/\s+([.,!?;:])/g, "$1")
    .trim();
}

function localizedStageLabel(stage: string, locale: Locale): string {
  const t = I18N_COPY[locale];
  const map: Record<string, string> = {
    connecting: t.askStageConnecting,
    starting: t.askStageStarting,
    detecting_language: t.askStageDetecting,
    translating: t.askStageTranslating,
    retrieving: t.askStageRetrieving,
    classifying: t.askStageClassifying,
    generating: t.askStageGenerating,
    verifying: t.askStageVerifying,
    translating_back: t.askStageTranslatingBack,
  };
  return map[stage] || t.working;
}

export function AskAdvisorScreen({
  locale,
  location,
  season,
  cropContext = null,
  onClearContext,
  onBack,
}: {
  locale: Locale;
  location: FieldLocation;
  season: string;
  cropContext?: AskCropContextInput | null;
  onClearContext?: () => void;
  onBack: () => void;
}) {
  const t = I18N_COPY[locale];
  const [question, setQuestion] = useState("");
  const [stage, setStage] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [streamedText, setStreamedText] = useState("");
  const [result, setResult] = useState<AskStreamResult | null>(null);
  const [recording, setRecording] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const askAbortRef = useRef<AbortController | null>(null);
  const recordTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      askAbortRef.current?.abort();
      if (recordTimerRef.current !== null) window.clearTimeout(recordTimerRef.current);
    };
  }, []);

  const askVoice = async () => {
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
        const trRes = await uploadAudioForTranscript(
          blob,
          locale,
          (Date.now() - started) / 1000,
        ).catch(() => null);
        if (trRes?.transcript) {
          setQuestion(trRes.transcript);
        }
      };
      setRecording(true);
      recorder.start();
      recordTimerRef.current = window.setTimeout(() => {
        if (recorder.state !== "inactive") recorder.stop();
      }, MAX_AUDIO_SECONDS * 1000);
    } catch {
      setRecording(false);
    }
  };

  const submitAsk = async () => {
    const trimmed = question.trim();
    if (!trimmed || loading) return;
    askAbortRef.current?.abort();
    const controller = new AbortController();
    askAbortRef.current = controller;

    setLoading(true);
    setErrorMsg(null);
    setStreamedText("");
    setResult(null);
    setStage("connecting");
    try {
      const donePayload = await streamAskAdvisor(
        {
          question: trimmed,
          locale,
          lat: location.lat,
          lon: location.lon,
          state: location.state,
          district: location.district,
          season: SEASON_UI_TO_ENUM[season] || "kharif",
          context: cropContext,
        },
        setStage,
        controller.signal,
        (tokenPiece) => {
          if (!controller.signal.aborted) {
            setStreamedText((prev) => prev + tokenPiece);
          }
        },
      );
      if (!controller.signal.aborted) {
        setResult(donePayload);
      }
    } catch (err) {
      const isTimeout = err instanceof AskTimeoutError;
      if (isTimeout || !controller.signal.aborted) {
        setErrorMsg(isTimeout ? t.askTimedOut : t.askUnavailable);
      }
    } finally {
      setLoading(false);
      setStage("");
    }
  };

  const displayAnswer = result
    ? cleanDisplayAnswer(result.answer)
    : cleanDisplayAnswer(streamedText);

  return (
    <section className="ask-screen screen">
      <InnerHeader asHeading backLabel={t.back} onBack={onBack} title={t.askAdvisorTitle} />
      <div className="ask-content">
        <p className="ask-intro">{t.askAdvisorHint}</p>
        {cropContext && (cropContext.crop_name || cropContext.crop_id) && (
          <div className="ask-context-bar" role="status">
            <span>
              <strong>{t.askContextLabel}:</strong>{" "}
              {[
                cropContext.crop_name || cropContext.crop_id,
                location.district,
                cropContext.season || season,
                cropContext.soil,
              ]
                .filter(Boolean)
                .join(" · ")}
            </span>
            {onClearContext && (
              <button
                aria-label={t.close}
                className="filter-chip"
                onClick={onClearContext}
                type="button"
              >
                ×
              </button>
            )}
          </div>
        )}
        <div className="ask-compose-card">
          <textarea
            aria-label={t.askAdvisorTitle}
            className="ask-textarea"
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={t.askInputPlaceholder}
            rows={3}
            value={question}
          />
          <div className="ask-compose-actions">
            <button
              aria-label={recording ? t.listening : t.record}
              className={`ask-mic-btn ${recording ? "is-recording" : ""}`}
              onClick={askVoice}
              type="button"
            >
              <Icon name="mic" size={20} />
              <span>{recording ? t.listening : t.record}</span>
            </button>
            <PrimaryButton disabled={!question.trim() || loading} onClick={submitAsk}>
              {loading ? localizedStageLabel(stage, locale) : t.askSubmit}
            </PrimaryButton>
          </div>
        </div>

        {loading && !streamedText && (
          <div aria-live="polite" className="ask-answer-card is-loading">
            <span className="ask-stage-pill">{localizedStageLabel(stage, locale)}</span>
          </div>
        )}

        {errorMsg && (
          <div className="ask-answer-card is-error" role="alert">
            <p>{errorMsg}</p>
            <div className="ask-error-actions">
              <button className="ask-retry-btn" onClick={submitAsk} type="button">
                <Icon name="update" size={18} /> {t.retry}
              </button>
              <a className="ask-kcc-link" href="tel:18001801551">
                <Icon name="phone" size={18} /> 1800-180-1551
              </a>
            </div>
            <ProvenanceChip compact locale={locale} source="Crop Advisor KB + Groq" unavailable />
          </div>
        )}

        {!errorMsg && (displayAnswer || result) && (
          <article
            aria-live="polite"
            className={`ask-answer-card ${!result ? "is-streaming" : ""}`}
          >
            {result ? (
              <div className="ask-answer-head">
                <span className={`status-badge ${result.refused ? "status-avoid" : "status-good"}`}>
                  {result.safety_category}
                </span>
                <button
                  aria-label={t.listen}
                  className={`ask-speak-btn ${speaking ? "is-speaking" : ""}`}
                  onClick={() => {
                    setSpeaking(true);
                    void speakText(displayAnswer, result.language, () => setSpeaking(false));
                  }}
                  type="button"
                >
                  <Icon name="speaker" size={18} /> {t.listen}
                </button>
              </div>
            ) : (
              <div className="ask-answer-head">
                <span className="ask-stage-pill">{localizedStageLabel(stage, locale)}</span>
              </div>
            )}

            {result?.degraded && (
              <div className="ask-degraded-banner" role="status">
                <Icon name="alert" size={16} />
                <span>{t.askSourcesOnlyNotice}</span>
              </div>
            )}

            <p className="ask-answer-body">{displayAnswer}</p>

            {result && (
              <>
                <ProvenanceChip
                  compact
                  fetchedAt={result.fetched_at}
                  locale={locale}
                  source={
                    result.citations.length > 0
                      ? result.citations
                          .map((c) => c.source)
                          .filter(Boolean)
                          .join(", ") || result.source
                      : result.source || "Crop Advisor KB"
                  }
                />
                {(result.refused || result.escalated || result.degraded) && (
                  <a className="ask-kcc-link" href="tel:18001801551">
                    <Icon name="phone" size={18} /> {t.kisanCallCentre}: {result.helpline}
                  </a>
                )}
                {result.citations.length > 0 && (
                  <div className="ask-citations">
                    <strong>{t.askSourcesLabel}</strong>
                    <div>
                      {result.citations.map((c) =>
                        c.url.startsWith("http") ? (
                          <a
                            className="filter-chip"
                            href={c.url}
                            key={c.id}
                            rel="noopener noreferrer"
                            target="_blank"
                          >
                            {c.title}
                          </a>
                        ) : (
                          <span className="filter-chip" key={c.id}>
                            {c.title}
                          </span>
                        ),
                      )}
                    </div>
                  </div>
                )}
              </>
            )}
          </article>
        )}
      </div>
    </section>
  );
}
