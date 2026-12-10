import { Fragment, useEffect, useRef, useState, type ChangeEvent, type ReactNode } from "react";
import { I18N_COPY, LANGUAGE_TILES, type Locale, isReviewedLanguage } from "./i18n";
import {
  MAX_AUDIO_BYTES,
  MAX_AUDIO_SECONDS,
  convertBlobTo16kMonoWav,
  pickRecorderMimeType,
} from "./utils/audio";

const API_BASE =
  (import.meta as unknown as { env?: Record<string, string> }).env?.VITE_API_BASE ||
  "http://127.0.0.1:8000";

type Screen =
  | "splash"
  | "language"
  | "location"
  | "home"
  | "questions"
  | "review"
  | "analysing"
  | "results"
  | "ask"
  | "scan"
  | "soil-review"
  | "fields"
  | "check-in"
  | "how-it-works"
  | "settings"
  | "system-states";
type VoiceState = "idle" | "listening" | "denied";
type IconName =
  | "sprout"
  | "mic"
  | "location"
  | "rain"
  | "scan"
  | "field"
  | "language"
  | "type"
  | "arrow"
  | "close"
  | "chevron"
  | "cloud"
  | "back"
  | "speaker"
  | "check"
  | "camera"
  | "edit"
  | "water"
  | "sun"
  | "save"
  | "share"
  | "phone"
  | "alert"
  | "calendar"
  | "clock"
  | "gear"
  | "trash"
  | "wifi"
  | "update"
  | "download"
  | "eye";

const BCP47_BY_LOCALE: Record<Locale, string> = {
  en: "en-IN",
  kn: "kn-IN",
  hi: "hi-IN",
  te: "te-IN",
  ta: "ta-IN",
};

const SOIL_UI_TO_ENUM: Record<string, string> = {
  "Black / Regur": "black",
  Red: "red",
  Alluvial: "alluvial",
  Sandy: "sandy",
  Laterite: "laterite",
  Clay: "clay",
};
const SEASON_UI_TO_ENUM: Record<string, string> = {
  Kharif: "kharif",
  Rabi: "rabi",
  Zaid: "zaid",
};
const RAIN_UI_TO_ENUM: Record<string, string> = {
  Low: "low",
  Medium: "medium",
  High: "high",
};
const WATER_UI_TO_ENUM: Record<string, string> = {
  "Rainfed only": "rainfed",
  Borewell: "borewell",
  Canal: "canal",
  "Tank or pond": "tank",
  "Drip or sprinkler": "drip",
};

const ENUM_TO_UI: Record<string, Record<string, string>> = {
  soil: Object.fromEntries(Object.entries(SOIL_UI_TO_ENUM).map(([k, v]) => [v, k])),
  season: Object.fromEntries(Object.entries(SEASON_UI_TO_ENUM).map(([k, v]) => [v, k])),
  rain: Object.fromEntries(Object.entries(RAIN_UI_TO_ENUM).map(([k, v]) => [v, k])),
  water: Object.fromEntries(Object.entries(WATER_UI_TO_ENUM).map(([k, v]) => [v, k])),
};

const KARNATAKA_DISTRICTS: Array<{ name: string; lat: number; lon: number }> = [
  { name: "Bengaluru", lat: 12.9716, lon: 77.5946 },
  { name: "Mysuru", lat: 12.2958, lon: 76.6394 },
  { name: "Belagavi", lat: 15.8497, lon: 74.4977 },
  { name: "Kalaburagi", lat: 17.3297, lon: 76.8343 },
  { name: "Mangaluru", lat: 12.9141, lon: 74.856 },
  { name: "Shivamogga", lat: 13.9299, lon: 75.5681 },
  { name: "Hassan", lat: 13.0033, lon: 76.1004 },
  { name: "Raichur", lat: 16.212, lon: 77.3439 },
];

type FieldLocation = {
  state: string;
  district: string;
  lat: number;
  lon: number;
};

type WeatherPayload = {
  status: "ok" | "unavailable";
  daily: Array<{
    date: string;
    precipitation_sum_mm: number | null;
    temp_max_c: number | null;
    wind_speed_max_kmh: number | null;
  }>;
  fetched_at: string;
  cached: boolean;
  cache_age_seconds: number;
  source: string;
  detail?: string;
};

type OutlookPayload = {
  status: "ok" | "unavailable";
  season: string;
  rain_level: "low" | "medium" | "high" | null;
  mean_precipitation_mm: number | null;
  years_sampled: number;
  fetched_at: string;
  cached: boolean;
  cache_age_seconds: number;
  source: string;
};

type AdvisorDaysPayload = {
  status: "ok" | "unavailable";
  days: Array<{
    date: string;
    precipitation_sum_mm: number | null;
    temp_max_c: number | null;
    wind_speed_max_kmh: number | null;
    activities: Array<{
      action: "sowing" | "irrigation" | "spraying" | "harvest";
      status: "good" | "wait" | "avoid";
      reason_key: string;
      reason: string;
    }>;
    alerts: Array<{ code: string; message: string }>;
  }>;
  thresholds_verification: string;
  thresholds_source: string;
  fetched_at: string;
  cached: boolean;
  cache_age_seconds: number;
  source: string;
};

type MandiPayload = {
  status: "ok" | "empty" | "unavailable";
  records: Array<{
    district: string;
    market: string;
    commodity: string;
    variety: string;
    arrival_date: string;
    min_price: number | null;
    max_price: number | null;
    modal_price: number | null;
    distance_km: number | null;
    price_label: string;
  }>;
  msp: {
    crop_id: string;
    commodity_label: string;
    year: string;
    msp: number;
    price_type: "MSP" | "FRP";
    source_url: string;
    verification: string;
  } | null;
  trend_note: string;
  fetched_at: string;
  cached: boolean;
  cache_age_seconds: number;
  source: string;
};

type SoilCardValues = {
  n: number;
  p: number;
  k: number;
  ph: number;
};

type SoilCardParsePayload = {
  status: "ok" | "partial" | "unavailable";
  fallback: "manual" | null;
  fallback_reason: string | null;
  n: number | null;
  p: number | null;
  k: number | null;
  ph: number | null;
  ec: number | null;
  organic_carbon: number | null;
  card_recommendations: string[];
  recommendations_label: string;
  confidence: number;
  uncertain_fields: Array<{ field: string; reason: string; detail: string }>;
  source: string;
  fetched_at: string;
};

type PlannerPayload = {
  crop_id: string;
  crop_name: string;
  season: string;
  sowing_window_label: string;
  duration_days_min: number;
  duration_days_max: number;
  duration_label: string;
  sowing_date: string;
  expected_harvest_start: string;
  expected_harvest_end: string;
  verification: string;
  rules_source: string;
  forecast_status: "ok" | "unavailable";
  forecast_days: AdvisorDaysPayload["days"];
  alerts: Array<{ code: string; message: string }>;
  fetched_at: string;
  source: string;
};

type AskCitationItem = {
  id: string;
  title: string;
  source: string;
  url: string;
};

type AskStreamResult = {
  answer: string;
  language: Locale;
  safety_decision: "in_scope" | "refuse" | "escalate";
  safety_category: string;
  grounded: boolean;
  refused: boolean;
  escalated: boolean;
  degraded: boolean;
  fallback_to_english: boolean;
  citations: AskCitationItem[];
  tools_used: string[];
  helpline: string;
  latency_ms: number;
};

type PushStatusPayload = {
  push_enabled: boolean;
  vapid_configured: boolean;
  persistent_store_verified: boolean;
  storage_backend: string;
  data_loss_risk: boolean;
  ios_pwa_note: string;
  disabled_reason: string;
  subscriptions_count: number;
};

function getAnonymousId(): string {
  try {
    const existing = localStorage.getItem("advisior-anon-id");
    if (existing && existing.length >= 6) return existing;
    const generated =
      typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
        ? `anon_${crypto.randomUUID().replace(/-/g, "").slice(0, 16)}`
        : `anon_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
    localStorage.setItem("advisior-anon-id", generated);
    return generated;
  } catch {
    return "anon_local_session";
  }
}

async function uploadAudioForTranscript(
  rawBlob: Blob,
  locale: Locale,
  durationSeconds: number,
): Promise<{
  transcript: string;
  fallback: string | null;
  low_confidence: boolean;
} | null> {
  let uploadBlob = rawBlob;
  let ext = rawBlob.type.includes("mp4") ? "mp4" : "webm";
  if (uploadBlob.size > MAX_AUDIO_BYTES) return null;
  const form = new FormData();
  form.append("audio", uploadBlob, `voice.${ext}`);
  form.append("lang", locale);
  form.append("duration_s", String(Math.max(1, durationSeconds)));
  const resp = await fetch(`${API_BASE}/v1/voice/transcribe`, { method: "POST", body: form });
  if (!resp.ok) return null;
  return (await resp.json()) as {
    transcript: string;
    fallback: string | null;
    low_confidence: boolean;
  };
}

let activeAudioEl: HTMLAudioElement | null = null;

function speakBrowserFallback(text: string, locale: Locale, onEnd?: () => void) {
  if (!("speechSynthesis" in window)) {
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

async function speakText(text: string, locale: Locale, onEnd?: () => void) {
  if (activeAudioEl) {
    activeAudioEl.pause();
    activeAudioEl = null;
  }
  try {
    const resp = await fetch(`${API_BASE}/v1/voice/speak`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang: locale, stream: false }),
    });
    if (resp.ok) {
      const data = (await resp.json()) as {
        audio_base64?: string | null;
        content_type?: string;
        fallback?: string | null;
      };
      if (data.audio_base64) {
        const mime = data.content_type || "audio/wav";
        const audio = new Audio(`data:${mime};base64,${data.audio_base64}`);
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
        return true;
      }
    }
  } catch {
    // Fall back to browser SpeechSynthesis below.
  }
  return speakBrowserFallback(text, locale, onEnd);
}

function Icon({ name, size = 24 }: { name: IconName; size?: number }) {
  const attrs = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2.2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };
  const paths: Record<IconName, ReactNode> = {
    sprout: (
      <>
        <path d="M12 21v-9" />
        <path d="M12 14c-5.2 0-7.2-2.8-7.2-7.2C9.3 6.8 12 8.9 12 14Z" />
        <path d="M12 11c0-4.6 2.5-7 7.5-7 0 4.5-2.2 7-7.5 7Z" />
        <path d="M6 21h12" />
      </>
    ),
    mic: (
      <>
        <rect x="8.2" y="3" width="7.6" height="12" rx="3.8" />
        <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3M8.5 21h7" />
      </>
    ),
    location: (
      <>
        <path d="M20 10c0 5.5-8 11-8 11S4 15.5 4 10a8 8 0 1 1 16 0Z" />
        <circle cx="12" cy="10" r="2.5" />
      </>
    ),
    rain: (
      <>
        <path d="M6 16.5h11.4a3.7 3.7 0 0 0 .2-7.4A5.6 5.6 0 0 0 7.1 8 4.3 4.3 0 0 0 6 16.5Z" />
        <path d="m8 19-1 2M13 19l-1 2M18 19l-1 2" />
      </>
    ),
    scan: (
      <>
        <path d="M8 3H4a1 1 0 0 0-1 1v4M16 3h4a1 1 0 0 1 1 1v4M8 21H4a1 1 0 0 1-1-1v-4M16 21h4a1 1 0 0 0 1-1v-4" />
        <path d="M7 12h10M12 7v10" />
      </>
    ),
    field: (
      <>
        <path d="M3 8c3.2-2.2 5.5 2 8.8-.3C15 5.4 17.9 8.9 21 7" />
        <path d="M3 13c3.2-2.2 5.5 2 8.8-.3C15 10.4 17.9 13.9 21 12" />
        <path d="M3 18c3.2-2.2 5.5 2 8.8-.3C15 15.4 17.9 18.9 21 17" />
      </>
    ),
    language: (
      <>
        <path d="M4 5h10M9 3v2M6 5c.5 4 3.2 7.2 7 8.5M12 5c-.6 3.7-3.2 7-7 9" />
        <path d="m14 20 3.2-8 3.2 8M15.2 17h4" />
      </>
    ),
    type: (
      <>
        <path d="M4 7V4h12v3M10 4v16M7 20h6" />
        <path d="M16 11h5M18.5 11v9M17 20h3" />
      </>
    ),
    arrow: <path d="M5 12h14M14 7l5 5-5 5" />,
    close: <path d="m5 5 14 14M19 5 5 19" />,
    chevron: <path d="m9 6 6 6-6 6" />,
    cloud: (
      <>
        <path d="M5.5 16.5h12a3.5 3.5 0 0 0 0-7 5.7 5.7 0 0 0-10.8-1A4.1 4.1 0 0 0 5.5 16.5Z" />
        <path d="m8 19-1 2M13 19l-1 2M18 19l-1 2" />
      </>
    ),
    back: <path d="m15 5-7 7 7 7M8 12h12" />,
    speaker: (
      <>
        <path d="M5 9H2.8v6H5l5 4V5L5 9Z" />
        <path d="M14 9a4.2 4.2 0 0 1 0 6M17 6a8 8 0 0 1 0 12" />
      </>
    ),
    check: <path d="m5 12.5 4.2 4.2L19 7" />,
    camera: (
      <>
        <path d="M4 7h3l1.5-2h7L17 7h3a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2Z" />
        <circle cx="12" cy="13" r="4" />
      </>
    ),
    edit: (
      <>
        <path d="m4 20 4.5-1 10-10-3.5-3.5-10 10L4 20Z" />
        <path d="m13.5 7 3.5 3.5" />
      </>
    ),
    water: (
      <>
        <path d="M12 2.8S5.8 10 5.8 15.2a6.2 6.2 0 0 0 12.4 0C18.2 10 12 2.8 12 2.8Z" />
        <path d="M9 16.2c.5 1.5 1.5 2.2 3 2.3" />
      </>
    ),
    sun: (
      <>
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M19.1 4.9l-1.4 1.4M6.3 17.7l-1.4 1.4" />
      </>
    ),
    save: (
      <>
        <path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1Z" />
        <path d="M9 8h6" />
      </>
    ),
    share: (
      <>
        <circle cx="18" cy="5" r="2.5" />
        <circle cx="6" cy="12" r="2.5" />
        <circle cx="18" cy="19" r="2.5" />
        <path d="m8.2 10.8 7.6-4.5M8.2 13.2l7.6 4.5" />
      </>
    ),
    phone: (
      <>
        <path d="M5 3h4l2 5-2.5 1.8a16 16 0 0 0 5.7 5.7L16 13l5 2v4c0 1.1-.9 2-2 2C10.2 20.5 3.5 13.8 3 5c0-1.1.9-2 2-2Z" />
      </>
    ),
    alert: (
      <>
        <path d="M12 3 2.7 20h18.6L12 3Z" />
        <path d="M12 9v5M12 17.2v.1" />
      </>
    ),
    calendar: (
      <>
        <rect x="3" y="5" width="18" height="16" rx="2" />
        <path d="M7 3v4M17 3v4M3 10h18M8 14h3M14 14h2M8 17h2" />
      </>
    ),
    clock: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </>
    ),
    gear: (
      <>
        <circle cx="12" cy="12" r="3" />
        <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4V21a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9A1.7 1.7 0 0 0 3 14H2.8v-4H3a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1a1.7 1.7 0 0 0 1.9.3A1.7 1.7 0 0 0 10 3V2.8h4V3a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v4H21a1.7 1.7 0 0 0-1.6 1Z" />
      </>
    ),
    trash: (
      <>
        <path d="M4 7h16M9 7V4h6v3M7 7l1 14h8l1-14M10 11v6M14 11v6" />
      </>
    ),
    wifi: (
      <>
        <path d="M3 9a14 14 0 0 1 18 0M6.5 12.5a9 9 0 0 1 11 0M10 16a4 4 0 0 1 4 0" />
        <circle cx="12" cy="19.5" r=".8" fill="currentColor" stroke="none" />
      </>
    ),
    update: (
      <>
        <path d="M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6" />
      </>
    ),
    download: (
      <>
        <path d="M12 3v12M7 10l5 5 5-5M4 21h16" />
      </>
    ),
    eye: (
      <>
        <path d="M2.5 12s3.5-6 9.5-6 9.5 6 9.5 6-3.5 6-9.5 6-9.5-6-9.5-6Z" />
        <circle cx="12" cy="12" r="2.5" />
      </>
    ),
  };
  return <svg {...attrs}>{paths[name]}</svg>;
}

function BrandMark({ size = 48 }: { size?: number }) {
  return (
    <svg
      aria-label="Crop Advisor field and seedling mark"
      className="brand-mark-svg"
      height={size}
      role="img"
      viewBox="0 0 64 64"
      width={size}
    >
      <rect
        fill="var(--lime)"
        height="58"
        rx="18"
        stroke="var(--ink)"
        strokeWidth="4"
        width="58"
        x="3"
        y="3"
      />
      <path
        d="M13 45c9-3 29-3 38 0M16 51c8-2 24-2 32 0"
        fill="none"
        stroke="var(--ink)"
        strokeLinecap="round"
        strokeWidth="4"
      />
      <path d="M32 44V25" fill="none" stroke="var(--ink)" strokeLinecap="round" strokeWidth="5" />
      <path
        d="M30 29C21 30 16 25 16 17c9-1 15 3 14 12Z"
        fill="var(--marigold)"
        stroke="var(--ink)"
        strokeLinejoin="round"
        strokeWidth="4"
      />
      <path
        d="M34 25c1-9 7-13 15-11 0 9-6 14-15 11Z"
        fill="var(--mist)"
        stroke="var(--ink)"
        strokeLinejoin="round"
        strokeWidth="4"
      />
    </svg>
  );
}

function Logo({ light = false, label = "Crop Advisor" }: { light?: boolean; label?: string }) {
  return (
    <div className={`logo ${light ? "logo-light" : ""}`}>
      <BrandMark size={44} />
      <strong>{label}</strong>
    </div>
  );
}

function PrimaryButton({
  children,
  icon = "arrow",
  onClick,
  extraClass = "",
  disabled = false,
}: {
  children: ReactNode;
  icon?: IconName;
  onClick: () => void;
  extraClass?: string;
  disabled?: boolean;
}) {
  return (
    <button
      className={`primary-button ${extraClass}`}
      disabled={disabled}
      onClick={onClick}
      type="button"
    >
      <span>{children}</span>
      <Icon name={icon} size={28} />
    </button>
  );
}

function VoiceButton({
  listening,
  label,
  onClick,
}: {
  listening: boolean;
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      aria-label={label}
      aria-pressed={listening}
      className={`voice-fab ${listening ? "is-listening" : ""}`}
      onClick={onClick}
      type="button"
    >
      <Icon name="mic" size={28} />
      <span>{label}</span>
    </button>
  );
}

function Splash({ locale }: { locale: Locale }) {
  const t = I18N_COPY[locale];
  return (
    <section className="splash screen" aria-label={t.appTitle}>
      <div className="splash-pattern" />
      <div className="splash-logo">
        <BrandMark size={122} />
        <h1>{t.appTitle}</h1>
        <p>{t.appTagline}</p>
      </div>
      <div className="growing-seedling">
        <Icon name="sprout" size={46} />
      </div>
    </section>
  );
}

function LanguagePicker({
  locale,
  onChoose,
}: {
  locale: Locale;
  onChoose: (locale: Locale, label: string, color: string) => void;
}) {
  const t = I18N_COPY[locale];
  return (
    <section className="language-screen screen">
      <header className="simple-header">
        <Logo label={t.appTitle} />
      </header>
      <div className="screen-copy">
        <span className="step-mark">
          <Icon name="language" size={20} />
        </span>
        <h1>{t.chooseLanguage}</h1>
        <p>{t.chooseLanguageHint}</p>
      </div>
      <div className="language-grid">
        {LANGUAGE_TILES.map((language) => (
          <button
            className={`language-tile ${language.color} text-${language.contrast}`}
            key={language.locale}
            onClick={() => onChoose(language.locale, language.label, language.color)}
            type="button"
          >
            <strong>{language.label}</strong>
            <span>{language.name}</span>
            <Icon name="arrow" size={22} />
          </button>
        ))}
      </div>
    </section>
  );
}

function LocationScreen({
  locale,
  location,
  setLocation,
  listening,
  setListening,
  onContinue,
}: {
  locale: Locale;
  location: FieldLocation;
  setLocation: (loc: FieldLocation) => void;
  listening: boolean;
  setListening: (value: boolean) => void;
  onContinue: () => void;
}) {
  const t = I18N_COPY[locale];
  const [sheetOpen, setSheetOpen] = useState(false);
  const [finding, setFinding] = useState(false);

  const useLocation = () => {
    setFinding(true);
    if ("geolocation" in navigator) {
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          setLocation({
            state: "Karnataka",
            district: location.district,
            lat: Number(pos.coords.latitude.toFixed(4)),
            lon: Number(pos.coords.longitude.toFixed(4)),
          });
          setFinding(false);
          onContinue();
        },
        () => {
          setFinding(false);
          onContinue();
        },
        { timeout: 3000 },
      );
    } else {
      setFinding(false);
      onContinue();
    }
  };

  const cycleDistrict = () => {
    const idx = KARNATAKA_DISTRICTS.findIndex((d) => d.name === location.district);
    const next = KARNATAKA_DISTRICTS[(idx + 1) % KARNATAKA_DISTRICTS.length];
    setLocation({ state: "Karnataka", district: next.name, lat: next.lat, lon: next.lon });
  };

  const useVoice = () => {
    if (listening) return;
    setListening(false);
    setSheetOpen(true);
  };

  return (
    <section className="location-screen screen">
      <header className="simple-header">
        <Logo label={t.appTitle} />
        <span className="location-step">2 / 2</span>
      </header>
      <div className="location-visual">
        <span className="map-ring ring-one" />
        <span className="map-ring ring-two" />
        <span className="map-pin">
          <Icon name="location" size={56} />
        </span>
      </div>
      <div className="location-content">
        <h1>{t.locationTitle}</h1>
        <p className="privacy-line">
          <Icon name="cloud" size={21} />
          {t.locationHint}
        </p>
        <PrimaryButton icon="location" onClick={useLocation} extraClass="location-button">
          {finding ? t.finding : t.useLocation}
        </PrimaryButton>
        <button className="manual-button" onClick={() => setSheetOpen(true)} type="button">
          {t.enterManually} <Icon name="chevron" size={20} />
        </button>
      </div>

      {sheetOpen && (
        <div className="sheet-backdrop" role="presentation">
          <div aria-modal="true" className="bottom-sheet" role="dialog">
            <span className="drag-handle" />
            <div className="sheet-heading">
              <div>
                <span className="sheet-icon">
                  <Icon name="location" size={26} />
                </span>
                <h2>{t.manualTitle}</h2>
              </div>
              <button aria-label={t.close} onClick={() => setSheetOpen(false)} type="button">
                <Icon name="close" />
              </button>
            </div>
            <div className="picker-list">
              <button onClick={cycleDistrict} type="button">
                <span>{t.state}</span>
                <strong>{location.state}</strong>
                <Icon name="chevron" size={20} />
              </button>
              <button onClick={cycleDistrict} type="button">
                <span>{t.district}</span>
                <strong>{location.district}</strong>
                <Icon name="chevron" size={20} />
              </button>
            </div>
            <PrimaryButton onClick={onContinue}>{t.saveLocation}</PrimaryButton>
          </div>
        </div>
      )}
      <VoiceButton
        label={listening ? t.listening : t.voicePrompt}
        listening={listening}
        onClick={useVoice}
      />
    </section>
  );
}

type Answers = {
  soil: string;
  season: string;
  rain: string;
  water: string;
};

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

function SoilTestSheet({ locale, onClose }: { locale: Locale; onClose: () => void }) {
  const t = I18N_COPY[locale];
  const stepClasses = ["colour-test", "squeeze-test", "ribbon-test"];
  return (
    <div className="sheet-backdrop soil-test-backdrop">
      <div aria-modal="true" className="bottom-sheet soil-test-sheet" role="dialog">
        <span className="drag-handle" />
        <div className="sheet-heading">
          <div>
            <span className="sheet-icon">
              <Icon name="field" size={26} />
            </span>
            <h2>{t.soilTestTitle}</h2>
          </div>
          <button aria-label={t.close} onClick={onClose} type="button">
            <Icon name="close" />
          </button>
        </div>
        <div className="soil-test-steps">
          {t.soilTestSteps.map((item, idx) => (
            <article key={item.title}>
              <span className="test-number">{idx + 1}</span>
              <div className={`test-art ${stepClasses[idx] ?? "colour-test"}`}>
                {idx === 0 ? (
                  <>
                    <i />
                    <i />
                    <i />
                  </>
                ) : (
                  <span />
                )}
              </div>
              <div>
                <strong>{item.title}</strong>
                <p>{item.detail}</p>
              </div>
            </article>
          ))}
        </div>
        <PrimaryButton onClick={onClose}>{t.soilTestAction}</PrimaryButton>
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

function QuestionFlow({
  locale,
  answers,
  setAnswers,
  startStep,
  onBack,
  onReview,
}: {
  locale: Locale;
  answers: Answers;
  setAnswers: (answers: Answers) => void;
  startStep: number;
  onBack: () => void;
  onReview: () => void;
}) {
  const [step, setStep] = useState(startStep);
  const [voiceState, setVoiceState] = useState<VoiceState>("idle");
  const [speaking, setSpeaking] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [voiceNotice, setVoiceNotice] = useState("");
  const [pendingConfirm, setPendingConfirm] = useState<PendingVoiceConfirm | null>(null);
  const [soilHelp, setSoilHelp] = useState(false);
  const [morphKey, setMorphKey] = useState(0);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const recordTimerRef = useRef<number | null>(null);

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

  const uploadAudioForTranscript = async (blob: Blob, ext: string, durationSec: number) => {
    const form = new FormData();
    form.append("audio", blob, `voice.${ext}`);
    form.append("lang", locale);
    form.append("duration_s", durationSec.toFixed(2));
    const resp = await fetch(`${API_BASE}/v1/voice/transcribe`, { method: "POST", body: form });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return (await resp.json()) as {
      transcript: string | null;
      low_confidence: boolean;
      fallback: string | null;
      format_rejected: boolean;
    };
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
        let trRes = await uploadAudioForTranscript(blob, ext, durationSec);
        if (trRes.format_rejected) {
          blob = await convertBlobTo16kMonoWav(blob);
          trRes = await uploadAudioForTranscript(blob, "wav", durationSec);
        }
        if (!trRes.transcript || trRes.fallback === "tiles") {
          setVoiceNotice(t.voiceFallbackTiles);
          setVoiceState("idle");
          return;
        }

        setTranscript(trRes.transcript);
        const undResp = await fetch(`${API_BASE}/v1/understand`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ transcript: trRes.transcript, lang: locale }),
        });
        if (!undResp.ok) {
          setVoiceNotice(t.voiceFallbackTiles);
          setVoiceState("idle");
          return;
        }
        const und = (await undResp.json()) as {
          soil: { value: string } | null;
          season: { value: string } | null;
          rain: { value: string } | null;
          water: { value: string } | null;
          needs_confirmation: boolean;
        };
        const slots: Partial<Answers> = {};
        if (und.soil?.value && ENUM_TO_UI.soil[und.soil.value])
          slots.soil = ENUM_TO_UI.soil[und.soil.value];
        if (und.season?.value && ENUM_TO_UI.season[und.season.value]) {
          slots.season = ENUM_TO_UI.season[und.season.value];
        }
        if (und.rain?.value && ENUM_TO_UI.rain[und.rain.value])
          slots.rain = ENUM_TO_UI.rain[und.rain.value];
        if (und.water?.value && ENUM_TO_UI.water[und.water.value]) {
          slots.water = ENUM_TO_UI.water[und.water.value];
        }

        if (Object.keys(slots).length === 0) {
          setVoiceNotice(t.voiceLowConfidence);
        } else {
          setPendingConfirm({
            slots,
            included: {
              soil: Boolean(slots.soil),
              season: Boolean(slots.season),
              rain: Boolean(slots.rain),
              water: Boolean(slots.water),
            },
            lowConfidence: trRes.low_confidence,
            needsConfirmation: und.needs_confirmation || trRes.low_confidence,
            notice:
              trRes.low_confidence || und.needs_confirmation ? t.voiceLowConfidence : undefined,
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
      setStep(step + 1);
      setTranscript("");
      setVoiceNotice("");
      setPendingConfirm(null);
      setVoiceState("idle");
    }
  };

  const back = () => {
    if (step === 0) onBack();
    else setStep(step - 1);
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
            onClick={next}
            extraClass={!selected ? "is-disabled" : ""}
          >
            {step === 3 ? t.review : t.continue}
          </PrimaryButton>
        </div>
      </div>
      {soilHelp && <SoilTestSheet locale={locale} onClose={() => setSoilHelp(false)} />}
    </section>
  );
}

function ScanFlow({
  locale,
  onBack,
  onParsed,
  onManual,
}: {
  locale: Locale;
  onBack: () => void;
  onParsed: (payload: SoilCardParsePayload) => void;
  onManual: () => void;
}) {
  const t = I18N_COPY[locale];
  const [capturing, setCapturing] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const handleFileChange = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setCapturing(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const resp = await fetch(`${API_BASE}/v1/soil-card/parse?lang=${locale}`, {
        method: "POST",
        body: form,
      });
      if (resp.ok) {
        const parsed = (await resp.json()) as SoilCardParsePayload;
        onParsed(parsed);
        return;
      }
    } catch {
      // Fall back cleanly to manual review when network/vision fails
    } finally {
      setCapturing(false);
    }
    onParsed({
      status: "unavailable",
      fallback: "manual",
      fallback_reason: "network_error",
      n: null,
      p: null,
      k: null,
      ph: null,
      ec: null,
      organic_carbon: null,
      card_recommendations: [],
      recommendations_label: "from your card",
      confidence: 0,
      uncertain_fields: [
        { field: "n", reason: "missing", detail: "Manual entry required" },
        { field: "p", reason: "missing", detail: "Manual entry required" },
        { field: "k", reason: "missing", detail: "Manual entry required" },
        { field: "ph", reason: "missing", detail: "Manual entry required" },
      ],
      source: "Manual fallback",
      fetched_at: new Date().toISOString(),
    });
  };

  return (
    <section className="scan-screen screen">
      <header className="scan-topbar">
        <button aria-label={t.back} onClick={onBack} type="button">
          <Icon name="back" />
        </button>
        <strong>{t.scanTitle}</strong>
        <span />
      </header>
      <div className="camera-stage">
        <div className={`camera-frame ${capturing ? "is-capturing" : ""}`}>
          <i />
          <i />
          <i />
          <i />
          <div className="sample-card">
            <span>{t.scanTitle}</span>
            <b>pH · N · P · K</b>
          </div>
        </div>
        <p>{t.scanInstruction}</p>
      </div>
      <input
        accept="image/*,.pdf"
        aria-label={t.takePhoto}
        capture="environment"
        hidden
        onChange={handleFileChange}
        ref={fileInputRef}
        type="file"
      />
      <div className="scan-actions">
        <PrimaryButton
          disabled={capturing}
          icon="camera"
          onClick={() => fileInputRef.current?.click()}
        >
          {capturing ? t.readingCard : t.takePhoto}
        </PrimaryButton>
        <button onClick={onManual} type="button">
          {t.enterManuallyValues}
        </button>
      </div>
    </section>
  );
}

function SoilCardReview({
  locale,
  parsed,
  initialValues,
  onBack,
  onDone,
}: {
  locale: Locale;
  parsed: SoilCardParsePayload | null;
  initialValues: SoilCardValues | null;
  onBack: () => void;
  onDone: (values: SoilCardValues | null) => void;
}) {
  const t = I18N_COPY[locale];
  const [values, setValues] = useState({
    pH: parsed?.ph != null ? String(parsed.ph) : initialValues ? String(initialValues.ph) : "",
    N: parsed?.n != null ? String(parsed.n) : initialValues ? String(initialValues.n) : "",
    P: parsed?.p != null ? String(parsed.p) : initialValues ? String(initialValues.p) : "",
    K: parsed?.k != null ? String(parsed.k) : initialValues ? String(initialValues.k) : "",
  });
  const uncertainSet = new Set(
    (parsed?.uncertain_fields || []).map((u) => (u.field === "ph" ? "pH" : u.field.toUpperCase())),
  );

  const submit = () => {
    const phNum = Number(values.pH);
    const nNum = Number(values.N);
    const pNum = Number(values.P);
    const kNum = Number(values.K);
    const valid =
      values.pH.trim() !== "" &&
      values.N.trim() !== "" &&
      values.P.trim() !== "" &&
      values.K.trim() !== "" &&
      Number.isFinite(phNum) &&
      phNum >= 3 &&
      phNum <= 10 &&
      Number.isFinite(nNum) &&
      nNum >= 0 &&
      nNum <= 2000 &&
      Number.isFinite(pNum) &&
      pNum >= 0 &&
      pNum <= 500 &&
      Number.isFinite(kNum) &&
      kNum >= 0 &&
      kNum <= 2000;
    onDone(valid ? { n: nNum, p: pNum, k: kNum, ph: phNum } : null);
  };

  return (
    <section className="soil-review-screen screen">
      <header className="scan-topbar">
        <button aria-label={t.back} onClick={onBack} type="button">
          <Icon name="back" />
        </button>
        <strong>{t.checkCardValues}</strong>
        <span />
      </header>
      <div className="soil-review-copy">
        <span className="review-icon">
          <Icon name="check" />
        </span>
        <h1>{parsed?.fallback === "manual" ? t.enterManuallyValues : t.foundValuesTitle}</h1>
        <p>
          {parsed?.fallback === "manual"
            ? t.soilCardManualNote
            : parsed?.uncertain_fields.length
              ? t.soilCardUncertainHint
              : t.foundValuesHint}
        </p>
      </div>
      <div className="nutrient-grid">
        {(Object.keys(values) as Array<keyof typeof values>).map((item) => (
          <label className={uncertainSet.has(item) ? "is-uncertain" : ""} key={item}>
            <span>
              {item === "pH" ? t.soilPh : item}
              {uncertainSet.has(item) ? " *" : ""}
            </span>
            <input
              aria-label={item}
              inputMode="decimal"
              onChange={(event) => setValues({ ...values, [item]: event.target.value })}
              placeholder="--"
              value={values[item]}
            />
            <small>{item === "pH" ? t.acidity : "kg/ha"}</small>
          </label>
        ))}
      </div>
      {parsed && (parsed.ec != null || parsed.organic_carbon != null) && (
        <p className="provenance-meta">
          {t.soilCardOptionalStats
            .replace("{ec}", parsed.ec != null ? String(parsed.ec) : "--")
            .replace("{oc}", parsed.organic_carbon != null ? String(parsed.organic_carbon) : "--")}
        </p>
      )}
      {parsed && parsed.card_recommendations.length > 0 && (
        <div className="soil-card-printed-advice">
          <strong>{t.soilCardFromYourCard}</strong>
          <ul>
            {parsed.card_recommendations.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}
      <div className="soil-review-action">
        <PrimaryButton onClick={submit}>{t.looksRight}</PrimaryButton>
      </div>
    </section>
  );
}

function AnswerReview({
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

type CropResult = {
  name: string;
  local: Record<Locale, string>;
  tone: string;
  score: number;
  fit: string;
  reason: string;
  facts: Array<{ icon: IconName; label: string; value: string }>;
  why: string[];
  warning: string;
  sowing: [number, number];
  water: string;
  duration: string;
  risk: string;
  rules_version?: string;
  sources?: string[];
};

type RecommendPayload = {
  recommendations: CropResult[];
  improve: string[];
  no_strong_match: boolean;
  rules_version: string;
  sources: string[];
};

function CropIllustration({ crop }: { crop: CropResult }) {
  return (
    <svg
      className={`result-crop-art art-${crop.name.toLowerCase()}`}
      viewBox="0 0 240 280"
      aria-hidden="true"
    >
      <path
        className="plant-stem"
        d="M118 262V72M116 128 69 98M120 163l55-40M117 200l-58-35M121 226l53-34"
      />
      <path className="plant-leaf" d="M111 129C76 131 62 116 62 92c31-2 48 11 49 37Z" />
      <path className="plant-leaf" d="M125 164c37 1 54-17 56-47-34 0-54 16-56 47Z" />
      <path className="plant-leaf" d="M110 202c-36 1-51-14-53-42 31-1 49 13 53 42Z" />
      <path className="plant-leaf" d="M126 228c34 1 50-15 52-42-31 0-49 14-52 42Z" />
      {crop.name === "Cotton" ? (
        <>
          <circle className="crop-fruit light-fruit" cx="117" cy="58" r="28" />
          <path className="fruit-line" d="M117 31v54M90 58h54M98 39l39 38M137 39 98 77" />
        </>
      ) : crop.name === "Jowar" ? (
        <path className="crop-fruit grain-head" d="M115 18c-30 12-31 47 2 65 32-19 31-54-2-65Z" />
      ) : (
        <>
          <path className="crop-fruit pod" d="M86 72c-20 7-26 26-13 42 20-6 29-25 13-42Z" />
          <path className="crop-fruit pod" d="M161 85c20 7 26 26 13 42-20-6-29-25-13-42Z" />
          <circle className="seed-dot" cx="80" cy="94" r="4" />
          <circle className="seed-dot" cx="168" cy="106" r="4" />
        </>
      )}
      <path className="ground-line" d="M54 263h128" />
    </svg>
  );
}

function ResultFit({ crop, active }: { crop: CropResult; active: boolean }) {
  return (
    <div className="result-fit">
      <div>
        <strong>{crop.fit}</strong>
        <span>{crop.score}/5</span>
      </div>
      <div className={`result-furrows ${active ? "is-growing" : ""}`}>
        {[1, 2, 3, 4, 5].map((row) => (
          <span className={row <= crop.score ? "is-filled" : ""} key={row}>
            <i />
            <i />
            <i />
          </span>
        ))}
      </div>
    </div>
  );
}

function WhySheet({
  locale,
  crop,
  open,
  onToggle,
  onOpenMandi,
  onOpenPlanner,
  onOpenAsk,
}: {
  locale: Locale;
  crop: CropResult;
  open: boolean;
  onToggle: () => void;
  onOpenMandi: () => void;
  onOpenPlanner: () => void;
  onOpenAsk: () => void;
}) {
  const t = I18N_COPY[locale];
  const months = t.months;
  const [dragStart, setDragStart] = useState<number | null>(null);
  return (
    <div
      className={`why-sheet ${open ? "is-open" : ""}`}
      onTouchEnd={(event) => {
        if (dragStart === null) return;
        const distance = event.changedTouches[0].clientY - dragStart;
        if ((!open && distance < -35) || (open && distance > 35)) onToggle();
        setDragStart(null);
      }}
      onTouchStart={(event) => setDragStart(event.touches[0].clientY)}
    >
      <button aria-expanded={open} className="why-handle" onClick={onToggle} type="button">
        <span />
        <div>
          <strong>{t.whyThisCrop}</strong>
          <small>{open ? t.whySwipeClose : t.whyPullOpen}</small>
        </div>
        <Icon name={open ? "close" : "chevron"} />
      </button>
      <div className="why-content">
        <div className="why-points">
          {crop.why.map((reason, index) => (
            <p key={reason}>
              <span>{index + 1}</span>
              {reason}
            </p>
          ))}
        </div>
        <div className="watch-block">
          <Icon name="alert" />
          <div>
            <strong>{t.watchOutFor}</strong>
            <p>{crop.warning}</p>
          </div>
        </div>
        <div className="sowing-timeline">
          <div>
            <strong>{t.sowingWindow}</strong>
            <span>{crop.facts[0]?.value ?? ""}</span>
          </div>
          <div className="month-track">
            {months.map((month, index) => (
              <span
                className={index >= crop.sowing[0] && index <= crop.sowing[1] ? "is-active" : ""}
                key={month}
              >
                {month}
              </span>
            ))}
          </div>
        </div>
        <div className="expert-block">
          <h3>{t.askExpert}</h3>
          <a href="tel:18001801551">
            <span>
              <Icon name="phone" />
            </span>
            <div>
              <strong>{t.kisanCallCentre}</strong>
              <small>{t.kisanHelplineNote}</small>
            </div>
            <Icon name="chevron" />
          </a>
          <button onClick={onOpenAsk} type="button">
            <span>
              <Icon name="mic" />
            </span>
            <div>
              <strong>{t.askAdvisorTitle}</strong>
              <small>{t.askAdvisorHint}</small>
            </div>
            <Icon name="chevron" />
          </button>
          <button onClick={onOpenPlanner} type="button">
            <span>
              <Icon name="calendar" />
            </span>
            <div>
              <strong>{t.plannerTitle}</strong>
              <small>{t.plannerHint}</small>
            </div>
            <Icon name="chevron" />
          </button>
          <button onClick={onOpenMandi} type="button">
            <span>
              <Icon name="sprout" />
            </span>
            <div>
              <strong>{t.mandiTitle}</strong>
              <small>{t.mandiHint}</small>
            </div>
            <Icon name="chevron" />
          </button>
          <button
            onClick={() => window.open("https://kvk.icar.gov.in/", "_blank", "noopener,noreferrer")}
            type="button"
          >
            <span>
              <Icon name="location" />
            </span>
            <div>
              <strong>{t.nearestKvk}</strong>
              <small>{t.findNearestCentre}</small>
            </div>
            <Icon name="chevron" />
          </button>
        </div>
      </div>
    </div>
  );
}

function CompareSheet({
  locale,
  crops,
  onClose,
}: {
  locale: Locale;
  crops: CropResult[];
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  const rows: Array<{ label: string; key: keyof CropResult; best: number[] }> = [
    { label: t.compareRows.fit, key: "fit", best: [0] },
    { label: t.compareRows.water, key: "water", best: [0, 1] },
    { label: t.compareRows.duration, key: "duration", best: [1] },
    { label: t.compareRows.risk, key: "risk", best: [0] },
  ];
  return (
    <div className="sheet-backdrop result-backdrop">
      <div aria-modal="true" className="bottom-sheet compare-sheet" role="dialog">
        <span className="drag-handle" />
        <div className="sheet-heading">
          <div>
            <span className="sheet-icon">
              <Icon name="field" />
            </span>
            <h2>{t.compareTop3}</h2>
          </div>
          <button aria-label={t.close} onClick={onClose} type="button">
            <Icon name="close" />
          </button>
        </div>
        <div className="compare-table">
          <div className="compare-head">
            <span />
            {crops.map((crop) => (
              <strong className={crop.tone} key={crop.name}>
                {crop.local[locale] || crop.name}
              </strong>
            ))}
          </div>
          {rows.map((row) => (
            <div className="compare-row" key={row.label}>
              <strong>{row.label}</strong>
              {crops.map((crop, index) => (
                <span key={crop.name}>
                  {String(crop[row.key])}
                  {row.best.includes(index) && <b>{t.best}</b>}
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function ShareSheet({
  locale,
  crop,
  answers,
  onClose,
}: {
  locale: Locale;
  crop: CropResult;
  answers: Answers;
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  const cropDisplay = crop.local[locale] || crop.name;
  const send = async () => {
    let message = t.shareMessageTemplate
      .replace("{crop}", cropDisplay)
      .replace("{fit}", crop.fit.toLowerCase())
      .replace("{soil}", answers.soil)
      .replace("{season}", answers.season)
      .replace("{rain}", answers.rain)
      .replace("{water}", answers.water);
    try {
      const fitNum = Math.max(1, Math.min(5, Math.round(crop.score || 4)));
      const qs = new URLSearchParams({
        crop_id: crop.name.toLowerCase(),
        fit: String(fitNum),
        soil: answers.soil || "black",
        season: answers.season || "kharif",
        rain: answers.rain || "medium",
        water: answers.water || "rainfed",
        lang: locale,
      });
      const r = await fetch(`${API_BASE}/v1/share/text?${qs.toString()}`);
      if (r.ok) {
        const body = (await r.json()) as { text?: string };
        if (body.text) message = body.text;
      }
    } catch {
      // Keep client-side localized template when offline.
    }
    const canvas = document.createElement("canvas");
    canvas.width = 1080;
    canvas.height = 1080;
    const context = canvas.getContext("2d");
    if (context) {
      const styles = getComputedStyle(document.documentElement);
      context.fillStyle = styles.getPropertyValue(
        crop.name === "Tur" ? "--marigold" : crop.name === "Jowar" ? "--bougainvillea" : "--cyan",
      );
      context.fillRect(0, 0, 1080, 1080);
      context.fillStyle = styles.getPropertyValue("--ink");
      context.font = "800 110px sans-serif";
      context.fillText(crop.name, 90, 200);
      context.font = "700 44px sans-serif";
      context.fillText(crop.fit, 90, 290);
      context.font = "500 38px sans-serif";
      context.fillText(`${answers.soil} · ${answers.season}`, 90, 760);
      context.fillText(`${answers.rain} rain · ${answers.water}`, 90, 820);
      context.font = "700 42px sans-serif";
      context.fillText(t.appTitle, 90, 960);
      const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
      if (
        blob &&
        navigator.share &&
        navigator.canShare?.({
          files: [new File([blob], `${crop.name}-crop-advisor.png`, { type: "image/png" })],
        })
      ) {
        await navigator.share({
          files: [new File([blob], `${crop.name}-crop-advisor.png`, { type: "image/png" })],
          text: message,
        });
        return;
      }
    }
    window.open(
      `https://wa.me/?text=${encodeURIComponent(message)}`,
      "_blank",
      "noopener,noreferrer",
    );
  };

  return (
    <div className="sheet-backdrop result-backdrop">
      <div aria-modal="true" className="bottom-sheet share-sheet" role="dialog">
        <span className="drag-handle" />
        <div className="sheet-heading">
          <div>
            <span className="sheet-icon">
              <Icon name="share" />
            </span>
            <h2>{t.shareYourMatch}</h2>
          </div>
          <button aria-label={t.close} onClick={onClose} type="button">
            <Icon name="close" />
          </button>
        </div>
        <div className={`share-card ${crop.tone}`}>
          <Logo label={t.appTitle} />
          <div>
            <span>{t.bestCropMatch}</span>
            <h3>{cropDisplay}</h3>
            <strong>{crop.fit}</strong>
          </div>
          <CropIllustration crop={crop} />
          <p>
            {answers.soil} · {answers.season} · {answers.rain} · {answers.water}
          </p>
        </div>
        <PrimaryButton icon="share" onClick={send}>
          {t.sendOnWhatsApp}
        </PrimaryButton>
      </div>
    </div>
  );
}

function NoStrongMatch({
  locale,
  crops,
  improve,
}: {
  locale: Locale;
  crops: CropResult[];
  improve: string[];
}) {
  const t = I18N_COPY[locale];
  return (
    <section className="no-match-screen screen">
      <span className="review-icon">
        <Icon name="field" />
      </span>
      <h1>{t.noStrongMatchTitle}</h1>
      <p>{t.noStrongMatchHint}</p>
      <div className="closest-crops">
        {crops.slice(0, 2).map((crop) => (
          <strong className={crop.tone} key={crop.name}>
            {crop.local[locale] || crop.name}
          </strong>
        ))}
      </div>
      <h2>{t.whatWouldImprove}</h2>
      <div className="improve-chips">
        {improve.map((hint) => (
          <span key={hint}>
            <Icon name="sprout" /> {hint}
          </span>
        ))}
      </div>
    </section>
  );
}

function Results({
  locale,
  answers,
  location,
  soilCard,
  onOpenPlanner,
  onOpenAsk,
}: {
  locale: Locale;
  answers: Answers;
  location: FieldLocation;
  soilCard: SoilCardValues | null;
  onOpenPlanner: (cropId: string) => void;
  onOpenAsk: () => void;
}) {
  const t = I18N_COPY[locale];
  const [data, setData] = useState<RecommendPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [retryKey, setRetryKey] = useState(0);
  const [active, setActive] = useState(0);
  const [whyOpen, setWhyOpen] = useState(false);
  const [compareOpen, setCompareOpen] = useState(false);
  const [shareOpen, setShareOpen] = useState(false);
  const [mandiCrop, setMandiCrop] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [touchStart, setTouchStart] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setFailed(false);
    fetch(`${API_BASE}/v1/recommend`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        soil: SOIL_UI_TO_ENUM[answers.soil] || "black",
        season: SEASON_UI_TO_ENUM[answers.season] || "kharif",
        rain: RAIN_UI_TO_ENUM[answers.rain] || "medium",
        water: WATER_UI_TO_ENUM[answers.water] || "rainfed",
        ...(soilCard ? { soil_card: soilCard } : {}),
        locale,
      }),
    })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<RecommendPayload>;
      })
      .then((payload) => {
        if (!cancelled) {
          setData(payload);
          setActive(0);
          setLoading(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setFailed(true);
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [answers.soil, answers.season, answers.rain, answers.water, locale, retryKey]);

  if (loading) {
    return <ActionLoading label={t.loadingResults} safeNote={t.loadingWorkSafe} />;
  }

  if (failed || !data || data.recommendations.length === 0) {
    return (
      <section className="no-match-screen screen">
        <span className="review-icon">
          <Icon name="alert" />
        </span>
        <h1>{t.resultsUnavailable}</h1>
        <PrimaryButton onClick={() => setRetryKey((k) => k + 1)}>{t.retry}</PrimaryButton>
      </section>
    );
  }

  const crops = data.recommendations;
  if (data.no_strong_match) {
    return <NoStrongMatch crops={crops} improve={data.improve} locale={locale} />;
  }

  const crop = crops[Math.min(active, crops.length - 1)];

  const move = (direction: number) => {
    setActive((current) => Math.max(0, Math.min(crops.length - 1, current + direction)));
    setWhyOpen(false);
  };

  return (
    <section
      className={`results-screen screen ${crop.tone}`}
      onTouchEnd={(event) => {
        if (touchStart === null) return;
        const distance = event.changedTouches[0].clientX - touchStart;
        if (Math.abs(distance) > 45) move(distance < 0 ? 1 : -1);
        setTouchStart(null);
      }}
      onTouchStart={(event) => setTouchStart(event.touches[0].clientX)}
    >
      <div className="result-pattern" />
      <header className="result-topbar">
        <span className="rank-pill">{t.rankMatch.replace("{rank}", String(active + 1))}</span>
        <div>
          <button
            aria-label={t.listen}
            className={speaking ? "is-speaking" : ""}
            onClick={() => {
              setSpeaking(true);
              void speakText(
                `${crop.local[locale] || crop.name}. ${crop.fit}. ${crop.reason}`,
                locale,
                () => setSpeaking(false),
              );
            }}
            type="button"
          >
            <Icon name="speaker" />
            <span>{t.listen}</span>
          </button>
          <button
            aria-label={saved ? t.saved : t.save}
            className={saved ? "is-saved" : ""}
            onClick={() => setSaved(!saved)}
            type="button"
          >
            <Icon name={saved ? "check" : "save"} />
            <span>{saved ? t.saved : t.save}</span>
          </button>
          <button aria-label={t.share} onClick={() => setShareOpen(true)} type="button">
            <Icon name="share" />
            <span>{t.share}</span>
          </button>
        </div>
      </header>

      <div className="poster-stage" key={crop.name}>
        <div className="crop-title">
          <span>{crop.local[locale] || crop.name}</span>
          <h1>{crop.name}</h1>
          {locale !== "en" && <small>{crop.local.en}</small>}
        </div>
        <CropIllustration crop={crop} />
        <div className="poster-info">
          <ResultFit active crop={crop} />
          <p>{crop.reason}</p>
          <div className="fact-row">
            {crop.facts.map((fact) => (
              <span key={fact.label}>
                <Icon name={fact.icon} size={18} />
                <small>{fact.label}</small>
                <strong>{fact.value}</strong>
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="result-navigation">
        <button className="compare-button" onClick={() => setCompareOpen(true)} type="button">
          {t.compareAll3}
        </button>
        <div className="crop-pager" aria-label={t.appTitle}>
          {crops.map((item, index) => (
            <button
              aria-label={item.name}
              aria-pressed={active === index}
              className={item.tone}
              key={item.name}
              onClick={() => setActive(index)}
              type="button"
            >
              <Icon name="sprout" size={18} />
            </button>
          ))}
        </div>
      </div>

      <WhySheet
        crop={crop}
        locale={locale}
        onOpenAsk={onOpenAsk}
        onOpenMandi={() => setMandiCrop(crop.name.toLowerCase())}
        onOpenPlanner={() => onOpenPlanner(crop.name.toLowerCase())}
        onToggle={() => setWhyOpen(!whyOpen)}
        open={whyOpen}
      />
      {mandiCrop && (
        <MandiSheet
          initialCommodity={mandiCrop}
          locale={locale}
          location={location}
          onClose={() => setMandiCrop(null)}
        />
      )}
      {compareOpen && (
        <CompareSheet crops={crops} locale={locale} onClose={() => setCompareOpen(false)} />
      )}
      {shareOpen && (
        <ShareSheet
          answers={answers}
          crop={crop}
          locale={locale}
          onClose={() => setShareOpen(false)}
        />
      )}
    </section>
  );
}

type SavedField = {
  id: number | string;
  name: string;
  soil: string;
  tone: string;
  result: string;
  date: string;
  cropId?: string;
  season?: string;
  checkIn?: { answer: string; note: string; date: string };
};

function InnerHeader({
  title,
  backLabel = "Back",
  onBack,
  action,
}: {
  title: string;
  backLabel?: string;
  onBack: () => void;
  action?: ReactNode;
}) {
  return (
    <header className="inner-header">
      <button aria-label={backLabel} onClick={onBack} type="button">
        <Icon name="back" />
      </button>
      <strong>{title}</strong>
      <div>{action}</div>
    </header>
  );
}

function StickerToast({ message, kind }: { message: string; kind: "tick" | "cross" }) {
  return (
    <div className={`sticker-toast toast-${kind}`} role="status">
      <span>
        <Icon name={kind === "tick" ? "check" : "close"} size={20} />
      </span>
      <strong>{message}</strong>
    </div>
  );
}

function ActionLoading({
  label,
  safeNote = "Your work is safe on this phone.",
}: {
  label: string;
  safeNote?: string;
}) {
  return (
    <div className="action-loading" role="status">
      <div className="loading-field">
        <span>
          <i />
          <i />
          <i />
        </span>
        <span>
          <i />
          <i />
          <i />
        </span>
        <span>
          <i />
          <i />
          <i />
        </span>
      </div>
      <strong>{label}</strong>
      <small>{safeNote}</small>
    </div>
  );
}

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

function MyFields({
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

function SeasonCheckIn({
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
      window.setTimeout(() => {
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
            void fetch(`${API_BASE}/v1/feedback`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                anonymous_id: getAnonymousId(),
                rating,
                helpful: selectedChoice?.key !== "bad",
                crop_id: field.cropId || null,
                lang: locale,
                category: "recommendation",
              }),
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

function HowItWorks({ locale, onBack }: { locale: Locale; onBack: () => void }) {
  const t = I18N_COPY[locale];
  const diagramIcons: IconName[] = ["field", "gear", "sprout"];
  const sectionClasses = ["how-rules", "how-model", "how-data", "how-guidance"];
  return (
    <section className="how-screen screen">
      <InnerHeader backLabel={t.back} onBack={onBack} title={t.howItWorksTitle} />
      <div className="how-hero">
        <span className="hero-kicker">
          <Icon name="sprout" size={18} /> {t.howItWorksKicker}
        </span>
        <h1>{t.howItWorksHeadline}</h1>
        <p>{t.howItWorksIntro}</p>
      </div>
      <div className="folk-diagram">
        {t.howDiagram.map((stepItem, idx) => (
          <Fragment key={stepItem.title}>
            {idx > 0 && (
              <i>
                <Icon name="arrow" />
              </i>
            )}
            <div>
              <span>
                <Icon name={diagramIcons[idx] ?? "sprout"} />
              </span>
              <strong>{stepItem.title}</strong>
              <small>{stepItem.detail}</small>
            </div>
          </Fragment>
        ))}
      </div>
      <div className="how-sections">
        {t.howSections.map((sec, idx) => (
          <article className={sectionClasses[idx] ?? "how-rules"} key={sec.title}>
            <span>{idx + 1}</span>
            <div>
              <h2>{sec.title}</h2>
              <p>{sec.body}</p>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

function BigSwitch({
  checked,
  label,
  detail,
  onChange,
}: {
  checked: boolean;
  label: string;
  detail: string;
  onChange: () => void;
}) {
  return (
    <button aria-pressed={checked} className="big-switch-row" onClick={onChange} type="button">
      <span>
        <strong>{label}</strong>
        <small>{detail}</small>
      </span>
      <i>
        <b />
      </i>
    </button>
  );
}

function SettingsScreen({
  locale,
  voiceOn,
  textSize,
  highContrast,
  dataSaver,
  onBack,
  onLanguage,
  onVoice,
  onTextSize,
  onContrast,
  onDataSaver,
  onClear,
  onHow,
  onStates,
}: {
  locale: Locale;
  voiceOn: boolean;
  textSize: number;
  highContrast: boolean;
  dataSaver: boolean;
  onBack: () => void;
  onLanguage: () => void;
  onVoice: () => void;
  onTextSize: (value: number) => void;
  onContrast: () => void;
  onDataSaver: () => void;
  onClear: () => void;
  onHow: () => void;
  onStates: () => void;
}) {
  const t = I18N_COPY[locale];
  const language = LANGUAGE_TILES.find((item) => item.locale === locale)?.label ?? "English";
  const [pushStatus, setPushStatus] = useState<PushStatusPayload | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch(`${API_BASE}/v1/push/status`)
      .then((r) => (r.ok ? (r.json() as Promise<PushStatusPayload>) : null))
      .then((payload) => {
        if (!cancelled && payload) setPushStatus(payload);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <section className="settings-screen screen">
      <InnerHeader backLabel={t.back} onBack={onBack} title={t.settings} />
      <div className="settings-content">
        <section className="settings-group">
          <h2>{t.languageAndAccess}</h2>
          <button className="settings-link" onClick={onLanguage} type="button">
            <span className="settings-icon">
              <Icon name="language" />
            </span>
            <span>
              <strong>{t.languageLabel}</strong>
              <small>{language}</small>
            </span>
            <Icon name="chevron" />
          </button>
          <BigSwitch
            checked={voiceOn}
            detail={t.voiceControlsDetail}
            label={t.voiceControls}
            onChange={onVoice}
          />
          <div className="text-size-setting">
            <div>
              <strong>{t.textSize}</strong>
              <small>{t.textSizeDetail}</small>
            </div>
            <div>
              {[0, 1, 2].map((size) => (
                <button
                  aria-label={`${t.textSize} ${size + 1}`}
                  aria-pressed={textSize === size}
                  key={size}
                  onClick={() => onTextSize(size)}
                  type="button"
                >
                  A
                </button>
              ))}
            </div>
          </div>
          <BigSwitch
            checked={highContrast}
            detail={t.highContrastDetail}
            label={t.highContrast}
            onChange={onContrast}
          />
        </section>
        <section className="settings-group">
          <h2>{t.data}</h2>
          <BigSwitch
            checked={dataSaver}
            detail={t.dataSaverDetail}
            label={t.dataSaver}
            onChange={onDataSaver}
          />
          <button className="settings-link" onClick={onClear} type="button">
            <span className="settings-icon chilli-icon">
              <Icon name="trash" />
            </span>
            <span>
              <strong>{t.clearData}</strong>
              <small>{t.clearDataDetail}</small>
            </span>
            <Icon name="chevron" />
          </button>
          {pushStatus && (
            <div className="push-status-card" role="note">
              <strong>{t.pushTitle}</strong>
              <p>{pushStatus.push_enabled ? t.pushEnabledStatus : t.pushDisabledStatus}</p>
              <small>{pushStatus.ios_pwa_note}</small>
            </div>
          )}
        </section>
        <section className="settings-group">
          <h2>{t.aboutApp}</h2>
          <button className="settings-link" onClick={onHow} type="button">
            <span className="settings-icon">
              <Icon name="eye" />
            </span>
            <span>
              <strong>{t.howSuggestionsWork}</strong>
              <small>{t.howSuggestionsDetail}</small>
            </span>
            <Icon name="chevron" />
          </button>
          <button className="settings-link" onClick={onStates} type="button">
            <span className="settings-icon">
              <Icon name="wifi" />
            </span>
            <span>
              <strong>{t.connectionPermissions}</strong>
              <small>{t.connectionPermissionsDetail}</small>
            </span>
            <Icon name="chevron" />
          </button>
        </section>
      </div>
    </section>
  );
}

function SystemStates({
  locale,
  onBack,
  onOpenFields,
  onOpenLocation,
  onOpenQuestions,
  onOpenSoilReview,
  onNotify,
}: {
  locale: Locale;
  onBack: () => void;
  onOpenFields: () => void;
  onOpenLocation: () => void;
  onOpenQuestions: () => void;
  onOpenSoilReview: () => void;
  onNotify: (message: string, kind?: "tick" | "cross") => void;
}) {
  const t = I18N_COPY[locale];
  const [pendingAction, setPendingAction] = useState("");
  const [installOpen, setInstallOpen] = useState(false);
  const states = t.systemStateCards;

  const actOnState = async (id: string) => {
    if (id === "offline") return onOpenFields();
    if (id === "location-off") return onOpenLocation();
    if (id === "mic-blocked") return onOpenQuestions();
    if (id === "camera-blocked") return onOpenSoilReview();
    if (id === "install") {
      setInstallOpen(true);
      return;
    }
    setPendingAction(id);
    try {
      if (id === "update") {
        const reg = await navigator.serviceWorker?.getRegistration();
        await reg?.update();
        onNotify(t.updated);
      } else {
        const resp = await fetch(`${API_BASE}/ready`);
        onNotify(resp.ok ? t.connected : t.resultsUnavailable, resp.ok ? "tick" : "cross");
      }
    } catch {
      onNotify(t.resultsUnavailable, "cross");
    } finally {
      setPendingAction("");
    }
  };

  return (
    <section className="states-screen screen">
      <InnerHeader backLabel={t.back} onBack={onBack} title={t.systemMessagesTitle} />
      <div className="states-intro">
        <h1>{t.systemMessagesHeadline}</h1>
        <p>{t.systemMessagesIntro}</p>
      </div>
      <div className="loading-state-grid">
        <article>
          <div className="loading-field compact-loading">
            <span>
              <i />
              <i />
              <i />
            </span>
            <span>
              <i />
              <i />
              <i />
            </span>
          </div>
          <div>
            <h2>{t.checkingRainfallTitle}</h2>
            <p>{t.checkingRainfallDetail}</p>
          </div>
        </article>
        <article>
          <div className="loading-seed">
            <Icon name="sprout" />
          </div>
          <div>
            <h2>{t.savingOnPhoneTitle}</h2>
            <p>{t.savingOnPhoneDetail}</p>
          </div>
        </article>
      </div>
      <div className="state-card-list">
        {states.map((state) => (
          <article className={`system-state-card ${state.tone}`} key={state.id}>
            <span>
              <Icon name={state.icon as IconName} size={28} />
            </span>
            <div>
              <h2>{state.title}</h2>
              <p>{state.copy}</p>
            </div>
            <button
              disabled={pendingAction === state.id}
              onClick={() => actOnState(state.id)}
              type="button"
            >
              {pendingAction === state.id ? t.working : state.action}{" "}
              <Icon name="arrow" size={19} />
            </button>
          </article>
        ))}
      </div>
      <div className="toast-specimens">
        <h2>{t.stickerConfirmations}</h2>
        <StickerToast kind="tick" message={t.saved} />
        <StickerToast kind="cross" message={t.notSaved} />
      </div>
      {installOpen && (
        <div className="sheet-backdrop">
          <div aria-modal="true" className="bottom-sheet install-sheet" role="dialog">
            <span className="drag-handle" />
            <div className="sheet-heading">
              <div>
                <span className="sheet-icon">
                  <Icon name="download" />
                </span>
                <h2>{t.installAppTitle}</h2>
              </div>
              <button aria-label={t.close} onClick={() => setInstallOpen(false)} type="button">
                <Icon name="close" />
              </button>
            </div>
            <div className="install-steps">
              {t.installSteps.map((stepText, idx) => (
                <p key={stepText}>
                  <span>{idx + 1}</span>
                  {stepText}
                </p>
              ))}
            </div>
            <PrimaryButton onClick={() => setInstallOpen(false)}>{t.gotIt}</PrimaryButton>
          </div>
        </div>
      )}
    </section>
  );
}

function AdvisorDaysSheet({
  locale,
  daysData,
  onClose,
}: {
  locale: Locale;
  daysData: AdvisorDaysPayload | null;
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  return (
    <div className="sheet-backdrop" role="presentation">
      <div aria-modal="true" className="bottom-sheet info-sheet-scroll" role="dialog">
        <span className="drag-handle" />
        <div className="sheet-heading">
          <div>
            <span className="sheet-icon">
              <Icon name="calendar" size={26} />
            </span>
            <h2>{t.daysAdvisorTitle}</h2>
          </div>
          <button aria-label={t.close} onClick={onClose} type="button">
            <Icon name="close" />
          </button>
        </div>
        {!daysData || daysData.status !== "ok" ? (
          <p className="provenance-meta">{t.weatherUnavailable}</p>
        ) : (
          <>
            <div className="days-sheet-list">
              {daysData.days.map((day) => (
                <article className="day-rule-card" key={day.date}>
                  <header>
                    <strong>{day.date}</strong>
                    <small>
                      {day.precipitation_sum_mm ?? 0} mm · {day.temp_max_c ?? "--"} C ·{" "}
                      {day.wind_speed_max_kmh ?? "--"} km/h
                    </small>
                  </header>
                  <div className="day-actions-grid">
                    {day.activities.map((act) => (
                      <div className="day-action-row" key={act.action}>
                        <span>
                          <strong>{t.dayActions[act.action]}:</strong> {act.reason}
                        </span>
                        <span className={`status-badge status-${act.status}`}>
                          {t.dayStatuses[act.status]}
                        </span>
                      </div>
                    ))}
                  </div>
                  {day.alerts.map((al) => (
                    <div className="alert-pill" key={`${day.date}-${al.code}`}>
                      {al.message}
                    </div>
                  ))}
                </article>
              ))}
            </div>
            <p className="provenance-meta">
              {t.provenanceLine
                .replace("{source}", daysData.source)
                .replace("{time}", daysData.fetched_at)}{" "}
              ·{" "}
              {daysData.cached
                ? t.cacheAgeNote.replace("{age}", String(daysData.cache_age_seconds))
                : t.liveNote}
            </p>
            <p className="provenance-meta">
              {t.thresholdsNote
                .replace("{verification}", daysData.thresholds_verification)
                .replace("{source}", daysData.thresholds_source)}
            </p>
          </>
        )}
      </div>
    </div>
  );
}

function MandiSheet({
  locale,
  location,
  initialCommodity = "tur",
  onClose,
}: {
  locale: Locale;
  location: FieldLocation;
  initialCommodity?: string;
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  const crops = ["tur", "rice", "jowar", "ragi", "maize", "cotton", "groundnut", "sugarcane"];
  const [commodity, setCommodity] = useState(initialCommodity);
  const [data, setData] = useState<MandiPayload | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    const params = new URLSearchParams({
      state: location.state,
      district: location.district,
      commodity,
      lat: String(location.lat),
      lon: String(location.lon),
      locale,
    });
    fetch(`${API_BASE}/v1/mandi/prices?${params.toString()}`)
      .then((r) => (r.ok ? (r.json() as Promise<MandiPayload>) : Promise.reject(new Error("HTTP"))))
      .then((payload) => {
        if (!cancelled) {
          setData(payload);
          setLoading(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setData(null);
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [location.state, location.district, location.lat, location.lon, commodity, locale]);

  return (
    <div className="sheet-backdrop" role="presentation">
      <div aria-modal="true" className="bottom-sheet info-sheet-scroll" role="dialog">
        <span className="drag-handle" />
        <div className="sheet-heading">
          <div>
            <span className="sheet-icon">
              <Icon name="sprout" size={26} />
            </span>
            <h2>{t.mandiTitle}</h2>
          </div>
          <button aria-label={t.close} onClick={onClose} type="button">
            <Icon name="close" />
          </button>
        </div>
        <p className="provenance-meta">{t.mandiRankingNote}</p>
        <div className="voice-confirm-chips">
          {crops.map((c) => (
            <button
              aria-pressed={commodity === c}
              className="voice-chip"
              key={c}
              onClick={() => setCommodity(c)}
              type="button"
            >
              {c.toUpperCase()}
            </button>
          ))}
        </div>
        {data?.msp && (
          <div className="msp-banner">
            <div>
              {t.mspReference
                .replace("{type}", data.msp.price_type)
                .replace("{year}", data.msp.year)
                .replace("{price}", String(data.msp.msp))}
            </div>
            <small>
              {data.msp.verification} · {data.msp.source_url}
            </small>
          </div>
        )}
        {loading && <p>{t.mandiLoading}</p>}
        {!loading && (!data || data.status === "unavailable") && (
          <p className="provenance-meta">{t.mandiUnavailable}</p>
        )}
        {!loading && data?.status === "empty" && <p className="provenance-meta">{t.mandiEmpty}</p>}
        {!loading && data?.status === "ok" && (
          <div className="mandi-list">
            {data.records.slice(0, 10).map((rec, idx) => (
              <article className="mandi-card" key={`${rec.market}-${rec.variety}-${idx}`}>
                <header>
                  <strong>
                    {rec.market} ({rec.district})
                  </strong>
                  <span className="status-badge status-good">{rec.price_label}</span>
                </header>
                <div>
                  <strong>
                    {t.mandiModal.replace("{price}", String(rec.modal_price ?? "--"))}
                  </strong>{" "}
                  ·{" "}
                  <span>
                    {t.mandiRange
                      .replace("{min}", String(rec.min_price ?? "--"))
                      .replace("{max}", String(rec.max_price ?? "--"))}
                  </span>
                </div>
                <small className="provenance-meta">
                  {t.mandiArrival}: {rec.arrival_date} · {rec.commodity} ({rec.variety || "-"})
                  {rec.distance_km !== null ? ` · ${rec.distance_km} km` : ""}
                </small>
              </article>
            ))}
          </div>
        )}
        {data && (
          <p className="provenance-meta">
            {data.trend_note} ·{" "}
            {t.provenanceLine.replace("{source}", data.source).replace("{time}", data.fetched_at)}
          </p>
        )}
      </div>
    </div>
  );
}

function PlannerSheet({
  locale,
  location,
  cropId,
  season,
  onClose,
}: {
  locale: Locale;
  location: FieldLocation;
  cropId: string;
  season: string;
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  const [selectedCrop, setSelectedCrop] = useState(cropId || "ragi");
  const [plan, setPlan] = useState<PlannerPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);

  const seasonEnum = SEASON_UI_TO_ENUM[season] || season.toLowerCase() || "kharif";

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetch(
      `${API_BASE}/v1/planner?crop_id=${encodeURIComponent(selectedCrop)}&season=${encodeURIComponent(seasonEnum)}&lat=${location.lat}&lon=${location.lon}&lang=${locale}`,
    )
      .then((r) => (r.ok ? (r.json() as Promise<PlannerPayload>) : null))
      .then((payload) => {
        if (!cancelled) {
          setPlan(payload);
          setLoading(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setPlan(null);
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [selectedCrop, seasonEnum, location.lat, location.lon, locale]);

  const downloadIcs = async () => {
    setDownloading(true);
    try {
      const resp = await fetch(`${API_BASE}/v1/planner/ics`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          crop_id: selectedCrop,
          season: seasonEnum,
          sowing_date: plan?.sowing_date || null,
          lat: location.lat,
          lon: location.lon,
          lang: locale,
          field_label: `${location.district} Field`,
        }),
      });
      if (resp.ok) {
        const blob = await resp.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `crop-advisor-${selectedCrop}.ics`;
        a.click();
        URL.revokeObjectURL(url);
      }
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="sheet-backdrop" role="presentation">
      <div aria-modal="true" className="bottom-sheet days-sheet" role="dialog">
        <span className="drag-handle" />
        <div className="sheet-heading">
          <div>
            <span className="sheet-icon">
              <Icon name="calendar" />
            </span>
            <h2>{t.plannerTitle}</h2>
          </div>
          <button aria-label={t.close} onClick={onClose} type="button">
            <Icon name="close" />
          </button>
        </div>
        <div className="chip-row">
          {["ragi", "rice", "maize", "tur", "cotton", "groundnut", "jowar", "sugarcane"].map(
            (cid) => (
              <button
                className={`filter-chip ${selectedCrop === cid ? "is-active" : ""}`}
                key={cid}
                onClick={() => setSelectedCrop(cid)}
                type="button"
              >
                {cid.toUpperCase()}
              </button>
            ),
          )}
        </div>
        {loading ? (
          <p className="sheet-copy">{t.loadingResults}</p>
        ) : !plan ? (
          <p className="sheet-copy">{t.plannerUnavailable}</p>
        ) : (
          <div className="days-list">
            <article className="day-rule-card">
              <header>
                <strong>
                  {plan.crop_name} · {plan.season}
                </strong>
                <span className="status-badge status-good">{plan.verification}</span>
              </header>
              <div className="day-actions-grid">
                <div className="day-action-row">
                  <span>{t.sowingWindow}</span>
                  <strong>
                    {plan.sowing_window_label} ({plan.sowing_date})
                  </strong>
                </div>
                <div className="day-action-row">
                  <span>{t.plannerHarvestWindow}</span>
                  <strong>
                    {plan.expected_harvest_start} → {plan.expected_harvest_end} (
                    {plan.duration_label})
                  </strong>
                </div>
              </div>
              {plan.alerts.map((al) => (
                <div className="alert-pill" key={`${al.code}-${al.message}`}>
                  <Icon name="alert" size={14} /> {al.message}
                </div>
              ))}
            </article>
            {plan.forecast_status === "ok" &&
              plan.forecast_days.slice(0, 3).map((d) => (
                <article className="day-rule-card" key={d.date}>
                  <header>
                    <strong>{d.date}</strong>
                    <span>{d.precipitation_sum_mm ?? "--"} mm</span>
                  </header>
                  <div className="day-actions-grid">
                    {d.activities.slice(0, 2).map((act) => (
                      <div className="day-action-row" key={act.action}>
                        <span>{t.dayActions[act.action]}</span>
                        <span className={`status-badge status-${act.status}`}>
                          {t.dayStatuses[act.status]}
                        </span>
                      </div>
                    ))}
                  </div>
                </article>
              ))}
            <PrimaryButton disabled={downloading} icon="download" onClick={downloadIcs}>
              {t.plannerDownloadIcs}
            </PrimaryButton>
            <p className="provenance-meta">
              {t.provenanceLine
                .replace("{source}", plan.source)
                .replace("{time}", plan.fetched_at.slice(0, 19))}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

function AskAdvisorScreen({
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
      window.setTimeout(() => {
        if (recorder.state !== "inactive") recorder.stop();
      }, MAX_AUDIO_SECONDS * 1000);
    } catch {
      setRecording(false);
    }
  };

  const submitAsk = async () => {
    const trimmed = question.trim();
    if (!trimmed || loading) return;
    setLoading(true);
    setError(false);
    setResult(null);
    setStage("connecting");
    try {
      const resp = await fetch(`${API_BASE}/v1/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: trimmed,
          lang: locale,
          ui_lang: locale,
          lat: location.lat,
          lon: location.lon,
          state: location.state,
          district: location.district,
          season: SEASON_UI_TO_ENUM[season] || "kharif",
          tts: false,
        }),
      });
      if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`);
      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let currentEvent = "message";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split(/\r?\n/);
        buffer = lines.pop() ?? "";
        for (const line of lines) {
          if (line.startsWith("event:")) {
            currentEvent = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            const raw = line.slice(5).trim();
            if (!raw) continue;
            try {
              const parsed = JSON.parse(raw) as Record<string, unknown>;
              if (currentEvent === "status" && typeof parsed.stage === "string") {
                setStage(parsed.stage);
              } else if (currentEvent === "done" && typeof parsed.answer === "string") {
                setResult(parsed as unknown as AskStreamResult);
              }
            } catch {
              // Ignore non-JSON heartbeat chunks.
            }
          }
        }
      }
    } catch {
      setError(true);
    } finally {
      setLoading(false);
      setStage("");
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

function Home({
  locale,
  location,
  season,
  isOnline,
  weatherData,
  outlookData,
  weatherLoading,
  languageLabel,
  onLanguage,
  onQuestions,
  onScan,
  onFields,
  onSettings,
  onOpenDays,
  onOpenMandi,
  onOpenAsk,
  onOpenPlanner,
}: {
  locale: Locale;
  location: FieldLocation;
  season: string;
  isOnline: boolean;
  weatherData: WeatherPayload | null;
  outlookData: OutlookPayload | null;
  weatherLoading: boolean;
  languageLabel: string;
  onLanguage: () => void;
  onQuestions: () => void;
  onScan: () => void;
  onFields: () => void;
  onSettings: () => void;
  onOpenDays: () => void;
  onOpenMandi: () => void;
  onOpenAsk: () => void;
  onOpenPlanner: () => void;
}) {
  const t = I18N_COPY[locale];

  const totalRain7d =
    weatherData?.status === "ok"
      ? Math.round(weatherData.daily.reduce((sum, day) => sum + (day.precipitation_sum_mm ?? 0), 0))
      : null;

  const rainHeading = weatherLoading
    ? t.weatherLoading
    : weatherData?.status === "ok"
      ? outlookData?.status === "ok" && outlookData.mean_precipitation_mm !== null
        ? t.outlookSummary
            .replace("{season}", season)
            .replace("{mm}", String(outlookData.mean_precipitation_mm))
            .replace("{level}", outlookData.rain_level || "")
        : t.rainOutlook
      : t.weatherUnavailable;

  const sourceDetail =
    weatherData?.status === "ok"
      ? `${t.provenanceLine
          .replace("{source}", weatherData.source)
          .replace("{time}", weatherData.fetched_at.slice(0, 16))} · ${
          weatherData.cached
            ? t.cacheAgeNote.replace("{age}", String(weatherData.cache_age_seconds))
            : t.liveNote
        }`
      : t.weatherLiveSource;

  return (
    <section className="home-screen screen">
      <div className="field-header">
        <div className="field-pattern" />
        <header className="home-topbar">
          <Logo label={t.appTitle} light />
          <div className="utility-chips">
            <button aria-label={t.changeLanguage} onClick={onLanguage} type="button">
              <Icon name="language" size={18} />
              <span>{languageLabel}</span>
            </button>
            <button aria-label={t.settings} onClick={onSettings} type="button">
              <Icon name="gear" size={20} />
            </button>
          </div>
        </header>
        <div className="field-greeting">
          <span>{t.homeGreeting}</span>
          <h1>{location.district}</h1>
          <div className="season-chip">
            <Icon name="sprout" size={19} />
            {season}
          </div>
          {!isOnline && <p className="offline-home-note">{t.offlineQuestionNote}</p>}
        </div>
        <div className="header-furrows">
          <span />
          <span />
          <span />
        </div>
        <button className="rain-strip" onClick={onOpenDays} type="button">
          <span className="rain-icon">
            <Icon name="rain" size={29} />
          </span>
          <div>
            <small>{t.daysAdvisorTitle}</small>
            <strong>{rainHeading}</strong>
            <span>{sourceDetail}</span>
          </div>
          <b>
            {totalRain7d !== null ? t.weatherExpected7d.replace("{mm}", String(totalRain7d)) : "--"}
          </b>
        </button>
      </div>

      <div className="home-actions">
        <PrimaryButton extraClass="find-crop-button" onClick={onQuestions}>
          {t.findCrop}
        </PrimaryButton>
        <div className="quiet-actions">
          <button onClick={onOpenAsk} type="button">
            <span className="quiet-icon scan-color">
              <Icon name="mic" size={29} />
            </span>
            <span>
              <strong>{t.askAdvisorTitle}</strong>
              <small>{t.askAdvisorHint}</small>
            </span>
            <Icon name="chevron" size={22} />
          </button>
          <button onClick={onOpenPlanner} type="button">
            <span className="quiet-icon field-color">
              <Icon name="calendar" size={29} />
            </span>
            <span>
              <strong>{t.plannerTitle}</strong>
              <small>{t.plannerHint}</small>
            </span>
            <Icon name="chevron" size={22} />
          </button>
          <button onClick={onOpenDays} type="button">
            <span className="quiet-icon scan-color">
              <Icon name="rain" size={29} />
            </span>
            <span>
              <strong>{t.daysAdvisorTitle}</strong>
              <small>{t.daysAdvisorHint}</small>
            </span>
            <Icon name="chevron" size={22} />
          </button>
          <button onClick={onOpenMandi} type="button">
            <span className="quiet-icon field-color">
              <Icon name="sprout" size={29} />
            </span>
            <span>
              <strong>{t.mandiTitle}</strong>
              <small>{t.mandiHint}</small>
            </span>
            <Icon name="chevron" size={22} />
          </button>
          <button onClick={onScan} type="button">
            <span className="quiet-icon scan-color">
              <Icon name="scan" size={29} />
            </span>
            <span>
              <strong>{t.scanCard}</strong>
              <small>{t.scanHint}</small>
            </span>
            <Icon name="chevron" size={22} />
          </button>
          <button onClick={onFields} type="button">
            <span className="quiet-icon field-color">
              <Icon name="field" size={29} />
            </span>
            <span>
              <strong>{t.myFields}</strong>
              <small>{t.fieldsHint}</small>
            </span>
            <Icon name="chevron" size={22} />
          </button>
        </div>
      </div>
      <VoiceButton label={t.voicePrompt} listening={false} onClick={onOpenAsk} />
    </section>
  );
}

export default function App() {
  const [screen, setScreen] = useState<Screen>("splash");
  const [locale, setLocale] = useState<Locale>("en");
  const [languageLabel, setLanguageLabel] = useState("English");
  const [fieldColor, setFieldColor] = useState("marigold");
  const [flooding, setFlooding] = useState(false);
  const [listening, setListening] = useState(false);
  const [questionStart, setQuestionStart] = useState(0);
  const [dismissedAiNotice, setDismissedAiNotice] = useState<Record<string, boolean>>({});
  const [answers, setAnswers] = useState<Answers>({
    soil: "",
    season: "Kharif",
    rain: "Medium",
    water: "",
  });
  const [fields, setFields] = useState<SavedField[]>(() => {
    try {
      return JSON.parse(localStorage.getItem("crop-advisor-fields") || "[]") as SavedField[];
    } catch {
      return [];
    }
  });
  const [activeField, setActiveField] = useState<SavedField | null>(null);
  const [voiceOn, setVoiceOn] = useState(true);
  const [textSize, setTextSize] = useState(1);
  const [highContrast, setHighContrast] = useState(false);
  const [dataSaver, setDataSaver] = useState(false);
  const [toast, setToast] = useState<{ message: string; kind: "tick" | "cross" } | null>(null);
  const [busy, setBusy] = useState("");
  const [location, setLocation] = useState<FieldLocation>({
    state: "Karnataka",
    district: "Bengaluru",
    lat: 12.9716,
    lon: 77.5946,
  });
  const [weatherData, setWeatherData] = useState<WeatherPayload | null>(null);
  const [outlookData, setOutlookData] = useState<OutlookPayload | null>(null);
  const [daysData, setDaysData] = useState<AdvisorDaysPayload | null>(null);
  const [weatherLoading, setWeatherLoading] = useState(false);
  const [daysSheetOpen, setDaysSheetOpen] = useState(false);
  const [mandiSheetOpen, setMandiSheetOpen] = useState(false);
  const [plannerTarget, setPlannerTarget] = useState<{ cropId: string; season: string } | null>(
    null,
  );
  const [soilCard, setSoilCard] = useState<SoilCardValues | null>(null);
  const [soilScanResult, setSoilScanResult] = useState<SoilCardParsePayload | null>(null);
  const [isOnline, setIsOnline] = useState<boolean>(
    typeof navigator !== "undefined" ? navigator.onLine : true,
  );
  const t = I18N_COPY[locale];

  useEffect(() => {
    const goOnline = () => setIsOnline(true);
    const goOffline = () => setIsOnline(false);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    setWeatherLoading(true);
    const seasonEnum = SEASON_UI_TO_ENUM[answers.season] || "kharif";
    Promise.allSettled([
      fetch(`${API_BASE}/v1/weather?lat=${location.lat}&lon=${location.lon}`).then((r) =>
        r.ok ? (r.json() as Promise<WeatherPayload>) : null,
      ),
      fetch(
        `${API_BASE}/v1/outlook?lat=${location.lat}&lon=${location.lon}&season=${seasonEnum}`,
      ).then((r) => (r.ok ? (r.json() as Promise<OutlookPayload>) : null)),
      fetch(
        `${API_BASE}/v1/advisor/days?lat=${location.lat}&lon=${location.lon}&locale=${locale}`,
      ).then((r) => (r.ok ? (r.json() as Promise<AdvisorDaysPayload>) : null)),
    ])
      .then(([wRes, oRes, dRes]) => {
        if (cancelled) return;
        const w = wRes.status === "fulfilled" ? wRes.value : null;
        const o = oRes.status === "fulfilled" ? oRes.value : null;
        const d = dRes.status === "fulfilled" ? dRes.value : null;
        setWeatherData(w);
        setOutlookData(o);
        setDaysData(d);
        if (o?.status === "ok" && o.rain_level && ENUM_TO_UI.rain[o.rain_level]) {
          setAnswers((prev) => ({
            ...prev,
            rain: ENUM_TO_UI.rain[o.rain_level as string] || prev.rain,
          }));
        }
      })
      .finally(() => {
        if (!cancelled) setWeatherLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [location.lat, location.lon, locale, answers.season]);

  const isNoticeDismissed = (lang: Locale) => {
    if (dismissedAiNotice[lang]) return true;
    try {
      return sessionStorage.getItem(`advisior-ai-notice-${lang}`) === "1";
    } catch {
      return false;
    }
  };

  const dismissNotice = (lang: Locale) => {
    try {
      sessionStorage.setItem(`advisior-ai-notice-${lang}`, "1");
    } catch {
      // Ignore storage failures.
    }
    setDismissedAiNotice((prev) => ({ ...prev, [lang]: true }));
  };

  useEffect(() => {
    const timer = window.setTimeout(() => setScreen("language"), 1250);
    return () => window.clearTimeout(timer);
  }, []);

  useEffect(() => {
    localStorage.setItem("crop-advisor-fields", JSON.stringify(fields));
  }, [fields]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [screen]);

  const showToast = (message: string, kind: "tick" | "cross" = "tick") => {
    setToast({ message, kind });
    window.setTimeout(() => setToast(null), 1800);
  };

  const addField = async () => {
    setBusy(t.savingField);
    const soilChoice = answers.soil || t.options.soil[fields.length % 2 ? 1 : 0]?.value || "Red";
    const soilEnum = SOIL_UI_TO_ENUM[soilChoice] || "red";
    const seasonEnum = SEASON_UI_TO_ENUM[answers.season] || "kharif";
    const rainEnum = RAIN_UI_TO_ENUM[answers.rain] || "medium";
    const waterEnum = WATER_UI_TO_ENUM[answers.water] || "rainfed";
    const soilLabel = t.options.soil.find((s) => s.value === soilChoice)?.label || soilChoice;
    const fieldName = `${t.myFields} #${fields.length + 1}`;
    let savedId: number | string = `local_${Date.now()}`;
    try {
      const resp = await fetch(`${API_BASE}/v1/fields`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          anonymous_id: getAnonymousId(),
          field_label: fieldName,
          soil: soilEnum,
          season: seasonEnum,
          rain: rainEnum,
          water: waterEnum,
          crop_id: "ragi",
          lat: location.lat,
          lon: location.lon,
        }),
      });
      if (resp.ok) {
        const body = (await resp.json()) as { id?: string };
        if (body.id) savedId = body.id;
      }
    } catch {
      // Keep local offline record when backend is unreachable.
    } finally {
      const nextField: SavedField = {
        id: savedId,
        name: fieldName,
        soil: soilLabel,
        tone: fields.length % 2 ? "soil-red" : "soil-black",
        result: `${soilLabel} · ${answers.season || "Kharif"}`,
        date: new Date().toLocaleDateString(BCP47_BY_LOCALE[locale] ?? "en-IN"),
        cropId: "ragi",
        season: seasonEnum,
      };
      setFields((current) => [...current, nextField]);
      setBusy("");
      showToast(t.saved);
    }
  };

  const chooseLanguage = (nextLocale: Locale, label: string, color: string) => {
    setFieldColor(color);
    setFlooding(true);
    window.setTimeout(() => {
      setLocale(nextLocale);
      setLanguageLabel(label);
      setScreen("location");
      setFlooding(false);
    }, 450);
  };

  const showAiNotice = !isReviewedLanguage(locale) && !isNoticeDismissed(locale);

  return (
    <main
      className={`app-shell text-size-${textSize} ${highContrast ? "high-contrast" : ""} ${dataSaver ? "data-saver" : ""} ${voiceOn ? "" : "voice-off"}`}
    >
      {showAiNotice && (
        <div className="ai-notice-banner" role="note">
          <span>{t.aiNotice}</span>
          <button onClick={() => dismissNotice(locale)} type="button">
            {t.dismiss}
          </button>
        </div>
      )}
      {screen === "splash" && <Splash locale={locale} />}
      {screen === "language" && <LanguagePicker locale={locale} onChoose={chooseLanguage} />}
      {screen === "location" && (
        <LocationScreen
          listening={listening}
          locale={locale}
          location={location}
          onContinue={() => setScreen("home")}
          setListening={setListening}
          setLocation={setLocation}
        />
      )}
      {screen === "home" && (
        <Home
          isOnline={isOnline}
          languageLabel={languageLabel}
          locale={locale}
          location={location}
          onFields={() => setScreen("fields")}
          onLanguage={() => setScreen("language")}
          onOpenAsk={() => setScreen("ask")}
          onOpenDays={() => setDaysSheetOpen(true)}
          onOpenMandi={() => setMandiSheetOpen(true)}
          onOpenPlanner={() =>
            setPlannerTarget({
              cropId: "ragi",
              season: SEASON_UI_TO_ENUM[answers.season] || "kharif",
            })
          }
          onQuestions={() => {
            setQuestionStart(0);
            setScreen("questions");
          }}
          onScan={() => setScreen("scan")}
          onSettings={() => setScreen("settings")}
          outlookData={outlookData}
          season={answers.season}
          weatherData={weatherData}
          weatherLoading={weatherLoading}
        />
      )}
      {daysSheetOpen && (
        <AdvisorDaysSheet
          daysData={daysData}
          locale={locale}
          onClose={() => setDaysSheetOpen(false)}
        />
      )}
      {mandiSheetOpen && (
        <MandiSheet locale={locale} location={location} onClose={() => setMandiSheetOpen(false)} />
      )}
      {plannerTarget && (
        <PlannerSheet
          cropId={plannerTarget.cropId}
          locale={locale}
          location={location}
          onClose={() => setPlannerTarget(null)}
          season={plannerTarget.season}
        />
      )}
      {screen === "questions" && (
        <QuestionFlow
          answers={answers}
          locale={locale}
          onBack={() => setScreen("home")}
          onReview={() => setScreen("review")}
          setAnswers={setAnswers}
          startStep={questionStart}
        />
      )}
      {screen === "review" && (
        <AnswerReview
          answers={answers}
          locale={locale}
          onBack={() => {
            setQuestionStart(3);
            setScreen("questions");
          }}
          onEdit={(step) => {
            setQuestionStart(step);
            setScreen("questions");
          }}
          onSubmit={() => setScreen("results")}
        />
      )}
      {screen === "results" && (
        <Results
          answers={answers}
          locale={locale}
          location={location}
          onOpenAsk={() => setScreen("ask")}
          onOpenPlanner={(cid) =>
            setPlannerTarget({
              cropId: cid,
              season: SEASON_UI_TO_ENUM[answers.season] || "kharif",
            })
          }
          soilCard={soilCard}
        />
      )}
      {screen === "ask" && (
        <AskAdvisorScreen
          locale={locale}
          location={location}
          onBack={() => setScreen("home")}
          season={answers.season}
        />
      )}
      {screen === "scan" && (
        <ScanFlow
          locale={locale}
          onBack={() => setScreen("home")}
          onManual={() => {
            setSoilScanResult(null);
            setScreen("soil-review");
          }}
          onParsed={(payload) => {
            setSoilScanResult(payload);
            setScreen("soil-review");
          }}
        />
      )}
      {screen === "soil-review" && (
        <SoilCardReview
          initialValues={soilCard}
          locale={locale}
          onBack={() => setScreen("scan")}
          onDone={(values) => {
            setSoilCard(values);
            if (values) showToast(t.saved);
            setScreen("home");
          }}
          parsed={soilScanResult}
        />
      )}
      {screen === "fields" && (
        <MyFields
          fields={fields}
          locale={locale}
          onAdd={addField}
          onBack={() => setScreen("home")}
          onCheckIn={(field) => {
            setActiveField(field);
            setScreen("check-in");
          }}
          onOpenPlanner={(cropId, seasonVal) =>
            setPlannerTarget({
              cropId,
              season: seasonVal || SEASON_UI_TO_ENUM[answers.season] || "kharif",
            })
          }
        />
      )}
      {screen === "check-in" && activeField && (
        <SeasonCheckIn
          field={activeField}
          locale={locale}
          onBack={() => setScreen("fields")}
          onSubmit={(answer, note) => {
            setFields((current) =>
              current.map((field) =>
                field.id === activeField.id
                  ? {
                      ...field,
                      checkIn: {
                        answer,
                        note,
                        date: new Date().toLocaleDateString(BCP47_BY_LOCALE[locale] ?? "en-IN"),
                      },
                    }
                  : field,
              ),
            );
            showToast(t.saved);
          }}
          onSaved={() => {
            setScreen("fields");
          }}
        />
      )}
      {screen === "settings" && (
        <SettingsScreen
          dataSaver={dataSaver}
          highContrast={highContrast}
          locale={locale}
          onBack={() => setScreen("home")}
          onClear={() => {
            setFields([]);
            setSoilCard(null);
            showToast(t.cleared);
          }}
          onContrast={() => {
            setHighContrast(!highContrast);
            showToast(t.saved);
          }}
          onDataSaver={() => {
            setDataSaver(!dataSaver);
            showToast(t.saved);
          }}
          onHow={() => setScreen("how-it-works")}
          onLanguage={() => setScreen("language")}
          onStates={() => setScreen("system-states")}
          onTextSize={(value) => {
            setTextSize(value);
            showToast(t.saved);
          }}
          onVoice={() => {
            setVoiceOn(!voiceOn);
            showToast(t.saved);
          }}
          textSize={textSize}
          voiceOn={voiceOn}
        />
      )}
      {screen === "how-it-works" && (
        <HowItWorks locale={locale} onBack={() => setScreen("settings")} />
      )}
      {screen === "system-states" && (
        <SystemStates
          locale={locale}
          onBack={() => setScreen("settings")}
          onNotify={showToast}
          onOpenFields={() => setScreen("fields")}
          onOpenLocation={() => setScreen("location")}
          onOpenQuestions={() => {
            setQuestionStart(0);
            setScreen("questions");
          }}
          onOpenSoilReview={() => setScreen("soil-review")}
        />
      )}
      {flooding && <div className={`screen-flood ${fieldColor}`} />}
      {toast && <StickerToast kind={toast.kind} message={toast.message} />}
      {busy && <ActionLoading label={busy} safeNote={t.loadingWorkSafe} />}
    </main>
  );
}
