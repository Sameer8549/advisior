import { useEffect, useMemo, useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import {
  fetchRecommend,
  fetchWeather,
  type WeatherResponse,
} from "../api/client";
import type {
  RainLevel,
  Season,
  SoilType,
  WaterSource,
} from "../api/types";
import type { FieldLocation, UiCropResult } from "../engine/advisor";
import { recommendCropsOffline } from "../engine/offlineRecommend";
import {
  getCropGrowthMeta,
  getDefaultShowcaseDay,
  getLocalizedStageLabel,
  getStageForDay,
  normalizeCropId,
} from "../engine/growthStages";
import { localizeOptionValue } from "../engine/whyAnalysis";
import { CropIcon } from "../components/plants/CropIcon";
import { CropPlant } from "../components/plants/CropPlant";
import { Icon } from "../components/Icons";
import { VisualOptionTile } from "../components/whatsapp/VisualOptionTile";
import { renderWhatsAppCropCardPng } from "../components/whatsapp/whatsappCardExporter";

const LANG_PILLS: { code: Locale; short: string; label: string }[] = [
  { code: "en", short: "EN", label: "English" },
  { code: "kn", short: "ಕ", label: "ಕನ್ನಡ" },
  { code: "hi", short: "हि", label: "हिन्दी" },
  { code: "te", short: "తె", label: "తెలుగు" },
  { code: "ta", short: "தமிழ்", label: "தமிழ்" },
];

const SOIL_KEYS: SoilType[] = ["black", "red", "alluvial", "sandy", "laterite", "clay"];
const SEASON_KEYS: Season[] = ["kharif", "rabi", "zaid"];
const RAIN_KEYS: RainLevel[] = ["low", "medium", "high"];
const WATER_KEYS: WaterSource[] = ["rainfed", "borewell", "canal", "tank", "drip"];

const DEFAULT_WA_NUMBER = "14155238886";

export function WhatsAppCropAdvisorScreen({
  locale,
  location,
  onLocaleChange,
  onBack,
  onOpenScan,
  weatherData: initialWeather = null,
}: {
  locale: Locale;
  location: FieldLocation;
  onLocaleChange: (loc: Locale) => void;
  onBack: () => void;
  onOpenScan?: () => void;
  weatherData?: WeatherResponse | null;
}) {
  const t = I18N_COPY[locale];
  const tw = t.ux.whatsappPage;

  const [soil, setSoil] = useState<SoilType>("black");
  const [season, setSeason] = useState<Season>("kharif");
  const [rain, setRain] = useState<RainLevel>("medium");
  const [water, setWater] = useState<WaterSource>("rainfed");
  const [activeIndex, setActiveIndex] = useState(0);
  const [copied, setCopied] = useState(false);
  const [exporting, setExporting] = useState(false);

  const [serverCrops, setServerCrops] = useState<UiCropResult[] | null>(null);
  const [usingOffline, setUsingOffline] = useState(false);
  const [weather, setWeather] = useState<WeatherResponse | null>(initialWeather);

  const offlinePayload = useMemo(
    () =>
      recommendCropsOffline({
        soil,
        season,
        rain,
        water,
        locale,
      }),
    [soil, season, rain, water, locale],
  );

  // Hydrate with live /v1/recommend whenever selections or language change.
  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;
    fetchRecommend(
      { soil, season, rain, water, locale },
      controller.signal,
    )
      .then((res) => {
        if (cancelled) return;
        setServerCrops(res.recommendations);
        setUsingOffline(false);
      })
      .catch(() => {
        if (cancelled) return;
        setServerCrops(null);
        setUsingOffline(true);
      });
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [soil, season, rain, water, locale]);

  // Fetch live Open-Meteo 7-day weather once when not passed in.
  useEffect(() => {
    if (initialWeather?.status === "ok") {
      setWeather(initialWeather);
      return;
    }
    const controller = new AbortController();
    let cancelled = false;
    fetchWeather(location.lat, location.lon, controller.signal)
      .then((res) => {
        if (!cancelled) setWeather(res);
      })
      .catch(() => {
        if (!cancelled) setWeather(null);
      });
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [initialWeather, location.lat, location.lon]);

  const crops = serverCrops && serverCrops.length > 0 ? serverCrops : offlinePayload.recommendations;
  const safeIndex = Math.min(activeIndex, Math.max(0, crops.length - 1));
  const activeCrop = crops[safeIndex] ?? crops[0];

  const cropId = activeCrop ? normalizeCropId(activeCrop.name) : "jowar";
  const growthMeta = useMemo(() => getCropGrowthMeta(cropId), [cropId]);
  const [scrubDay, setScrubDay] = useState<number>(() =>
    getDefaultShowcaseDay(cropId, "flowering"),
  );

  useEffect(() => {
    setScrubDay(getDefaultShowcaseDay(cropId, "flowering"));
  }, [cropId]);

  const stageInfo = useMemo(
    () => getStageForDay(cropId, scrubDay),
    [cropId, scrubDay],
  );
  const stageLabel = getLocalizedStageLabel(cropId, stageInfo.stage, locale);

  const soilLabel = localizeOptionValue("soil", soil, locale);
  const seasonLabel = localizeOptionValue("season", season, locale);
  const rainLabel = localizeOptionValue("rain", rain, locale);
  const waterLabel = localizeOptionValue("water", water, locale);

  const weatherLine = useMemo(() => {
    const daily = weather?.daily ?? [];
    if (!weather || weather.status !== "ok" || daily.length === 0) return null;
    const tmaxVals = daily
      .map((d) => d.temp_max_c)
      .filter((v): v is number => v !== null);
    const tminVals = daily
      .map((d) => d.temp_min_c)
      .filter((v): v is number => v !== null);
    const totalRain = Math.round(
      daily.reduce((sum, d) => sum + (d.precipitation_sum_mm ?? 0), 0),
    );
    const tmax = tmaxVals.length ? Math.round(Math.max(...tmaxVals)) : "--";
    const tmin = tminVals.length ? Math.round(Math.min(...tminVals)) : "--";
    return tw.weatherLabel
      .replace("{mm}", String(totalRain))
      .replace("{tmin}", String(tmin))
      .replace("{tmax}", String(tmax));
  }, [weather, tw.weatherLabel]);

  const displayName = activeCrop ? activeCrop.local[locale] || activeCrop.name : "";
  const secondaryName =
    activeCrop && locale !== "en" && activeCrop.name.toLowerCase() !== displayName.toLowerCase()
      ? activeCrop.name
      : null;

  const answersLine = `${soilLabel} · ${seasonLabel} · ${rainLabel} · ${waterLabel}`;

  const whatsappMessage = useMemo(() => {
    if (!activeCrop) return "";
    const reason = activeCrop.why[0] || activeCrop.reason;
    const lines = [
      `*${tw.badge} — ${displayName}*${secondaryName ? ` (${secondaryName})` : ""}`,
      `${activeCrop.fit} (${activeCrop.score}/5) · ${activeCrop.water} · ${activeCrop.duration} · ${activeCrop.risk}`,
      reason,
      "",
      answersLine,
      ...(weatherLine ? [weatherLine] : []),
      tw.footerLine,
    ];
    return lines.join("\n");
  }, [activeCrop, displayName, secondaryName, answersLine, weatherLine, tw.badge, tw.footerLine]);

  const waDeepLink = `https://wa.me/${DEFAULT_WA_NUMBER}?text=${encodeURIComponent(whatsappMessage)}`;

  const handleDownloadPng = async () => {
    if (!activeCrop || exporting) return;
    setExporting(true);
    try {
      const blob = await renderWhatsAppCropCardPng({
        crop: activeCrop,
        displayName,
        secondaryName,
        answersLine,
        weatherLine,
        stageLabel: `${stageLabel} · ${tw.dayLabel.replace("{day}", String(scrubDay))}`,
        footerLine: tw.footerLine,
      });
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `advisior-${cropId}.png`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } finally {
      setExporting(false);
    }
  };

  const handleShareImage = async () => {
    if (!activeCrop || exporting) return;
    setExporting(true);
    try {
      const blob = await renderWhatsAppCropCardPng({
        crop: activeCrop,
        displayName,
        secondaryName,
        answersLine,
        weatherLine,
        stageLabel: `${stageLabel} · ${tw.dayLabel.replace("{day}", String(scrubDay))}`,
        footerLine: tw.footerLine,
      });
      if (blob && typeof navigator !== "undefined" && navigator.share) {
        const file = new File([blob], `advisior-${cropId}.png`, { type: "image/png" });
        const canShareFile =
          typeof navigator.canShare === "function" ? navigator.canShare({ files: [file] }) : false;
        if (canShareFile) {
          await navigator.share({
            files: [file],
            text: whatsappMessage,
            title: displayName,
          });
          return;
        }
      }
      if (blob) {
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `advisior-${cropId}.png`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
      }
      window.open(waDeepLink, "_blank", "noopener,noreferrer");
    } catch {
      // User cancelled share sheet
    } finally {
      setExporting(false);
    }
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(whatsappMessage);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  return (
    <section className="screen wa-page-screen" data-testid="whatsapp-advisor-page">
      <header className="wa-page-header">
        <button
          aria-label={tw.backToApp}
          className="wa-back-btn"
          onClick={onBack}
          type="button"
        >
          <Icon name="back" size={20} />
          <span>{tw.backToApp}</span>
        </button>

        <div aria-label={t.chooseLanguage} className="wa-lang-pills" role="group">
          {LANG_PILLS.map((pill) => (
            <button
              aria-label={pill.label}
              aria-pressed={locale === pill.code}
              className={`wa-lang-pill ${locale === pill.code ? "is-active" : ""}`}
              data-testid={`wa-lang-${pill.code}`}
              key={pill.code}
              onClick={() => onLocaleChange(pill.code)}
              type="button"
            >
              {pill.short}
            </button>
          ))}
        </div>
      </header>

      <div className="wa-page-hero">
        <span className="wa-badge">{tw.badge}</span>
        <h1>{tw.headline}</h1>
        <p>{tw.subline}</p>
        {onOpenScan && (
          <button className="wa-scan-pill" onClick={onOpenScan} type="button">
            <Icon name="scan" size={18} />
            <span>{tw.scanSoil}</span>
          </button>
        )}
      </div>

      <div className="wa-page-grid">
        {/* Left column: Visual image-option pickers */}
        <div className="wa-picker-col">
          <div className="wa-section-card">
            <h2>{tw.stepSoil}</h2>
            <div className="wa-tile-grid wa-cols-3">
              {SOIL_KEYS.map((key) => (
                <VisualOptionTile
                  key={key}
                  kind="soil"
                  label={localizeOptionValue("soil", key, locale)}
                  onSelect={() => {
                    setSoil(key);
                    setActiveIndex(0);
                  }}
                  selected={soil === key}
                  value={key}
                />
              ))}
            </div>
          </div>

          <div className="wa-section-card">
            <h2>{tw.stepSeason}</h2>
            <div className="wa-tile-grid wa-cols-3">
              {SEASON_KEYS.map((key) => (
                <VisualOptionTile
                  key={key}
                  kind="season"
                  label={localizeOptionValue("season", key, locale)}
                  onSelect={() => {
                    setSeason(key);
                    setActiveIndex(0);
                  }}
                  selected={season === key}
                  value={key}
                />
              ))}
            </div>
          </div>

          <div className="wa-section-card">
            <h2>{tw.stepRain}</h2>
            <div className="wa-tile-grid wa-cols-3">
              {RAIN_KEYS.map((key) => (
                <VisualOptionTile
                  key={key}
                  kind="rain"
                  label={localizeOptionValue("rain", key, locale)}
                  onSelect={() => {
                    setRain(key);
                    setActiveIndex(0);
                  }}
                  selected={rain === key}
                  value={key}
                />
              ))}
            </div>
          </div>

          <div className="wa-section-card">
            <h2>{tw.stepWater}</h2>
            <div className="wa-tile-grid wa-cols-3">
              {WATER_KEYS.map((key) => (
                <VisualOptionTile
                  key={key}
                  kind="water"
                  label={localizeOptionValue("water", key, locale)}
                  onSelect={() => {
                    setWater(key);
                    setActiveIndex(0);
                  }}
                  selected={water === key}
                  value={key}
                />
              ))}
            </div>
          </div>
        </div>

        {/* Right column: Live dynamic crop poster + WhatsApp bubble preview & share actions */}
        <div className="wa-preview-col">
          <div className="wa-section-card wa-live-card">
            <div className="wa-live-head">
              <h2>{tw.liveResults}</h2>
              {usingOffline && <span className="wa-offline-pill">{tw.offlineNote}</span>}
            </div>

            <div className="wa-crop-tabs" role="tablist">
              {crops.slice(0, 3).map((item, idx) => {
                const name = item.local[locale] || item.name;
                return (
                  <button
                    aria-selected={safeIndex === idx}
                    className={`wa-crop-tab ${item.tone} ${safeIndex === idx ? "is-active" : ""}`}
                    data-testid={`wa-crop-tab-${idx}`}
                    key={item.name}
                    onClick={() => setActiveIndex(idx)}
                    role="tab"
                    type="button"
                  >
                    <CropIcon cropId={normalizeCropId(item.name)} size={18} />
                    <span>{name}</span>
                  </button>
                );
              })}
            </div>

            {activeCrop && (
              <div className={`wa-crop-poster ${activeCrop.tone}`}>
                <div className="wa-crop-poster-top">
                  <div>
                    <h3>{displayName}</h3>
                    {secondaryName && <small>{secondaryName}</small>}
                    <div className="wa-fit-pill">
                      <strong>{activeCrop.fit}</strong> · {activeCrop.score}/5
                    </div>
                  </div>
                  <div className="wa-crop-poster-plant">
                    <CropPlant
                      cropId={cropId}
                      day={scrubDay}
                      locale={locale}
                      size="md"
                      stage={stageInfo.stage}
                    />
                  </div>
                </div>

                <div className="wa-furrow-strip" aria-label={`${activeCrop.score} out of 5`}>
                  {[1, 2, 3, 4, 5].map((n) => (
                    <span className={n <= activeCrop.score ? "is-filled" : ""} key={n} />
                  ))}
                </div>

                <div className="wa-scrubber-row">
                  <label htmlFor="wa-stage-range">
                    {tw.stageScrubber}: <strong>{stageLabel}</strong> ({tw.dayLabel.replace("{day}", String(scrubDay))})
                  </label>
                  <input
                    id="wa-stage-range"
                    max={growthMeta.durationMax}
                    min={1}
                    onChange={(e) => setScrubDay(Number(e.target.value))}
                    type="range"
                    value={scrubDay}
                  />
                </div>

                <div className="wa-stats-row">
                  <span>{activeCrop.water}</span>
                  <span>{activeCrop.duration}</span>
                  <span>{activeCrop.risk}</span>
                </div>

                <p className="wa-poster-reason">{activeCrop.why[0] || activeCrop.reason}</p>
              </div>
            )}

            <p className="wa-weather-line">
              <Icon name="cloud" size={16} />{" "}
              <span>{weatherLine ?? tw.weatherUnavailable}</span>
            </p>
          </div>

          <div className="wa-section-card wa-chat-card">
            <h2>{tw.previewTitle}</h2>
            <div className="wa-bubble-shell">
              <div className="wa-bubble">
                <pre className="wa-bubble-text">{whatsappMessage}</pre>
              </div>
            </div>

            <div className="wa-actions-stack">
              <button
                className="wa-btn-primary"
                data-testid="wa-share-image-btn"
                disabled={exporting || !activeCrop}
                onClick={handleShareImage}
                type="button"
              >
                <Icon name="share" size={20} />
                <span>{tw.shareImage}</span>
              </button>

              <div className="wa-actions-pair">
                <button
                  className="wa-btn-secondary"
                  data-testid="wa-download-png-btn"
                  disabled={exporting || !activeCrop}
                  onClick={handleDownloadPng}
                  type="button"
                >
                  <Icon name="download" size={18} />
                  <span>{tw.downloadPng}</span>
                </button>
                <button
                  className="wa-btn-secondary"
                  data-testid="wa-copy-btn"
                  onClick={handleCopy}
                  type="button"
                >
                  <Icon name="check" size={18} />
                  <span>{copied ? tw.copied : tw.copyText}</span>
                </button>
              </div>

              <a
                className="wa-btn-bot-link"
                data-testid="wa-open-bot-link"
                href={waDeepLink}
                rel="noreferrer"
                target="_blank"
              >
                <Icon name="phone" size={18} />
                <span>{tw.openBot}</span>
              </a>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
