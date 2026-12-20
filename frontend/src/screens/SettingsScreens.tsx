import { Fragment, useState } from "react";
import { I18N_COPY, LANGUAGE_TILES, type Locale, isReviewedLanguage } from "../i18n";
import { API_BASE, type PushStatusResponse, fetchPushStatus } from "../api/client";
import { useCachedQuery } from "../api/useCachedQuery";
import type { IconName } from "../engine/advisor";
import { Icon } from "../components/Icons";
import { BigSwitch, InnerHeader, PrimaryButton, StickerToast } from "../components/Chrome";
import { ProvenanceChip } from "../components/ProvenanceChip";
import { BottomSheet } from "../components/BottomSheet";

export function SettingsScreen({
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
  onEthics,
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
  onEthics?: () => void;
}) {
  const t = I18N_COPY[locale];
  const language = LANGUAGE_TILES.find((item) => item.locale === locale)?.label ?? "English";
  const {
    data: pushStatus,
    updatedAt,
    fromCache,
    cacheAgeSeconds,
  } = useCachedQuery<PushStatusResponse>("push:status", (signal) => fetchPushStatus(signal), {
    staleTimeMs: 5 * 60 * 1000,
  });

  return (
    <section className="settings-screen screen">
      <InnerHeader asHeading backLabel={t.back} onBack={onBack} title={t.settings} />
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
                  aria-label={`A (${t.textSize} ${size + 1})`}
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
              <ProvenanceChip
                cacheAgeSeconds={cacheAgeSeconds}
                cached={fromCache}
                compact
                fetchedAt={updatedAt}
                locale={locale}
                source={`Storage (${pushStatus.storage_backend})`}
              />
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
          {onEthics && (
            <button className="settings-link" data-testid="settings-ethics-btn" onClick={onEthics} type="button">
              <span className="settings-icon">
                <Icon name="alert" />
              </span>
              <span>
                <strong>{t.ux.ethicsPage.title}</strong>
                <small>{t.ux.ethicsPage.navHint}</small>
              </span>
              <Icon name="chevron" />
            </button>
          )}
          {!isReviewedLanguage(locale) && (
            <div className="push-status-card" role="note">
              <strong>{language}</strong>
              <p>{t.aiNotice}</p>
            </div>
          )}
          <div className="settings-build-about" data-testid="about-build-stamp">
            <strong>Build</strong>
            <small>
              {__APP_BUILD_SHA__} · {__APP_BUILD_TIME__}
            </small>
          </div>
        </section>
        <footer className="settings-build-footer" data-testid="settings-build-footer">
          {import.meta.env.DEV ? "DEV · " : ""}
          {__APP_BUILD_SHA__} · {__APP_BUILD_TIME__}
        </footer>
      </div>
    </section>
  );
}

export function HowItWorksScreen({ locale, onBack }: { locale: Locale; onBack: () => void }) {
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

export function SystemStatesScreen({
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
        <BottomSheet
          icon="download"
          locale={locale}
          onClose={() => setInstallOpen(false)}
          sheetClass="install-sheet"
          title={t.installAppTitle}
        >
          <div className="install-steps">
            {t.installSteps.map((stepText, idx) => (
              <p key={stepText}>
                <span>{idx + 1}</span>
                {stepText}
              </p>
            ))}
          </div>
          <PrimaryButton onClick={() => setInstallOpen(false)}>{t.gotIt}</PrimaryButton>
        </BottomSheet>
      )}
    </section>
  );
}
