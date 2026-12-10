import { useEffect, useRef, useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import { speakText, streamAskAdvisor, uploadAudioForTranscript } from "../api/client";
import { type AskStreamResult, type FieldLocation, SEASON_UI_TO_ENUM } from "../engine/advisor";
import { MAX_AUDIO_SECONDS, pickRecorderMimeType } from "../utils/audio";
import { Icon } from "../components/Icons";
import { InnerHeader, PrimaryButton } from "../components/Chrome";
import { ProvenanceChip } from "../components/ProvenanceChip";

export function AskAdvisorScreen({
  locale,
  location,
  season,
  onBack,
}: {
  locale: Locale;
  location: FieldLocation;
  season: string;
  onBack: () => void;
}) {
  const t = I18N_COPY[locale];
  const [question, setQuestion] = useState("");
  const [stage, setStage] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);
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
    setError(false);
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
        },
        setStage,
        controller.signal,
      );
      if (!controller.signal.aborted && donePayload) {
        setResult(donePayload);
      }
    } catch (err) {
      if (!controller.signal.aborted && (err as Error)?.name !== "AbortError") {
        setError(true);
      }
    } finally {
      if (!controller.signal.aborted) {
        setLoading(false);
        setStage("");
      }
    }
  };

  return (
    <section className="ask-screen screen">
      <InnerHeader backLabel={t.back} onBack={onBack} title={t.askAdvisorTitle} />
      <div className="ask-content">
        <p className="ask-intro">{t.askAdvisorHint}</p>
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
              aria-label={t.record}
              className={`ask-mic-btn ${recording ? "is-recording" : ""}`}
              onClick={askVoice}
              type="button"
            >
              <Icon name="mic" size={20} />
              <span>{recording ? t.listening : t.record}</span>
            </button>
            <PrimaryButton disabled={!question.trim() || loading} onClick={submitAsk}>
              {loading ? stage || t.working : t.askSubmit}
            </PrimaryButton>
          </div>
        </div>

        {error && (
          <div className="ask-answer-card is-error" role="alert">
            <p>{t.askUnavailable}</p>
            <a className="ask-kcc-link" href="tel:18001801551">
              <Icon name="phone" size={18} /> 1800-180-1551
            </a>
            <ProvenanceChip compact locale={locale} source="Crop Advisor KB + Groq" unavailable />
          </div>
        )}

        {result && (
          <article className="ask-answer-card">
            <div className="ask-answer-head">
              <span className={`status-badge ${result.refused ? "status-avoid" : "status-good"}`}>
                {result.safety_category}
              </span>
              <button
                aria-label={t.listen}
                className={`ask-speak-btn ${speaking ? "is-speaking" : ""}`}
                onClick={() => {
                  setSpeaking(true);
                  void speakText(result.answer, result.language, () => setSpeaking(false));
                }}
                type="button"
              >
                <Icon name="speaker" size={18} /> {t.listen}
              </button>
            </div>
            <p className="ask-answer-body">{result.answer}</p>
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
            {(result.refused || result.escalated) && (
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
          </article>
        )}
      </div>
    </section>
  );
}
