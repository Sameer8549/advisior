import { I18N_COPY, type Locale } from "../i18n";
import type { OutlookResponse, WeatherResponse } from "../api/client";
import type { FieldLocation } from "../engine/advisor";
import { Icon, Logo } from "../components/Icons";
import { PrimaryButton, VoiceButton } from "../components/Chrome";
import { ProvenanceChip } from "../components/ProvenanceChip";

export function HomeScreen({
  locale,
  location,
  season,
  isOnline,
  weatherData,
  outlookData,
  weatherLoading,
  weatherUpdatedAt,
  weatherFromCache,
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
}: {
  locale: Locale;
  location: FieldLocation;
  season: string;
  isOnline: boolean;
  weatherData: WeatherResponse | null;
  outlookData: OutlookResponse | null;
  weatherLoading: boolean;
  weatherUpdatedAt: string | null;
  weatherFromCache: boolean;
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
}) {
  const t = I18N_COPY[locale];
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

  const isWeatherOk = weatherData?.status === "ok";

  return (
    <section className="home-screen screen">
      <div className="field-header">
        <div className="field-pattern" />
        <header className="home-topbar">
          <Logo label={t.appTitle} light />
          <div className="utility-chips">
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
        <div className="field-greeting">
          <span>{t.homeGreeting}</span>
          <h1 tabIndex={-1}>{location.district}</h1>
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
            <ProvenanceChip
              cacheAgeSeconds={weatherCacheAgeSeconds || weatherData?.cache_age_seconds}
              cached={Boolean(weatherFromCache || weatherData?.cached)}
              compact
              fetchedAt={weatherData?.fetched_at || weatherUpdatedAt}
              locale={locale}
              source={weatherData?.source || t.weatherLiveSource}
              unavailable={!weatherLoading && !isWeatherOk}
            />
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
