import { useState } from "react";
import { I18N_COPY, LANGUAGE_TILES, type Locale } from "../i18n";
import { API_BASE } from "../api/client";
import { type FieldLocation, KARNATAKA_DISTRICTS } from "../engine/advisor";
import { BrandMark, Icon, Logo } from "../components/Icons";
import { PrimaryButton, VoiceButton } from "../components/Chrome";
import { BottomSheet } from "../components/BottomSheet";

export function Splash({ locale }: { locale: Locale }) {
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

export function ServerUnreachableScreen({
  locale,
  retrying,
  onRetry,
  onContinueOffline,
}: {
  locale: Locale;
  retrying: boolean;
  onRetry: () => void;
  onContinueOffline: () => void;
}) {
  const t = I18N_COPY[locale];
  return (
    <section className="no-match-screen screen" aria-labelledby="server-unreachable-heading">
      <header className="simple-header">
        <Logo label={t.appTitle} />
      </header>
      <span className="review-icon">
        <Icon name="wifi" size={32} />
      </span>
      <h1 id="server-unreachable-heading" tabIndex={-1}>
        {t.serverUnreachableTitle}
      </h1>
      <p>
        {t.serverUnreachableBody.replace(
          "{url}",
          API_BASE || (typeof window !== "undefined" ? window.location.origin : ""),
        )}
      </p>
      <div className="server-unreachable-actions">
        <PrimaryButton disabled={retrying} icon="update" onClick={onRetry}>
          {retrying ? t.working : t.retry}
        </PrimaryButton>
        <button className="manual-button" onClick={onContinueOffline} type="button">
          {t.continueOffline} <Icon name="arrow" size={20} />
        </button>
      </div>
    </section>
  );
}

export function LanguagePicker({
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
        <h1 tabIndex={-1}>{t.chooseLanguage}</h1>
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

export function LocationScreen({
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
        <h1 tabIndex={-1}>{t.locationTitle}</h1>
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
        <BottomSheet
          icon="location"
          locale={locale}
          onClose={() => setSheetOpen(false)}
          title={t.manualTitle}
        >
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
          <p className="provenance-meta">{t.districtReferenceNote}</p>
          <PrimaryButton onClick={onContinue}>{t.saveLocation}</PrimaryButton>
        </BottomSheet>
      )}
      <VoiceButton
        label={listening ? t.listening : t.voicePrompt}
        listening={listening}
        onClick={useVoice}
      />
    </section>
  );
}
