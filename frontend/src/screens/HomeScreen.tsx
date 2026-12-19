import { useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import type { OutlookResponse, WeatherResponse } from "../api/client";
import type { FieldLocation } from "../engine/advisor";
import { Icon, Logo } from "../components/Icons";
import { PrimaryButton } from "../components/Chrome";
import { FieldTodayCard } from "../components/FieldTodayCard";
import { formatAgeDuration } from "../components/ProvenanceChip";
import type { SavedField } from "../engine/advisor";

const STALE_WEATHER_THRESHOLD_SECONDS = 15 * 60;

export function HomeScreen({
  locale,
  location,
  season,
  isOnline,
  weatherData,
  outlookData,
  weatherLoading,
  weatherCacheAgeSeconds,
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
  onOpenWhatsApp,
  fields = [],
  onFieldUpdate,
  onOpenCheckIn,
}: {
  locale: Locale;
  location: FieldLocation;
  season: string;
  isOnline: boolean;
  weatherData: WeatherResponse | null;
  outlookData: OutlookResponse | null;
  weatherLoading: boolean;
  weatherUpdatedAt?: string | null;
  weatherFromCache?: boolean;
  weatherCacheAgeSeconds: number;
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
  onOpenWhatsApp?: () => void;
  fields?: SavedField[];
  onFieldUpdate?: (fieldId: string | number, patch: Partial<SavedField>) => void;
  onOpenCheckIn?: (field: SavedField) => void;
}) {
  const t = I18N_COPY[locale];
  const [moreOpen, setMoreOpen] = useState(false);
  const [connectionOpen, setConnectionOpen] = useState(false);

  const daily = weatherData?.daily ?? [];
  const totalRain7d =
    weatherData?.status === "ok"
      ? Math.round(daily.reduce((sum, day) => sum + (day.precipitation_sum_mm ?? 0), 0))
      : null;

  const rainHeading = weatherLoading
    ? t.weatherLoading
    : weatherData?.status === "ok"
      ? outlookData?.status === "ok" && outlookData.mean_precipitation_mm != null
        ? t.outlookSummary
            .replace("{season}", season)
            .replace("{mm}", String(outlookData.mean_precipitation_mm))
            .replace("{level}", outlookData.rain_level || "")
        : t.rainOutlook
      : t.weatherUnavailable;

  const ageSeconds = weatherCacheAgeSeconds || weatherData?.cache_age_seconds || 0;
  const isStale = Boolean(
    weatherData && ((!isOnline && ageSeconds >= 0) || ageSeconds > STALE_WEATHER_THRESHOLD_SECONDS),
  );

  return (
    <section className="home-screen screen">
      <div className="field-header">
        <div className="field-pattern" />
        <header className="home-topbar">
          <Logo label={t.appTitle} light />
          <div className="utility-chips">
            <button
              aria-expanded={connectionOpen}
              aria-label={`${t.ux.connectionStatusTitle}: ${isOnline ? t.ux.onlineShort : t.ux.offlineShort}`}
              className={`connection-dot-btn ${isOnline ? "is-online" : "is-offline"}`}
              data-testid="home-connection-dot"
              onClick={() => setConnectionOpen((v) => !v)}
              type="button"
            >
              <span className="status-dot" aria-hidden="true" />
            </button>
            <button
              aria-label={`${languageLabel} (${t.changeLanguage})`}
              onClick={onLanguage}
              type="button"
            >
              <Icon name="language" size={18} />
              <span>{languageLabel}</span>
            </button>
            <button aria-label={t.settings} onClick={onSettings} type="button">
              <Icon name="gear" size={20} />
            </button>
          </div>
        </header>

        {connectionOpen && (
          <div className="connection-popover" data-testid="home-connection-popover" role="status">
            <div>
              <strong>{isOnline ? t.ux.onlineShort : t.ux.offlineShort}</strong>
              <p>{isOnline ? t.ux.onlineExplain : t.ux.offlineExplain}</p>
            </div>
            <button
              aria-label={t.dismiss}
              className="popover-close-btn"
              onClick={() => setConnectionOpen(false)}
              type="button"
            >
              <Icon name="close" size={16} />
            </button>
          </div>
        )}

        <div className="field-greeting">
          <span>{t.homeGreeting}</span>
          <h1 tabIndex={-1}>{location.district}</h1>
          <div className="season-chip">
            <Icon name="sprout" size={19} />
            {season}
          </div>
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
            {isStale && (
              <small className="card-stale-note" data-testid="home-card-stale-line">
                {t.ux.staleUpdatedAgo.replace("{age}", formatAgeDuration(ageSeconds))}
              </small>
            )}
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

        {/* At most two secondary actions visible cleanly above the fold */}
        <div className="quiet-actions home-secondary-row">
          <button onClick={onOpenAsk} type="button">
            <span className="quiet-icon scan-color">
              <Icon name="mic" size={28} />
            </span>
            <span>
              <strong>{t.askAdvisorTitle}</strong>
              <small>{t.askAdvisorHint}</small>
            </span>
            <Icon name="chevron" size={20} />
          </button>
          <button
            aria-expanded={moreOpen}
            className="home-more-toggle"
            data-testid="home-more-btn"
            onClick={() => setMoreOpen((v) => !v)}
            type="button"
          >
            <span className="quiet-icon field-color">
              <Icon name="field" size={28} />
            </span>
            <span>
              <strong>{t.ux.more}</strong>
              <small>
                {t.plannerTitle} · {t.mandiTitle} · {t.myFields}
              </small>
            </span>
            <Icon name="chevron" size={20} />
          </button>
        </div>

        {moreOpen && (
          <div className="quiet-actions home-more-drawer" data-testid="home-more-drawer">
            <button onClick={onOpenPlanner} type="button">
              <span className="quiet-icon field-color">
                <Icon name="calendar" size={26} />
              </span>
              <span>
                <strong>{t.plannerTitle}</strong>
                <small>{t.plannerHint}</small>
              </span>
              <Icon name="chevron" size={20} />
            </button>
            <button onClick={onOpenDays} type="button">
              <span className="quiet-icon scan-color">
                <Icon name="rain" size={26} />
              </span>
              <span>
                <strong>{t.daysAdvisorTitle}</strong>
                <small>{t.daysAdvisorHint}</small>
              </span>
              <Icon name="chevron" size={20} />
            </button>
            <button onClick={onOpenMandi} type="button">
              <span className="quiet-icon field-color">
                <Icon name="sprout" size={26} />
              </span>
              <span>
                <strong>{t.mandiTitle}</strong>
                <small>{t.mandiHint}</small>
              </span>
              <Icon name="chevron" size={20} />
            </button>
            <button onClick={onScan} type="button">
              <span className="quiet-icon scan-color">
                <Icon name="scan" size={26} />
              </span>
              <span>
                <strong>{t.scanCard}</strong>
                <small>{t.scanHint}</small>
              </span>
              <Icon name="chevron" size={20} />
            </button>
            <button onClick={onFields} type="button">
              <span className="quiet-icon field-color">
                <Icon name="field" size={26} />
              </span>
              <span>
                <strong>{t.myFields}</strong>
                <small>{t.fieldsHint}</small>
              </span>
              <Icon name="chevron" size={20} />
            </button>
            {onOpenWhatsApp && (
              <button data-testid="home-whatsapp-btn" onClick={onOpenWhatsApp} type="button">
                <span className="quiet-icon scan-color">
                  <Icon name="share" size={26} />
                </span>
                <span>
                  <strong>{t.ux.whatsappPage.navTitle}</strong>
                  <small>{t.ux.whatsappPage.navHint}</small>
                </span>
                <Icon name="chevron" size={20} />
              </button>
            )}
          </div>
        )}

        {fields.length > 0 && (
          <div className="home-today-list" data-testid="home-today-list">
            {fields.map((field) => (
              <FieldTodayCard
                field={field}
                isOnline={isOnline}
                key={field.id}
                locale={locale}
                onFieldUpdate={onFieldUpdate}
                onOpenCheckIn={onOpenCheckIn}
              />
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
