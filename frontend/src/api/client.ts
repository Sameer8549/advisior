import type { Locale } from "../i18n";
import {
  type AskCropContextInput,
  type AskStreamResult,
  BCP47_BY_LOCALE,
  type UiRecommendPayload,
} from "../engine/advisor";
import { MAX_AUDIO_BYTES } from "../utils/audio";
import type {
  AdvisorDaysResponse,
  FeedbackRequest,
  FeedbackResponse,
  FieldActionStateOut,
  FieldActionStateRequest,
  FieldSeasonHistoryCreate,
  FieldSeasonHistoryOut,
  FieldStageUpdate,
  FieldTodayResponse,
  InsightsRequest,
  InsightsResponse,
  MandiPricesResponse,
  OutlookResponse,
  PlannerIcsRequest,
  PlannerResponse,
  PushStatusResponse,
  RecommendRequest,
  SavedFieldCreate,
  SavedFieldOut,
  ShareTextResponse,
  SoilCardParseResponse,
  SoilEstimateResponse,
  SoilGridDepthEstimate,
  VoiceSpeakResponse,
  VoiceTranscribeResponse,
  VoiceUnderstandResponse,
  WeatherResponse,
} from "./types";

export type {
  AdvisorDaysResponse,
  InsightsRequest,
  InsightsResponse,
  MandiPricesResponse,
  OutlookResponse,
  PlannerResponse,
  PushStatusResponse,
  RecommendRequest,
  SoilCardParseResponse,
  SoilEstimateResponse,
  SoilGridDepthEstimate,
  VoiceUnderstandResponse,
  WeatherResponse,
};

const envMap = (import.meta as unknown as { env?: Record<string, string | undefined> }).env;
const runtimeHost =
  typeof window !== "undefined" && window.location?.hostname
    ? window.location.hostname
    : "127.0.0.1";

export function resolveApiBase(
  env: Record<string, string | undefined> | undefined,
  hostname: string,
): string {
  const raw =
    env && Object.prototype.hasOwnProperty.call(env, "VITE_API_URL")
      ? env.VITE_API_URL
      : env && Object.prototype.hasOwnProperty.call(env, "VITE_API_BASE")
        ? env.VITE_API_BASE
        : undefined;
  if (typeof raw === "string") {
    const trimmed = raw.trim();
    if (trimmed === "" || trimmed === "/" || trimmed.toLowerCase() === "same-origin") {
      return "";
    }
    return trimmed.replace(/\/+$/, "");
  }
  if (hostname.endsWith(".pages.dev")) {
    return "";
  }
  return `http://${hostname}:8000`;
}

export const API_BASE = resolveApiBase(envMap, runtimeHost);

export async function probeBackendHealth(signal?: AbortSignal): Promise<boolean> {
  try {
    const resp = await fetch(`${API_BASE}/health`, { signal, cache: "no-store" });
    return resp.ok;
  } catch {
    return false;
  }
}

export async function fetchCropList(signal?: AbortSignal): Promise<string[]> {
  const body = await fetchJson<{ crops?: Array<{ id?: string }> }>("/v1/crops", { signal });
  return (body.crops ?? []).map((c) => c.id || "").filter(Boolean);
}

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, init);
  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status}`);
  }
  return (await resp.json()) as T;
}

export function fetchWeather(
  lat: number,
  lon: number,
  signal?: AbortSignal,
): Promise<WeatherResponse> {
  return fetchJson<WeatherResponse>(`/v1/weather?lat=${lat}&lon=${lon}`, { signal });
}

export function fetchSoilEstimate(
  lat: number,
  lon: number,
  signal?: AbortSignal,
): Promise<SoilEstimateResponse> {
  return fetchJson<SoilEstimateResponse>(`/v1/soil/estimate?lat=${lat}&lon=${lon}`, { signal });
}

export function fetchOutlook(
  lat: number,
  lon: number,
  season: string,
  signal?: AbortSignal,
): Promise<OutlookResponse> {
  return fetchJson<OutlookResponse>(
    `/v1/outlook?lat=${lat}&lon=${lon}&season=${encodeURIComponent(season)}`,
    { signal },
  );
}

export function fetchAdvisorDays(
  lat: number,
  lon: number,
  locale: Locale,
  signal?: AbortSignal,
): Promise<AdvisorDaysResponse> {
  return fetchJson<AdvisorDaysResponse>(`/v1/advisor/days?lat=${lat}&lon=${lon}&locale=${locale}`, {
    signal,
  });
}

export function fetchMandiPrices(
  params: {
    state: string;
    district: string;
    commodity: string;
    lat: number;
    lon: number;
    locale: Locale;
  },
  signal?: AbortSignal,
): Promise<MandiPricesResponse> {
  const qs = new URLSearchParams({
    state: params.state,
    district: params.district,
    commodity: params.commodity,
    lat: String(params.lat),
    lon: String(params.lon),
    locale: params.locale,
  });
  return fetchJson<MandiPricesResponse>(`/v1/mandi/prices?${qs.toString()}`, { signal });
}

export function fetchPlanner(
  params: {
    cropId: string;
    season: string;
    lat: number;
    lon: number;
    locale: Locale;
  },
  signal?: AbortSignal,
): Promise<PlannerResponse> {
  const qs = new URLSearchParams({
    crop_id: params.cropId,
    season: params.season,
    lat: String(params.lat),
    lon: String(params.lon),
    lang: params.locale,
  });
  return fetchJson<PlannerResponse>(`/v1/planner?${qs.toString()}`, { signal });
}

export function fetchRecommend(
  payload: RecommendRequest,
  signal?: AbortSignal,
): Promise<UiRecommendPayload> {
  return fetchJson<UiRecommendPayload>("/v1/recommend", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
}

export function fetchInsights(
  payload: InsightsRequest,
  signal?: AbortSignal,
): Promise<InsightsResponse> {
  return fetchJson<InsightsResponse>("/v1/insights", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
}

export function fetchPushStatus(signal?: AbortSignal): Promise<PushStatusResponse> {
  return fetchJson<PushStatusResponse>("/v1/push/status", { signal });
}

export function saveFieldOnServer(
  payload: SavedFieldCreate,
  signal?: AbortSignal,
): Promise<SavedFieldOut> {
  return fetchJson<SavedFieldOut>("/v1/fields", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
}

export function fetchSavedFields(
  anonymousId: string,
  signal?: AbortSignal,
): Promise<SavedFieldOut[]> {
  return fetchJson<SavedFieldOut[]>(`/v1/fields?anonymous_id=${encodeURIComponent(anonymousId)}`, {
    signal,
  });
}

export function fetchFieldToday(
  fieldId: string,
  lang: Locale,
  signal?: AbortSignal,
): Promise<FieldTodayResponse> {
  return fetchJson<FieldTodayResponse>(
    `/v1/field/${encodeURIComponent(fieldId)}/today?lang=${encodeURIComponent(lang)}`,
    { signal },
  );
}

export function updateFieldStage(
  fieldId: string,
  payload: FieldStageUpdate,
  signal?: AbortSignal,
): Promise<SavedFieldOut> {
  return fetchJson<SavedFieldOut>(`/v1/field/${encodeURIComponent(fieldId)}/stage`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
}

export function postFieldActionState(
  fieldId: string,
  payload: FieldActionStateRequest,
  signal?: AbortSignal,
): Promise<FieldActionStateOut> {
  return fetchJson<FieldActionStateOut>(
    `/v1/field/${encodeURIComponent(fieldId)}/actions/state`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export function postFieldSeasonHistory(
  fieldId: string,
  payload: FieldSeasonHistoryCreate,
  signal?: AbortSignal,
): Promise<FieldSeasonHistoryOut> {
  return fetchJson<FieldSeasonHistoryOut>(`/v1/field/${encodeURIComponent(fieldId)}/history`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
}

export function submitFeedback(
  payload: FeedbackRequest,
  signal?: AbortSignal,
): Promise<FeedbackResponse> {
  return fetchJson<FeedbackResponse>("/v1/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
}

export function fetchShareText(
  params: {
    cropId: string;
    fit: number;
    soil: string;
    season: string;
    rain: string;
    water: string;
    locale: Locale;
  },
  signal?: AbortSignal,
): Promise<ShareTextResponse> {
  const qs = new URLSearchParams({
    crop_id: params.cropId,
    fit: String(params.fit),
    soil: params.soil,
    season: params.season,
    rain: params.rain,
    water: params.water,
    lang: params.locale,
  });
  return fetchJson<ShareTextResponse>(`/v1/share/text?${qs.toString()}`, { signal });
}

export async function downloadPlannerIcs(payload: PlannerIcsRequest): Promise<Blob | null> {
  const resp = await fetch(`${API_BASE}/v1/planner/ics`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!resp.ok) return null;
  return resp.blob();
}

export async function parseSoilCard(
  file: File,
  locale: Locale,
  signal?: AbortSignal,
): Promise<SoilCardParseResponse> {
  const form = new FormData();
  form.append("file", file);
  const resp = await fetch(`${API_BASE}/v1/soil-card/parse?lang=${locale}`, {
    method: "POST",
    body: form,
    signal,
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return (await resp.json()) as SoilCardParseResponse;
}

export async function uploadAudioForTranscript(
  rawBlob: Blob,
  locale: Locale,
  durationSeconds: number,
  extOverride?: string,
): Promise<VoiceTranscribeResponse> {
  if (rawBlob.size > MAX_AUDIO_BYTES) {
    return {
      transcript: null,
      provider: "client",
      low_confidence: true,
      fallback: "tiles",
      format_rejected: false,
    };
  }
  const ext =
    extOverride ||
    (rawBlob.type.includes("mp4") ? "mp4" : rawBlob.type.includes("aac") ? "aac" : "webm");
  const form = new FormData();
  form.append("audio", rawBlob, `voice.${ext}`);
  form.append("lang", locale);
  form.append("duration_s", durationSeconds.toFixed(2));
  const resp = await fetch(`${API_BASE}/v1/voice/transcribe`, { method: "POST", body: form });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return (await resp.json()) as VoiceTranscribeResponse;
}

export function understandVoiceTranscript(
  transcript: string,
  locale: Locale,
  signal?: AbortSignal,
): Promise<VoiceUnderstandResponse> {
  return fetchJson<VoiceUnderstandResponse>("/v1/understand", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ transcript, lang: locale }),
    signal,
  });
}

let activeAudioEl: HTMLAudioElement | null = null;
const ttsBlobCache = new Map<string, string>();

export function speakBrowserFallback(text: string, locale: Locale, onEnd?: () => void): boolean {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) {
    onEnd?.();
    return false;
  }
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = BCP47_BY_LOCALE[locale] ?? "en-IN";
  utterance.rate = 0.92;
  utterance.onend = () => onEnd?.();
  utterance.onerror = () => onEnd?.();
  window.speechSynthesis.speak(utterance);
  return true;
}

async function playUrlAudio(src: string, text: string, locale: Locale, onEnd?: () => void) {
  const audio = new Audio(src);
  activeAudioEl = audio;
  audio.onended = () => {
    activeAudioEl = null;
    onEnd?.();
  };
  audio.onerror = () => {
    activeAudioEl = null;
    speakBrowserFallback(text, locale, onEnd);
  };
  await audio.play();
}

export async function speakText(
  text: string,
  locale: Locale,
  onEnd?: () => void,
): Promise<boolean> {
  if (activeAudioEl) {
    activeAudioEl.pause();
    activeAudioEl = null;
  }
  const cacheKey = `${locale}:${text}`;
  const cachedUrl = ttsBlobCache.get(cacheKey);
  if (cachedUrl) {
    try {
      await playUrlAudio(cachedUrl, text, locale, onEnd);
      return true;
    } catch {
      ttsBlobCache.delete(cacheKey);
    }
  }
  const canStreamMpeg =
    typeof MediaSource !== "undefined" &&
    typeof MediaSource.isTypeSupported === "function" &&
    MediaSource.isTypeSupported("audio/mpeg");
  try {
    const resp = await fetch(`${API_BASE}/v1/voice/speak`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang: locale, stream: canStreamMpeg }),
    });
    if (resp.ok) {
      const ctype = (resp.headers.get("content-type") || "").toLowerCase();
      if (ctype.includes("audio/")) {
        const blob = await resp.blob();
        if (blob.size > 0) {
          const objUrl = URL.createObjectURL(blob);
          ttsBlobCache.set(cacheKey, objUrl);
          await playUrlAudio(objUrl, text, locale, onEnd);
          return true;
        }
      } else {
        const data = (await resp.json()) as VoiceSpeakResponse;
        if (data.audio_base64) {
          const mime = data.content_type || "audio/wav";
          const dataUrl = `data:${mime};base64,${data.audio_base64}`;
          ttsBlobCache.set(cacheKey, dataUrl);
          await playUrlAudio(dataUrl, text, locale, onEnd);
          return true;
        }
      }
    }
  } catch {
    // Fall back to browser SpeechSynthesis below.
  }
  return speakBrowserFallback(text, locale, onEnd);
}

export class AskTimeoutError extends Error {
  constructor(message = "Ask request exceeded 20s timeout") {
    super(message);
    this.name = "AskTimeoutError";
  }
}

export async function streamAskAdvisor(
  payload: {
    question: string;
    locale: Locale;
    lat: number;
    lon: number;
    state: string;
    district: string;
    season: string;
    context?: AskCropContextInput | null;
  },
  onStage: (stage: string) => void,
  signal?: AbortSignal,
  onToken?: (text: string) => void,
): Promise<AskStreamResult> {
  const internalController = new AbortController();
  let timedOut = false;
  const timeoutId = window.setTimeout(() => {
    timedOut = true;
    internalController.abort();
  }, 20_000);
  const onParentAbort = () => internalController.abort();
  signal?.addEventListener("abort", onParentAbort, { once: true });

  try {
    const resp = await fetch(`${API_BASE}/v1/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: payload.question,
        ui_lang: payload.locale,
        lat: payload.lat,
        lon: payload.lon,
        state: payload.state,
        district: payload.district,
        season: payload.season,
        tts: false,
        ...(payload.context ? { context: payload.context } : {}),
      }),
      signal: internalController.signal,
    });
    if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`);
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let currentEvent = "message";
    let doneResult: AskStreamResult | null = null;
    let streamErrorDetail: string | null = null;

    const processLine = (line: string) => {
      if (line.startsWith("event:")) {
        currentEvent = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        const raw = line.slice(5).trim();
        if (!raw) return;
        try {
          const parsed = JSON.parse(raw) as Record<string, unknown>;
          if (currentEvent === "status" && typeof parsed.stage === "string") {
            onStage(parsed.stage);
          } else if (currentEvent === "token" && typeof parsed.text === "string") {
            onToken?.(parsed.text);
          } else if (currentEvent === "error") {
            if (parsed.code === "timeout") {
              timedOut = true;
            }
            streamErrorDetail =
              typeof parsed.detail === "string" ? parsed.detail : "Advisor stream failed";
          } else if (currentEvent === "done" && typeof parsed.answer === "string") {
            doneResult = {
              ...(parsed as unknown as AskStreamResult),
              fetched_at: new Date().toISOString(),
              source: "Crop Advisor KB + Groq",
            };
          }
        } catch {
          // Ignore non-JSON heartbeat chunks.
        }
      }
    };

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split(/\r?\n/);
      buffer = lines.pop() ?? "";
      for (const line of lines) {
        processLine(line);
      }
    }
    if (buffer.trim()) {
      processLine(buffer);
    }
    if (timedOut) throw new AskTimeoutError();
    if (streamErrorDetail) throw new Error(streamErrorDetail);
    if (!doneResult) throw new Error("Advisor stream ended without a completed response.");
    return doneResult;
  } catch (err) {
    if (timedOut) throw new AskTimeoutError();
    throw err;
  } finally {
    window.clearTimeout(timeoutId);
    signal?.removeEventListener("abort", onParentAbort);
  }
}
