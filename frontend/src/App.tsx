import { useEffect, useState, type ReactNode } from "react";

type Screen =
  | "splash"
  | "language"
  | "location"
  | "home"
  | "questions"
  | "review"
  | "analysing"
  | "results"
  | "scan"
  | "soil-review"
  | "fields"
  | "check-in"
  | "how-it-works"
  | "settings"
  | "system-states";
type Locale = "en" | "kn" | "hi";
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

function speakText(text: string, locale: Locale, onEnd?: () => void) {
  if (!("speechSynthesis" in window)) {
    onEnd?.();
    return false;
  }
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = locale === "kn" ? "kn-IN" : locale === "hi" ? "hi-IN" : "en-IN";
  utterance.rate = 0.92;
  utterance.onend = () => onEnd?.();
  utterance.onerror = () => onEnd?.();
  window.speechSynthesis.speak(utterance);
  return true;
}

const copy = {
  en: {
    chooseLanguage: "Choose your language",
    chooseLanguageHint: "You can change this anytime.",
    locationTitle: "Where is your field?",
    locationHint: "We use this only to check the rainfall outlook.",
    useLocation: "Use my location",
    enterManually: "Enter location manually",
    state: "State",
    district: "District",
    village: "Village",
    saveLocation: "Use this location",
    finding: "Finding your location…",
    homeGreeting: "Your field today",
    season: "Kharif season",
    rainOutlook: "Rainfall outlook",
    rainDetail: "Good rain likely this week",
    rainfall: "68 mm expected",
    findCrop: "Find my crop",
    scanCard: "Scan Soil Health Card",
    scanHint: "Use your camera",
    myFields: "My fields",
    fieldsHint: "View saved fields",
    voicePrompt: "Say “find my crop”",
    listening: "Listening…",
    textSize: "Text size",
    manualTitle: "Enter your field location",
    close: "Close",
    changeLanguage: "Change language",
    weatherSource: "Sample outlook · Open-Meteo",
  },
  kn: {
    chooseLanguage: "ನಿಮ್ಮ ಭಾಷೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ",
    chooseLanguageHint: "ಇದನ್ನು ಯಾವಾಗ ಬೇಕಾದರೂ ಬದಲಾಯಿಸಬಹುದು.",
    locationTitle: "ನಿಮ್ಮ ಜಮೀನು ಎಲ್ಲಿದೆ?",
    locationHint: "ಮಳೆಯ ಮುನ್ಸೂಚನೆ ತಿಳಿಯಲು ಮಾತ್ರ ಇದನ್ನು ಬಳಸುತ್ತೇವೆ.",
    useLocation: "ನನ್ನ ಸ್ಥಳ ಬಳಸಿ",
    enterManually: "ಸ್ಥಳವನ್ನು ನಾನೇ ನಮೂದಿಸುತ್ತೇನೆ",
    state: "ರಾಜ್ಯ",
    district: "ಜಿಲ್ಲೆ",
    village: "ಗ್ರಾಮ",
    saveLocation: "ಈ ಸ್ಥಳವನ್ನು ಬಳಸಿ",
    finding: "ನಿಮ್ಮ ಸ್ಥಳ ಹುಡುಕಲಾಗುತ್ತಿದೆ…",
    homeGreeting: "ಇಂದು ನಿಮ್ಮ ಜಮೀನು",
    season: "ಮುಂಗಾರು ಹಂಗಾಮು",
    rainOutlook: "ಮಳೆಯ ಮುನ್ಸೂಚನೆ",
    rainDetail: "ಈ ವಾರ ಉತ್ತಮ ಮಳೆಯ ಸಾಧ್ಯತೆ",
    rainfall: "68 ಮಿಮೀ ನಿರೀಕ್ಷೆ",
    findCrop: "ನನ್ನ ಬೆಳೆ ಹುಡುಕಿ",
    scanCard: "ಮಣ್ಣಿನ ಆರೋಗ್ಯ ಕಾರ್ಡ್ ಸ್ಕ್ಯಾನ್ ಮಾಡಿ",
    scanHint: "ಕ್ಯಾಮೆರಾ ಬಳಸಿ",
    myFields: "ನನ್ನ ಜಮೀನುಗಳು",
    fieldsHint: "ಉಳಿಸಿದ ಜಮೀನುಗಳನ್ನು ನೋಡಿ",
    voicePrompt: "“ನನ್ನ ಬೆಳೆ ಹುಡುಕಿ” ಎಂದು ಹೇಳಿ",
    listening: "ಕೇಳಿಸಿಕೊಳ್ಳುತ್ತಿದ್ದೇನೆ…",
    textSize: "ಅಕ್ಷರ ಗಾತ್ರ",
    manualTitle: "ಜಮೀನಿನ ಸ್ಥಳ ನಮೂದಿಸಿ",
    close: "ಮುಚ್ಚಿ",
    changeLanguage: "ಭಾಷೆ ಬದಲಿಸಿ",
    weatherSource: "ಮಾದರಿ ಮುನ್ಸೂಚನೆ · Open-Meteo",
  },
  hi: {
    chooseLanguage: "अपनी भाषा चुनें",
    chooseLanguageHint: "आप इसे कभी भी बदल सकते हैं।",
    locationTitle: "आपका खेत कहाँ है?",
    locationHint: "हम इसका उपयोग केवल बारिश का अनुमान जानने के लिए करते हैं।",
    useLocation: "मेरी जगह का उपयोग करें",
    enterManually: "जगह खुद चुनें",
    state: "राज्य",
    district: "ज़िला",
    village: "गाँव",
    saveLocation: "इस जगह का उपयोग करें",
    finding: "आपकी जगह खोजी जा रही है…",
    homeGreeting: "आज आपका खेत",
    season: "खरीफ का मौसम",
    rainOutlook: "बारिश का अनुमान",
    rainDetail: "इस हफ़्ते अच्छी बारिश की संभावना",
    rainfall: "68 मिमी की उम्मीद",
    findCrop: "मेरी फ़सल खोजें",
    scanCard: "मृदा स्वास्थ्य कार्ड स्कैन करें",
    scanHint: "कैमरा इस्तेमाल करें",
    myFields: "मेरे खेत",
    fieldsHint: "सहेजे गए खेत देखें",
    voicePrompt: "“मेरी फ़सल खोजें” बोलें",
    listening: "सुन रहा हूँ…",
    textSize: "अक्षर का आकार",
    manualTitle: "अपने खेत की जगह चुनें",
    close: "बंद करें",
    changeLanguage: "भाषा बदलें",
    weatherSource: "नमूना अनुमान · Open-Meteo",
  },
};

const languages: Array<{
  label: string;
  name: string;
  locale: Locale;
  color: string;
  contrast: "ink" | "white";
}> = [
  { label: "ಕನ್ನಡ", name: "Kannada", locale: "kn", color: "soil-red", contrast: "white" },
  { label: "हिन्दी", name: "Hindi", locale: "hi", color: "marigold", contrast: "ink" },
  { label: "తెలుగు", name: "Telugu", locale: "en", color: "cyan", contrast: "ink" },
  { label: "தமிழ்", name: "Tamil", locale: "en", color: "bougainvillea", contrast: "white" },
  { label: "മലയാളം", name: "Malayalam", locale: "en", color: "paddy", contrast: "white" },
  { label: "मराठी", name: "Marathi", locale: "hi", color: "indigo", contrast: "white" },
  { label: "English", name: "English", locale: "en", color: "lime", contrast: "ink" },
];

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

function Logo({ light = false }: { light?: boolean }) {
  return (
    <div className={`logo ${light ? "logo-light" : ""}`}>
      <BrandMark size={44} />
      <strong>Crop Advisor</strong>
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

function Splash() {
  return (
    <section className="splash screen" aria-label="Crop Advisor">
      <div className="splash-pattern" />
      <div className="splash-logo">
        <BrandMark size={122} />
        <h1>Crop Advisor</h1>
        <p>Right crop. Right season.</p>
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
  const t = copy[locale];
  return (
    <section className="language-screen screen">
      <header className="simple-header">
        <Logo />
      </header>
      <div className="screen-copy">
        <span className="step-mark">
          <Icon name="language" size={20} />
        </span>
        <h1>{t.chooseLanguage}</h1>
        <p>{t.chooseLanguageHint}</p>
      </div>
      <div className="language-grid">
        {languages.map((language) => (
          <button
            className={`language-tile ${language.color} text-${language.contrast}`}
            key={language.label}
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
  listening,
  setListening,
  onContinue,
}: {
  locale: Locale;
  listening: boolean;
  setListening: (value: boolean) => void;
  onContinue: () => void;
}) {
  const t = copy[locale];
  const [sheetOpen, setSheetOpen] = useState(false);
  const [finding, setFinding] = useState(false);
  const [place, setPlace] = useState({ state: "Karnataka", district: "Raichur", village: "Manvi" });

  const useLocation = () => {
    setFinding(true);
    if ("geolocation" in navigator) {
      navigator.geolocation.getCurrentPosition(
        () => window.setTimeout(onContinue, 550),
        () => window.setTimeout(onContinue, 550),
        { timeout: 3000 },
      );
    } else {
      window.setTimeout(onContinue, 550);
    }
  };

  const options = {
    state: ["Karnataka", "Maharashtra", "Madhya Pradesh"],
    district: ["Raichur", "Kalaburagi", "Ballari"],
    village: ["Manvi", "Sirwar", "Kavital"],
  };

  const cycle = (key: keyof typeof place) => {
    const values = options[key];
    const current = values.indexOf(place[key]);
    setPlace({ ...place, [key]: values[(current + 1) % values.length] });
  };

  const useVoice = () => {
    if (listening) return;
    setListening(true);
    window.setTimeout(() => {
      setListening(false);
      useLocation();
    }, 1200);
  };

  return (
    <section className="location-screen screen">
      <header className="simple-header">
        <Logo />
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
              {(["state", "district", "village"] as const).map((key) => (
                <button key={key} onClick={() => cycle(key)} type="button">
                  <span>{t[key]}</span>
                  <strong>{place[key]}</strong>
                  <Icon name="chevron" size={20} />
                </button>
              ))}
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

const questionCopy = {
  en: {
    questions: [
      "What kind of soil is in your field?",
      "Which season are you planting for?",
      "How much rain will your field get?",
      "What water can your field use?",
    ],
    continue: "Continue",
    review: "Review answers",
    back: "Back",
    speak: "Listen to question",
    voice: "Answer by voice",
    listening: "Listening…",
    denied: "Microphone access is blocked. Choose an answer below.",
    transcript: ["Black soil", "Kharif", "Medium rain", "Rainfed only"],
    forecast: "From your forecast. Change if you disagree.",
  },
  kn: {
    questions: [
      "ನಿಮ್ಮ ಜಮೀನಿನಲ್ಲಿ ಯಾವ ಮಣ್ಣು ಇದೆ?",
      "ಯಾವ ಹಂಗಾಮಿಗೆ ಬಿತ್ತನೆ ಮಾಡುತ್ತಿದ್ದೀರಿ?",
      "ನಿಮ್ಮ ಜಮೀನಿಗೆ ಎಷ್ಟು ಮಳೆ ಬರುತ್ತದೆ?",
      "ನಿಮ್ಮ ಜಮೀನಿಗೆ ಯಾವ ನೀರಿನ ಸೌಲಭ್ಯವಿದೆ?",
    ],
    continue: "ಮುಂದುವರಿಸಿ",
    review: "ಉತ್ತರಗಳನ್ನು ಪರಿಶೀಲಿಸಿ",
    back: "ಹಿಂದೆ",
    speak: "ಪ್ರಶ್ನೆಯನ್ನು ಕೇಳಿ",
    voice: "ಧ್ವನಿಯಿಂದ ಉತ್ತರಿಸಿ",
    listening: "ಕೇಳಿಸಿಕೊಳ್ಳುತ್ತಿದ್ದೇನೆ…",
    denied: "ಮೈಕ್ರೊಫೋನ್ ಅನುಮತಿ ಇಲ್ಲ. ಕೆಳಗೆ ಉತ್ತರ ಆಯ್ಕೆಮಾಡಿ.",
    transcript: ["ಕಪ್ಪು ಮಣ್ಣು", "ಮುಂಗಾರು", "ಮಧ್ಯಮ ಮಳೆ", "ಮಳೆ ಆಶ್ರಿತ"],
    forecast: "ನಿಮ್ಮ ಮುನ್ಸೂಚನೆಯಿಂದ. ಒಪ್ಪದಿದ್ದರೆ ಬದಲಾಯಿಸಿ.",
  },
  hi: {
    questions: [
      "आपके खेत में किस तरह की मिट्टी है?",
      "आप किस मौसम के लिए बुआई कर रहे हैं?",
      "आपके खेत में कितनी बारिश होगी?",
      "आपके खेत में पानी का कौन सा साधन है?",
    ],
    continue: "आगे बढ़ें",
    review: "जवाब जाँचें",
    back: "वापस",
    speak: "सवाल सुनें",
    voice: "आवाज़ से जवाब दें",
    listening: "सुन रहा हूँ…",
    denied: "माइक्रोफ़ोन की अनुमति बंद है। नीचे जवाब चुनें।",
    transcript: ["काली मिट्टी", "खरीफ", "मध्यम बारिश", "केवल वर्षा आधारित"],
    forecast: "आपके पूर्वानुमान से। सहमत न हों तो बदलें।",
  },
};

const questionOptions = [
  [
    { label: "Black / Regur", detail: "ಕಪ್ಪು ಮಣ್ಣು", value: "Black / Regur", tone: "soil-black" },
    { label: "Red", detail: "ಕೆಂಪು ಮಣ್ಣು", value: "Red", tone: "soil-red" },
    { label: "Alluvial", detail: "ಮೆಕ್ಕಲು ಮಣ್ಣು", value: "Alluvial", tone: "soil-alluvial" },
    { label: "Sandy", detail: "ಮರಳು ಮಣ್ಣು", value: "Sandy", tone: "soil-sandy" },
    { label: "Laterite", detail: "ಜಂಬಿಟ್ಟಿಗೆ", value: "Laterite", tone: "soil-laterite" },
    { label: "Clay", detail: "ಜೇಡಿ ಮಣ್ಣು", value: "Clay", tone: "soil-clay" },
  ],
  [
    { label: "Kharif", detail: "June – October", value: "Kharif", tone: "indigo" },
    { label: "Rabi", detail: "November – March", value: "Rabi", tone: "marigold" },
    { label: "Zaid", detail: "March – June", value: "Zaid", tone: "bougainvillea" },
  ],
  [
    { label: "Low", detail: "Below 400 mm", value: "Low", tone: "soil-sandy" },
    { label: "Medium", detail: "400 – 800 mm", value: "Medium", tone: "cyan" },
    { label: "High", detail: "Above 800 mm", value: "High", tone: "indigo" },
  ],
  [
    { label: "Rainfed only", detail: "No irrigation", value: "Rainfed only", tone: "indigo" },
    { label: "Borewell", detail: "Groundwater", value: "Borewell", tone: "cyan" },
    { label: "Canal", detail: "Flow irrigation", value: "Canal", tone: "cyan" },
    { label: "Tank or pond", detail: "Stored water", value: "Tank or pond", tone: "cyan" },
    {
      label: "Drip or sprinkler",
      detail: "Efficient irrigation",
      value: "Drip or sprinkler",
      tone: "paddy",
    },
  ],
];

function ProgressFurrow({ step }: { step: number }) {
  return (
    <div className="question-progress">
      <div className="progress-label">
        <strong>Question {step + 1} of 4</strong>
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
    <div className={`question-art art-${step} answer-${answer.toLowerCase().replaceAll(" ", "-")}`}>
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

function SoilTestSheet({ onClose }: { onClose: () => void }) {
  return (
    <div className="sheet-backdrop soil-test-backdrop">
      <div aria-modal="true" className="bottom-sheet soil-test-sheet" role="dialog">
        <span className="drag-handle" />
        <div className="sheet-heading">
          <div>
            <span className="sheet-icon">
              <Icon name="field" size={26} />
            </span>
            <h2>Three quick soil checks</h2>
          </div>
          <button aria-label="Close" onClick={onClose} type="button">
            <Icon name="close" />
          </button>
        </div>
        <div className="soil-test-steps">
          <article>
            <span className="test-number">1</span>
            <div className="test-art colour-test">
              <i />
              <i />
              <i />
            </div>
            <div>
              <strong>Look at the colour</strong>
              <p>Check dry soil in daylight: black, red, pale brown or grey.</p>
            </div>
          </article>
          <article>
            <span className="test-number">2</span>
            <div className="test-art squeeze-test">
              <span />
            </div>
            <div>
              <strong>Add water and squeeze</strong>
              <p>Use a handful. Does it hold together or fall apart?</p>
            </div>
          </article>
          <article>
            <span className="test-number">3</span>
            <div className="test-art ribbon-test">
              <span />
            </div>
            <div>
              <strong>Roll a short ribbon</strong>
              <p>A smooth long ribbon means more clay; gritty soil means sand.</p>
            </div>
          </article>
        </div>
        <PrimaryButton onClick={onClose}>Choose my closest match</PrimaryButton>
      </div>
    </div>
  );
}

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
  const [soilHelp, setSoilHelp] = useState(false);
  const [morphKey, setMorphKey] = useState(0);
  const q = questionCopy[locale];
  const keys: Array<keyof Answers> = ["soil", "season", "rain", "water"];
  const key = keys[step];
  const selected = answers[key];

  const choose = (value: string) => {
    setAnswers({ ...answers, [key]: value });
    setMorphKey((current) => current + 1);
  };

  const startVoice = () => {
    if (!navigator.mediaDevices) {
      setVoiceState("denied");
      return;
    }
    setVoiceState("listening");
    setTranscript("");
    window.setTimeout(() => {
      choose(questionOptions[step][step === 2 ? 1 : 0].value);
      setTranscript(q.transcript[step]);
      setVoiceState("idle");
    }, 1250);
  };

  const next = () => {
    if (step === 3) onReview();
    else {
      setStep(step + 1);
      setTranscript("");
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

  return (
    <section className={`question-screen screen field-tone-${fieldTone}`}>
      <div className="question-field">
        <span className="field-reveal" key={morphKey} />
        <header className="question-topbar">
          <button aria-label={q.back} onClick={back} type="button">
            <Icon name="back" />
          </button>
          <div>
            <button
              aria-label={q.speak}
              className={speaking ? "is-speaking" : ""}
              onClick={() => {
                setSpeaking(true);
                speakText(q.questions[step], locale, () => setSpeaking(false));
              }}
              type="button"
            >
              <Icon name="speaker" />
            </button>
            <button
              aria-label={q.voice}
              className={voiceState === "listening" ? "is-listening" : ""}
              onClick={startVoice}
              type="button"
            >
              <Icon name="mic" />
            </button>
          </div>
        </header>
        <div className="question-field-label">
          <span>
            {step === 0
              ? "Your soil"
              : step === 1
                ? "Your season"
                : step === 2
                  ? "Your rain"
                  : "Your water"}
          </span>
          <strong>{selected || "Choose below"}</strong>
        </div>
        <FieldArt answer={selected || "none"} step={step} />
        {transcript && <div className="transcript-pill">“{transcript}”</div>}
        {voiceState === "listening" && <div className="listening-pill">{q.listening}</div>}
      </div>

      <div className="answer-sheet">
        <ProgressFurrow step={step} />
        <h1>{q.questions[step]}</h1>
        {step === 2 && <p className="forecast-note">{q.forecast}</p>}
        {step === 2 && !navigator.onLine && (
          <p className="offline-question-note">
            <Icon name="cloud" size={17} /> Offline · showing your last saved forecast
          </p>
        )}
        {voiceState === "denied" && (
          <div className="mic-denied">
            <Icon name="mic" size={18} />
            {q.denied}
          </div>
        )}
        <div className={`question-options options-${step}`}>
          {questionOptions[step].map((option) => (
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
            Not sure? Try the colour and squeeze test <Icon name="chevron" size={18} />
          </button>
        )}
        <div className="question-primary">
          <PrimaryButton
            disabled={!selected}
            onClick={next}
            extraClass={!selected ? "is-disabled" : ""}
          >
            {step === 3 ? q.review : q.continue}
          </PrimaryButton>
        </div>
      </div>
      {soilHelp && <SoilTestSheet onClose={() => setSoilHelp(false)} />}
    </section>
  );
}

function ScanFlow({
  onBack,
  onCaptured,
  onManual,
}: {
  onBack: () => void;
  onCaptured: () => void;
  onManual: () => void;
}) {
  const [capturing, setCapturing] = useState(false);
  const capture = () => {
    setCapturing(true);
    window.setTimeout(onCaptured, 850);
  };
  return (
    <section className="scan-screen screen">
      <header className="scan-topbar">
        <button aria-label="Back" onClick={onBack} type="button">
          <Icon name="back" />
        </button>
        <strong>Scan Soil Health Card</strong>
        <span />
      </header>
      <div className="camera-stage">
        <div className={`camera-frame ${capturing ? "is-capturing" : ""}`}>
          <i />
          <i />
          <i />
          <i />
          <div className="sample-card">
            <span>Soil Health Card</span>
            <b>pH 7.2</b>
            <b>N 280 · P 24 · K 180</b>
          </div>
        </div>
        <p>Place the whole card inside the four corners. Keep it flat and avoid glare.</p>
      </div>
      <div className="scan-actions">
        <PrimaryButton icon="camera" onClick={capture}>
          {capturing ? "Reading card…" : "Take photo"}
        </PrimaryButton>
        <button onClick={onManual} type="button">
          Enter values manually
        </button>
      </div>
    </section>
  );
}

function SoilCardReview({ onBack, onDone }: { onBack: () => void; onDone: () => void }) {
  const [values, setValues] = useState({ pH: "7.2", N: "280", P: "24", K: "180" });
  return (
    <section className="soil-review-screen screen">
      <header className="scan-topbar">
        <button aria-label="Back" onClick={onBack} type="button">
          <Icon name="back" />
        </button>
        <strong>Check the card values</strong>
        <span />
      </header>
      <div className="soil-review-copy">
        <span className="review-icon">
          <Icon name="check" />
        </span>
        <h1>We found these values</h1>
        <p>Tap any number to correct it before continuing.</p>
      </div>
      <div className="nutrient-grid">
        {(Object.keys(values) as Array<keyof typeof values>).map((item) => (
          <label key={item}>
            <span>{item === "pH" ? "Soil pH" : item}</span>
            <input
              aria-label={item}
              inputMode="decimal"
              onChange={(event) => setValues({ ...values, [item]: event.target.value })}
              value={values[item]}
            />
            <small>{item === "pH" ? "acidity" : "kg/ha"}</small>
          </label>
        ))}
      </div>
      <div className="soil-review-action">
        <PrimaryButton onClick={onDone}>Looks right</PrimaryButton>
      </div>
    </section>
  );
}

function AnswerReview({
  answers,
  onBack,
  onEdit,
  onSubmit,
}: {
  answers: Answers;
  onBack: () => void;
  onEdit: (step: number) => void;
  onSubmit: () => void;
}) {
  const rows = [
    ["Soil", answers.soil, "soil-red", "field" as IconName],
    ["Season", answers.season, "indigo", "sprout" as IconName],
    ["Rainfall", answers.rain, "cyan", "rain" as IconName],
    ["Water", answers.water, "paddy", "water" as IconName],
  ];
  return (
    <section className="answer-review-screen screen">
      <header className="review-header">
        <button aria-label="Back" onClick={onBack} type="button">
          <Icon name="back" />
        </button>
        <span>Ready to match</span>
      </header>
      <div className="review-copy">
        <h1>Check your field</h1>
        <p>Tap any answer to change it.</p>
      </div>
      <div className="answer-stack">
        {rows.map(([label, value, tone, icon], index) => (
          <button className={tone} key={label} onClick={() => onEdit(index)} type="button">
            <span>
              <Icon name={icon as IconName} size={27} />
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
        <PrimaryButton onClick={onSubmit}>Show my crops</PrimaryButton>
      </div>
    </section>
  );
}

function Analysing({ onDone }: { onDone: () => void }) {
  useEffect(() => {
    const timer = window.setTimeout(onDone, 2200);
    return () => window.clearTimeout(timer);
  }, [onDone]);

  return (
    <section className="analysing-screen screen">
      <div className="stripe-wipe">
        <span />
        <span />
        <span />
        <span />
      </div>
      <div className="analysing-field">
        <div>
          <Icon name="sprout" size={54} />
        </div>
        <span />
        <span />
        <span />
      </div>
      <div className="analysing-copy">
        <h1>Reading your field…</h1>
        <p>Matching soil, season, rainfall and water.</p>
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
};

// SAMPLE RESULT DATA — replace with the agronomy rule table before launch.
// Farmer sample: Black soil, Kharif, Medium rain, Rainfed.
const sampleCrops: CropResult[] = [
  {
    name: "Tur",
    local: { en: "Pigeon pea", kn: "ತೊಗರಿ", hi: "अरहर" },
    tone: "crop-tur",
    score: 5,
    fit: "Very good fit",
    reason: "A strong rainfed crop for your black soil and Kharif rainfall.",
    facts: [
      { icon: "calendar", label: "Sow", value: "June – July" },
      { icon: "clock", label: "Harvest", value: "150–180 days" },
      { icon: "water", label: "Water", value: "Low" },
    ],
    why: [
      "Black soil holds water, which suits Tur in a rainfed season.",
      "Your medium rainfall forecast is enough for establishment without heavy irrigation.",
      "Kharif sowing matches the crop’s warm growing period.",
      "Tur also handles short dry spells better than many pulse crops.",
    ],
    warning: "Avoid standing water. Drain low patches after heavy rain.",
    sowing: [5, 7],
    water: "Low",
    duration: "150–180 d",
    risk: "Low",
  },
  {
    name: "Jowar",
    local: { en: "Sorghum", kn: "ಜೋಳ", hi: "ज्वार" },
    tone: "crop-jowar",
    score: 4,
    fit: "Good fit",
    reason: "Reliable in medium rain and able to cope with a dry finish.",
    facts: [
      { icon: "calendar", label: "Sow", value: "June – July" },
      { icon: "clock", label: "Harvest", value: "100–120 days" },
      { icon: "water", label: "Water", value: "Low" },
    ],
    why: [
      "Jowar grows well with the medium rainfall expected in your district.",
      "It can use moisture stored by black soil through a dry spell.",
      "Its shorter season reduces exposure to late-season rain failure.",
    ],
    warning: "Watch for shoot fly during the first three weeks.",
    sowing: [5, 7],
    water: "Low",
    duration: "100–120 d",
    risk: "Medium",
  },
  {
    name: "Cotton",
    local: { en: "Cotton", kn: "ಹತ್ತಿ", hi: "कपास" },
    tone: "crop-cotton",
    score: 4,
    fit: "Good fit",
    reason: "Deep black soil supports its roots and stores useful rainwater.",
    facts: [
      { icon: "calendar", label: "Sow", value: "May – July" },
      { icon: "clock", label: "Harvest", value: "160–190 days" },
      { icon: "water", label: "Water", value: "Medium" },
    ],
    why: [
      "Deep black soil is naturally suited to Cotton root growth.",
      "The soil stores monsoon rain for the crop’s longer season.",
      "Medium rainfall is workable when the field drains well.",
    ],
    warning: "Rainfed Cotton has more risk if the monsoon ends early. Scout for pink bollworm.",
    sowing: [4, 7],
    water: "Medium",
    duration: "160–190 d",
    risk: "Higher",
  },
];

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
  crop,
  open,
  onToggle,
}: {
  crop: CropResult;
  open: boolean;
  onToggle: () => void;
}) {
  const months = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
  ];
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
          <strong>Why this crop</strong>
          <small>{open ? "Swipe down to close" : "Pull up for your field reasons"}</small>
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
            <strong>Watch out for</strong>
            <p>{crop.warning}</p>
          </div>
        </div>
        <div className="sowing-timeline">
          <div>
            <strong>Sowing window</strong>
            <span>{crop.facts[0].value}</span>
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
          <h3>Ask an expert</h3>
          <a href="tel:18001801551">
            <span>
              <Icon name="phone" />
            </span>
            <div>
              <strong>Kisan Call Centre</strong>
              <small>1800-180-1551 · Verify before launch</small>
            </div>
            <Icon name="chevron" />
          </a>
          <button
            onClick={() =>
              window.open(
                "https://www.google.com/maps/search/?api=1&query=Krishi+Vigyan+Kendra+Raichur",
                "_blank",
                "noopener,noreferrer",
              )
            }
            type="button"
          >
            <span>
              <Icon name="location" />
            </span>
            <div>
              <strong>Raichur Krishi Vigyan Kendra</strong>
              <small>Find the nearest centre</small>
            </div>
            <Icon name="chevron" />
          </button>
        </div>
      </div>
    </div>
  );
}

function CompareSheet({ onClose }: { onClose: () => void }) {
  const rows: Array<{ label: string; key: keyof CropResult; best: number[] }> = [
    { label: "Fit", key: "fit", best: [0] },
    { label: "Water", key: "water", best: [0, 1] },
    { label: "Duration", key: "duration", best: [1] },
    { label: "Risk", key: "risk", best: [0] },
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
            <h2>Compare your top 3</h2>
          </div>
          <button aria-label="Close" onClick={onClose} type="button">
            <Icon name="close" />
          </button>
        </div>
        <div className="compare-table">
          <div className="compare-head">
            <span />
            {sampleCrops.map((crop) => (
              <strong className={crop.tone} key={crop.name}>
                {crop.name}
              </strong>
            ))}
          </div>
          {rows.map((row) => (
            <div className="compare-row" key={row.label}>
              <strong>{row.label}</strong>
              {sampleCrops.map((crop, index) => (
                <span key={crop.name}>
                  {String(crop[row.key])}
                  {row.best.includes(index) && <b>Best</b>}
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
  crop,
  answers,
  onClose,
}: {
  crop: CropResult;
  answers: Answers;
  onClose: () => void;
}) {
  const send = async () => {
    const message = `${crop.name} is a ${crop.fit.toLowerCase()} for my field. Black soil · Kharif · Medium rain · Rainfed. Checked with Crop Advisor.`;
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
      context.fillText("Crop Advisor", 90, 960);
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
            <h2>Share your crop match</h2>
          </div>
          <button aria-label="Close" onClick={onClose} type="button">
            <Icon name="close" />
          </button>
        </div>
        <div className={`share-card ${crop.tone}`}>
          <Logo />
          <div>
            <span>My best crop match</span>
            <h3>{crop.name}</h3>
            <strong>{crop.fit}</strong>
          </div>
          <CropIllustration crop={crop} />
          <p>
            {answers.soil} · {answers.season} · {answers.rain} rain · {answers.water}
          </p>
        </div>
        <PrimaryButton icon="share" onClick={send}>
          Send on WhatsApp
        </PrimaryButton>
      </div>
    </div>
  );
}

function NoStrongMatch() {
  return (
    <section className="no-match-screen screen">
      <span className="review-icon">
        <Icon name="field" />
      </span>
      <h1>No strong match yet</h1>
      <p>These are the two closest crops for the field conditions you gave us.</p>
      <div className="closest-crops">
        {sampleCrops.slice(0, 2).map((crop) => (
          <strong className={crop.tone} key={crop.name}>
            {crop.name}
          </strong>
        ))}
      </div>
      <h2>What would improve it</h2>
      <div className="improve-chips">
        <span>
          <Icon name="water" /> With borewell water, 2 more crops fit
        </span>
        <span>
          <Icon name="calendar" /> Earlier sowing improves the match
        </span>
      </div>
    </section>
  );
}

function Results({ locale, answers }: { locale: Locale; answers: Answers }) {
  const [active, setActive] = useState(0);
  const [whyOpen, setWhyOpen] = useState(false);
  const [compareOpen, setCompareOpen] = useState(false);
  const [shareOpen, setShareOpen] = useState(false);
  const [saved, setSaved] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [touchStart, setTouchStart] = useState<number | null>(null);
  const crop = sampleCrops[active];
  const strongMatches = sampleCrops.filter((item) => item.score >= 3);

  if (strongMatches.length < 2) return <NoStrongMatch />;

  const move = (direction: number) => {
    setActive((current) => Math.max(0, Math.min(sampleCrops.length - 1, current + direction)));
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
        <span className="rank-pill">#{active + 1} match</span>
        <div>
          <button
            aria-label="Listen to result"
            className={speaking ? "is-speaking" : ""}
            onClick={() => {
              setSpeaking(true);
              speakText(
                `${crop.local[locale]}. ${crop.name}. ${crop.fit}. ${crop.reason}`,
                locale,
                () => setSpeaking(false),
              );
            }}
            type="button"
          >
            <Icon name="speaker" />
            <span>Listen</span>
          </button>
          <button
            aria-label={saved ? "Saved" : "Save result"}
            className={saved ? "is-saved" : ""}
            onClick={() => setSaved(!saved)}
            type="button"
          >
            <Icon name={saved ? "check" : "save"} />
            <span>{saved ? "Saved" : "Save"}</span>
          </button>
          <button aria-label="Share result" onClick={() => setShareOpen(true)} type="button">
            <Icon name="share" />
            <span>Share</span>
          </button>
        </div>
      </header>

      <div className="poster-stage" key={crop.name}>
        <div className="crop-title">
          <span>{crop.local[locale]}</span>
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
          Compare all 3
        </button>
        <div className="crop-pager" aria-label="Crop results">
          {sampleCrops.map((item, index) => (
            <button
              aria-label={`Show ${item.name}`}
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

      <WhySheet crop={crop} onToggle={() => setWhyOpen(!whyOpen)} open={whyOpen} />
      {compareOpen && <CompareSheet onClose={() => setCompareOpen(false)} />}
      {shareOpen && (
        <ShareSheet answers={answers} crop={crop} onClose={() => setShareOpen(false)} />
      )}
    </section>
  );
}

type SavedField = {
  id: number;
  name: string;
  soil: string;
  tone: string;
  result: string;
  date: string;
  checkIn?: { answer: string; note: string; date: string };
};

function InnerHeader({
  title,
  onBack,
  action,
}: {
  title: string;
  onBack: () => void;
  action?: ReactNode;
}) {
  return (
    <header className="inner-header">
      <button aria-label="Back" onClick={onBack} type="button">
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

function ActionLoading({ label }: { label: string }) {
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
      <small>Your work is safe on this phone.</small>
    </div>
  );
}

function EmptyFields({ onAdd }: { onAdd: () => void }) {
  return (
    <div className="fields-empty">
      <div className="empty-field-art">
        <span className="empty-sun" />
        <Icon name="sprout" size={84} />
        <i />
        <i />
        <i />
      </div>
      <h1>Your fields can live here</h1>
      <p>Save a plot to reopen its crop match, remember the season and check in after harvest.</p>
      <PrimaryButton onClick={onAdd}>Add my first field</PrimaryButton>
    </div>
  );
}

function MyFields({
  fields,
  onBack,
  onAdd,
  onCheckIn,
}: {
  fields: SavedField[];
  onBack: () => void;
  onAdd: () => void;
  onCheckIn: (field: SavedField) => void;
}) {
  return (
    <section className="my-fields-screen screen">
      <InnerHeader
        action={
          fields.length ? (
            <button aria-label="Add field" className="header-add" onClick={onAdd} type="button">
              +
            </button>
          ) : undefined
        }
        onBack={onBack}
        title="My fields"
      />
      {fields.length === 0 ? (
        <EmptyFields onAdd={onAdd} />
      ) : (
        <div className="fields-content">
          <div className="fields-heading">
            <h1>Saved on this phone</h1>
            <p>These records never leave your device.</p>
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
                  <span>Last result</span>
                  <strong>{field.result}</strong>
                  <small>{field.date}</small>
                </div>
                {field.checkIn && (
                  <div className="check-in-saved">
                    <Icon name="check" size={17} /> Last check-in: {field.checkIn.answer}
                  </div>
                )}
                <button onClick={() => onCheckIn(field)} type="button">
                  Season check-in <Icon name="chevron" size={19} />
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
  field,
  onBack,
  onSubmit,
  onSaved,
}: {
  field: SavedField;
  onBack: () => void;
  onSubmit: (answer: string, note: string) => void;
  onSaved: () => void;
}) {
  const [answer, setAnswer] = useState("");
  const [recording, setRecording] = useState(false);
  const [note, setNote] = useState("");
  const [thanks, setThanks] = useState(false);
  const choices = [
    { label: "Great", face: "smile", detail: "I would grow it again", tone: "lime" },
    { label: "Okay", face: "flat", detail: "Some things worked", tone: "marigold" },
    { label: "Not good", face: "sad", detail: "It did not work for me", tone: "chilli" },
  ];

  const record = () => {
    setRecording(true);
    window.setTimeout(() => {
      setRecording(false);
      setNote("The crop handled the dry weeks well.");
    }, 1100);
  };

  if (thanks) {
    return (
      <section className="thanks-screen screen">
        <div className="thanks-sprout">
          <Icon name="sprout" size={86} />
        </div>
        <h1>Thank you</h1>
        <p>Your season check-in is saved on this phone. It will help you remember what worked.</p>
        <PrimaryButton onClick={onSaved}>Back to my fields</PrimaryButton>
      </section>
    );
  }

  return (
    <section className="check-in-screen screen">
      <InnerHeader onBack={onBack} title={field.name} />
      <div className="check-in-copy">
        <span>Season check-in</span>
        <h1>Did you grow this? How did it go?</h1>
        <p>
          {field.result} · {field.date}
        </p>
      </div>
      <div className="feeling-grid">
        {choices.map((choice) => (
          <button
            aria-pressed={answer === choice.label}
            className={`${choice.tone} ${answer === choice.label ? "is-selected" : ""}`}
            key={choice.label}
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
          <strong>Add a short voice note</strong>
          <small>Optional · one sentence</small>
        </div>
        <button className={recording ? "is-recording" : ""} onClick={record} type="button">
          <Icon name="mic" />
          {recording ? "Listening…" : "Record"}
        </button>
        {note && <p>“{note}”</p>}
      </div>
      <div className="check-in-action">
        <PrimaryButton
          disabled={!answer}
          onClick={() => {
            onSubmit(answer, note);
            setThanks(true);
          }}
        >
          Save
        </PrimaryButton>
      </div>
    </section>
  );
}

function HowItWorks({ onBack }: { onBack: () => void }) {
  return (
    <section className="how-screen screen">
      <InnerHeader onBack={onBack} title="How it works" />
      <div className="how-hero">
        <span className="hero-kicker">
          <Icon name="sprout" size={18} /> Clear guidance, not guesswork
        </span>
        <h1>From your field to three useful choices</h1>
        <p>
          Crop Advisor combines well-tested farming rules with a small trained model to rank crops
          for your conditions.
        </p>
      </div>
      <div className="folk-diagram">
        <div>
          <span>
            <Icon name="field" />
          </span>
          <strong>Your field</strong>
          <small>Soil · season · rain · water</small>
        </div>
        <i>
          <Icon name="arrow" />
        </i>
        <div>
          <span>
            <Icon name="gear" />
          </span>
          <strong>Rules + model</strong>
          <small>Checked combinations</small>
        </div>
        <i>
          <Icon name="arrow" />
        </i>
        <div>
          <span>
            <Icon name="sprout" />
          </span>
          <strong>Three crops</strong>
          <small>Ranked with reasons</small>
        </div>
      </div>
      <div className="how-sections">
        <article className="how-rules">
          <span>1</span>
          <div>
            <h2>Farming rules come first</h2>
            <p>
              Crop, soil, rainfall, season and water relationships are encoded as clear rules that
              agronomy teams can inspect and update.
            </p>
          </div>
        </article>
        <article className="how-model">
          <span>2</span>
          <div>
            <h2>A small model helps rank ties</h2>
            <p>
              When several crops fit, a small trained model helps order them. It does not invent
              advice or answer open-ended questions.
            </p>
          </div>
        </article>
        <article className="how-data">
          <span>3</span>
          <div>
            <h2>Only the data needed for the match</h2>
            <p>
              Your answers, approximate location for rainfall and optional Soil Health Card values
              are used. Saved fields stay on this phone.
            </p>
          </div>
        </article>
        <article className="how-guidance">
          <span>4</span>
          <div>
            <h2>Guidance, not a guarantee</h2>
            <p>
              Weather, seed quality, pests and local practice can change an outcome. Check important
              decisions with your KVK or agriculture officer.
            </p>
          </div>
        </article>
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
  const language = locale === "kn" ? "ಕನ್ನಡ" : locale === "hi" ? "हिन्दी" : "English";
  return (
    <section className="settings-screen screen">
      <InnerHeader onBack={onBack} title="Settings" />
      <div className="settings-content">
        <section className="settings-group">
          <h2>Language and access</h2>
          <button className="settings-link" onClick={onLanguage} type="button">
            <span className="settings-icon">
              <Icon name="language" />
            </span>
            <span>
              <strong>Language</strong>
              <small>{language}</small>
            </span>
            <Icon name="chevron" />
          </button>
          <BigSwitch
            checked={voiceOn}
            detail="Show voice answers and listening controls"
            label="Voice controls"
            onChange={onVoice}
          />
          <div className="text-size-setting">
            <div>
              <strong>Text size</strong>
              <small>Changes the whole app</small>
            </div>
            <div>
              {[0, 1, 2].map((size) => (
                <button
                  aria-label={`Text size ${size + 1}`}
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
            detail="Stronger separation between fields and sheets"
            label="High-contrast mode"
            onChange={onContrast}
          />
        </section>
        <section className="settings-group">
          <h2>Data</h2>
          <BigSwitch
            checked={dataSaver}
            detail="Use fewer animations and less network data"
            label="Data saver"
            onChange={onDataSaver}
          />
          <button className="settings-link" onClick={onClear} type="button">
            <span className="settings-icon chilli-icon">
              <Icon name="trash" />
            </span>
            <span>
              <strong>Clear my data</strong>
              <small>Remove fields and check-ins from this phone</small>
            </span>
            <Icon name="chevron" />
          </button>
        </section>
        <section className="settings-group">
          <h2>About Crop Advisor</h2>
          <button className="settings-link" onClick={onHow} type="button">
            <span className="settings-icon">
              <Icon name="eye" />
            </span>
            <span>
              <strong>How suggestions work</strong>
              <small>Rules, model and your data</small>
            </span>
            <Icon name="chevron" />
          </button>
          <button className="settings-link" onClick={onStates} type="button">
            <span className="settings-icon">
              <Icon name="wifi" />
            </span>
            <span>
              <strong>Connection and permissions</strong>
              <small>See every system message</small>
            </span>
            <Icon name="chevron" />
          </button>
        </section>
      </div>
    </section>
  );
}

function SystemStates({
  onBack,
  onOpenFields,
  onOpenLocation,
  onOpenQuestions,
  onOpenSoilReview,
  onNotify,
}: {
  onBack: () => void;
  onOpenFields: () => void;
  onOpenLocation: () => void;
  onOpenQuestions: () => void;
  onOpenSoilReview: () => void;
  onNotify: (message: string, kind?: "tick" | "cross") => void;
}) {
  const [pendingAction, setPendingAction] = useState("");
  const [installOpen, setInstallOpen] = useState(false);
  const states: Array<{
    icon: IconName;
    title: string;
    copy: string;
    action: string;
    tone: string;
  }> = [
    {
      icon: "wifi",
      title: "You’re offline",
      copy: "Saved fields and crop results still open.",
      action: "Open saved results",
      tone: "soil-sandy",
    },
    {
      icon: "clock",
      title: "The network is slow",
      copy: "Your answers are safe. Rainfall may take a little longer.",
      action: "Try again",
      tone: "marigold",
    },
    {
      icon: "location",
      title: "Location is off",
      copy: "Choose your state, district and village instead.",
      action: "Enter location manually",
      tone: "cyan",
    },
    {
      icon: "mic",
      title: "Microphone is blocked",
      copy: "You can still answer every question by tapping.",
      action: "Choose by tapping",
      tone: "bougainvillea",
    },
    {
      icon: "camera",
      title: "Camera is blocked",
      copy: "Enter Soil Health Card numbers yourself.",
      action: "Enter values manually",
      tone: "indigo",
    },
    {
      icon: "alert",
      title: "Something went wrong",
      copy: "Your answers are safe. Try the last step once more.",
      action: "Try again",
      tone: "chilli",
    },
    {
      icon: "update",
      title: "An update is ready",
      copy: "Get the newest crop rules when you have a connection.",
      action: "Update now",
      tone: "lime",
    },
    {
      icon: "download",
      title: "Keep Crop Advisor on your phone",
      copy: "Open it like any other app, even with a weak signal.",
      action: "Install app",
      tone: "paddy",
    },
  ];

  const actOnState = (title: string) => {
    if (title === "You’re offline") return onOpenFields();
    if (title === "Location is off") return onOpenLocation();
    if (title === "Microphone is blocked") return onOpenQuestions();
    if (title === "Camera is blocked") return onOpenSoilReview();
    if (title === "Keep Crop Advisor on your phone") {
      setInstallOpen(true);
      return;
    }
    setPendingAction(title);
    window.setTimeout(() => {
      setPendingAction("");
      onNotify(title === "An update is ready" ? "Updated" : "Connected");
    }, 900);
  };

  return (
    <section className="states-screen screen">
      <InnerHeader onBack={onBack} title="System messages" />
      <div className="states-intro">
        <h1>Clear help when something changes</h1>
        <p>Every message says what happened, what is still safe and what to do next.</p>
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
            <h2>Checking rainfall…</h2>
            <p>Comparing the latest forecast with your saved location.</p>
          </div>
        </article>
        <article>
          <div className="loading-seed">
            <Icon name="sprout" />
          </div>
          <div>
            <h2>Saving on this phone…</h2>
            <p>Keep this screen open for a moment.</p>
          </div>
        </article>
      </div>
      <div className="state-card-list">
        {states.map((state) => (
          <article className={`system-state-card ${state.tone}`} key={state.title}>
            <span>
              <Icon name={state.icon} size={28} />
            </span>
            <div>
              <h2>{state.title}</h2>
              <p>{state.copy}</p>
            </div>
            <button
              disabled={pendingAction === state.title}
              onClick={() => actOnState(state.title)}
              type="button"
            >
              {pendingAction === state.title ? "Working…" : state.action}{" "}
              <Icon name="arrow" size={19} />
            </button>
          </article>
        ))}
      </div>
      <div className="toast-specimens">
        <h2>Sticker confirmations</h2>
        <StickerToast kind="tick" message="Saved" />
        <StickerToast kind="cross" message="Not saved" />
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
                <h2>Install Crop Advisor</h2>
              </div>
              <button aria-label="Close" onClick={() => setInstallOpen(false)} type="button">
                <Icon name="close" />
              </button>
            </div>
            <div className="install-steps">
              <p>
                <span>1</span>Open your browser menu.
              </p>
              <p>
                <span>2</span>Tap “Add to Home screen” or “Install app”.
              </p>
              <p>
                <span>3</span>Open Crop Advisor from the new icon.
              </p>
            </div>
            <PrimaryButton onClick={() => setInstallOpen(false)}>Got it</PrimaryButton>
          </div>
        </div>
      )}
    </section>
  );
}

function Home({
  locale,
  languageLabel,
  listening,
  setListening,
  onLanguage,
  onQuestions,
  onScan,
  onFields,
  onSettings,
}: {
  locale: Locale;
  languageLabel: string;
  listening: boolean;
  setListening: (value: boolean) => void;
  onLanguage: () => void;
  onQuestions: () => void;
  onScan: () => void;
  onFields: () => void;
  onSettings: () => void;
}) {
  const t = copy[locale];
  const useHomeVoice = () => {
    if (listening) return;
    setListening(true);
    window.setTimeout(() => {
      setListening(false);
      onQuestions();
    }, 1200);
  };

  return (
    <section className="home-screen screen">
      <div className="field-header">
        <div className="field-pattern" />
        <header className="home-topbar">
          <Logo light />
          <div className="utility-chips">
            <button aria-label={t.changeLanguage} onClick={onLanguage} type="button">
              <Icon name="language" size={18} />
              <span>{languageLabel}</span>
            </button>
            <button aria-label="Settings" onClick={onSettings} type="button">
              <Icon name="gear" size={20} />
            </button>
          </div>
        </header>
        <div className="field-greeting">
          <span>{t.homeGreeting}</span>
          <h1>Raichur</h1>
          <div className="season-chip">
            <Icon name="sprout" size={19} />
            {t.season}
          </div>
        </div>
        <div className="header-furrows">
          <span />
          <span />
          <span />
        </div>
        <div className="rain-strip">
          <span className="rain-icon">
            <Icon name="rain" size={29} />
          </span>
          <div>
            <small>{t.rainOutlook}</small>
            <strong>{t.rainDetail}</strong>
            <span>{t.weatherSource}</span>
          </div>
          <b>{t.rainfall}</b>
        </div>
      </div>

      <div className="home-actions">
        <PrimaryButton extraClass="find-crop-button" onClick={onQuestions}>
          {t.findCrop}
        </PrimaryButton>
        <div className="quiet-actions">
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
      <VoiceButton
        label={listening ? t.listening : t.voicePrompt}
        listening={listening}
        onClick={useHomeVoice}
      />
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

  const addField = () => {
    setBusy("Saving your field…");
    const nextField: SavedField = {
      id: Date.now(),
      name: fields.length ? `North plot ${fields.length + 1}` : "Home field",
      soil: fields.length % 2 ? "Red soil" : "Black / Regur soil",
      tone: fields.length % 2 ? "soil-red" : "soil-black",
      result: fields.length % 2 ? "Jowar · Good fit" : "Tur · Very good fit",
      date: "18 October 2025",
    };
    window.setTimeout(() => {
      setFields((current) => [...current, nextField]);
      setBusy("");
      showToast("Saved");
    }, 650);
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

  return (
    <main
      className={`app-shell text-size-${textSize} ${highContrast ? "high-contrast" : ""} ${dataSaver ? "data-saver" : ""} ${voiceOn ? "" : "voice-off"}`}
    >
      {screen === "splash" && <Splash />}
      {screen === "language" && <LanguagePicker locale={locale} onChoose={chooseLanguage} />}
      {screen === "location" && (
        <LocationScreen
          listening={listening}
          locale={locale}
          onContinue={() => setScreen("home")}
          setListening={setListening}
        />
      )}
      {screen === "home" && (
        <Home
          languageLabel={languageLabel}
          listening={listening}
          locale={locale}
          onLanguage={() => setScreen("language")}
          onFields={() => setScreen("fields")}
          onQuestions={() => {
            setQuestionStart(0);
            setScreen("questions");
          }}
          onScan={() => setScreen("scan")}
          onSettings={() => setScreen("settings")}
          setListening={setListening}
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
          onBack={() => {
            setQuestionStart(3);
            setScreen("questions");
          }}
          onEdit={(step) => {
            setQuestionStart(step);
            setScreen("questions");
          }}
          onSubmit={() => setScreen("analysing")}
        />
      )}
      {screen === "analysing" && <Analysing onDone={() => setScreen("results")} />}
      {screen === "results" && <Results answers={answers} locale={locale} />}
      {screen === "scan" && (
        <ScanFlow
          onBack={() => setScreen("home")}
          onCaptured={() => setScreen("soil-review")}
          onManual={() => setScreen("soil-review")}
        />
      )}
      {screen === "soil-review" && (
        <SoilCardReview onBack={() => setScreen("scan")} onDone={() => setScreen("home")} />
      )}
      {screen === "fields" && (
        <MyFields
          fields={fields}
          onAdd={addField}
          onBack={() => setScreen("home")}
          onCheckIn={(field) => {
            setActiveField(field);
            setScreen("check-in");
          }}
        />
      )}
      {screen === "check-in" && activeField && (
        <SeasonCheckIn
          field={activeField}
          onBack={() => setScreen("fields")}
          onSubmit={(answer, note) => {
            setFields((current) =>
              current.map((field) =>
                field.id === activeField.id
                  ? {
                      ...field,
                      checkIn: { answer, note, date: new Date().toLocaleDateString("en-IN") },
                    }
                  : field,
              ),
            );
            showToast("Saved");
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
            setBusy("Clearing saved data…");
            window.setTimeout(() => {
              setFields([]);
              setBusy("");
              showToast("Cleared");
            }, 650);
          }}
          onContrast={() => {
            setHighContrast(!highContrast);
            showToast("Saved");
          }}
          onDataSaver={() => {
            setDataSaver(!dataSaver);
            showToast("Saved");
          }}
          onHow={() => setScreen("how-it-works")}
          onLanguage={() => setScreen("language")}
          onStates={() => setScreen("system-states")}
          onTextSize={(value) => {
            setTextSize(value);
            showToast("Saved");
          }}
          onVoice={() => {
            setVoiceOn(!voiceOn);
            showToast("Saved");
          }}
          textSize={textSize}
          voiceOn={voiceOn}
        />
      )}
      {screen === "how-it-works" && <HowItWorks onBack={() => setScreen("settings")} />}
      {screen === "system-states" && (
        <SystemStates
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
      {busy && <ActionLoading label={busy} />}
    </main>
  );
}
