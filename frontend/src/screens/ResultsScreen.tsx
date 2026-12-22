import { Suspense, lazy, useMemo, useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import {
  type AdvisorDaysResponse,
  type InsightsResponse,
  type WeatherResponse,
  fetchInsights,
  fetchRecommend,
  speakText,
} from "../api/client";
import type {
  CropFactorBreakdown,
  RainLevel,
  RecommendRequest,
  Season,
  SoilTest,
  SoilType,
  WaterSource,
} from "../api/types";
import type { PublicWhatsAppConfig } from "../api/usePublicConfig";
import { useCachedQuery } from "../api/useCachedQuery";
import { WhatsAppResultsLink } from "../components/WhatsAppStickyButton";
import { recommendCropsOffline } from "../engine/offlineRecommend";
import {
  type Answers,
  type AskCropContextInput,
  type FieldLocation,
  RAIN_UI_TO_ENUM,
  SEASON_UI_TO_ENUM,
  SOIL_UI_TO_ENUM,
  type SoilCardValues,
  type UiCropResult,
  type UiRecommendPayload,
  WATER_UI_TO_ENUM,
} from "../engine/advisor";
import {
  getDefaultShowcaseDay,
  getLocalizedStageLabel,
  getStageForDay,
  normalizeCropId,
} from "../engine/growthStages";
import { buildFriendlySourcesList, buildInsightsSummaryChips } from "../engine/whyAnalysis";
import { CropIcon } from "../components/plants/CropIcon";
import { CropPlant } from "../components/plants/CropPlant";
import { GrowthScrubber } from "../components/GrowthScrubber";
import { Icon } from "../components/Icons";
import { ActionLoading } from "../components/Chrome";
const CompareSheet = lazy(() =>
  import("../components/FieldSheets").then((m) => ({ default: m.CompareSheet })),
);
const FitBreakdownSheet = lazy(() =>
  import("../components/FieldSheets").then((m) => ({ default: m.FitBreakdownSheet })),
);
const ShareSheet = lazy(() =>
  import("../components/FieldSheets").then((m) => ({ default: m.ShareSheet })),
);
const WhySheet = lazy(() =>
  import("../components/FieldSheets").then((m) => ({ default: m.WhySheet })),
);
const SourcesSheet = lazy(() =>
  import("../components/SourcesSheet").then((m) => ({ default: m.SourcesSheet })),
);

const FACTOR_ICON_MAP = {
  soil: "field",
  season: "calendar",
  rain: "rain",
  water: "water",
  soil_test: "sprout",
} as const;

function DataDrivenFurrowFit({
  crop,
  locale,
  hintLabel,
  onClick,
}: {
  crop: UiCropResult;
  locale: Locale;
  hintLabel: string;
  onClick: () => void;
}) {
  const t = I18N_COPY[locale];
  const factorByKey = new Map<string, CropFactorBreakdown>(
    (crop.breakdown?.factors ?? []).map((f) => [f.factor, f]),
  );

  // Always render 5 furrows aligned to agronomic factors (soil_test fills when added)
  const orderedKeys = ["soil", "season", "rain", "water", "soil_test"] as const;

  return (
    <button
      className="result-fit result-fit-button result-fit-fullwidth"
      onClick={onClick}
      type="button"
    >
      <div className="result-fit-headline">
        <strong>{crop.fit}</strong>
        <span>{crop.score}/5</span>
      </div>
      <div className="data-furrows-list">
        {orderedKeys.map((key) => {
          const factor = factorByKey.get(key);
          const pct =
            factor && factor.max_points > 0
              ? Math.max(
                  8,
                  Math.min(100, Math.round((factor.score_points / factor.max_points) * 100)),
                )
              : 0;
          const label = t.ux.furrowFactors[key] || key;
          const matchClass = factor ? `match-${factor.match}` : "match-empty";
          return (
            <div className={`data-furrow-row ${matchClass}`} data-furrow-factor={key} key={key}>
              <span className="furrow-factor-label">
                <Icon name={FACTOR_ICON_MAP[key]} size={13} />
                <span>{label}</span>
              </span>
              <span className="furrow-track" aria-hidden="true">
                <i style={{ width: `${pct}%` }} />
              </span>
              <small>{factor ? `${factor.score_points}/${factor.max_points}` : "--"}</small>
            </div>
          );
        })}
      </div>
      <div className="result-fit-cue">
        <span>{hintLabel}</span>
        <Icon name="chevron" size={14} />
      </div>
    </button>
  );
}

function NoStrongMatch({
  locale,
  crops,
  improve,
}: {
  locale: Locale;
  crops: UiCropResult[];
  improve: string[];
}) {
  const t = I18N_COPY[locale];
  return (
    <section className="no-match-screen screen">
      <span className="review-icon">
        <Icon name="field" />
      </span>
      <h1 tabIndex={-1}>{t.noStrongMatchTitle}</h1>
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

export function ResultsScreen({
  locale,
  answers,
  location,
  soilCard,
  soilTest,
  cardRecommendations,
  offlineMode = false,
  dataSaver = false,
  weatherData,
  weatherUpdatedAt,
  weatherFromCache,
  daysData,
  whatsappConfig,
  onBack,
  onOpenPlanner,
  onOpenAsk,
  onOpenScan,
  onSaveToFields,
}: {
  locale: Locale;
  answers: Answers;
  location: FieldLocation;
  soilCard: SoilCardValues | null;
  soilTest?: SoilTest | null;
  cardRecommendations?: string[];
  offlineMode?: boolean;
  dataSaver?: boolean;
  weatherData?: WeatherResponse | null;
  weatherUpdatedAt?: string | null;
  weatherFromCache?: boolean;
  daysData?: AdvisorDaysResponse | null;
  whatsappConfig?: PublicWhatsAppConfig | null;
  onBack?: () => void;
  onOpenPlanner?: (cropId: string) => void;
  onOpenAsk: (context?: AskCropContextInput) => void;
  onOpenScan?: () => void;
  onSaveToFields?: (crop: UiCropResult) => Promise<void> | void;
}) {
  const t = I18N_COPY[locale];
  const [active, setActive] = useState(0);
  const [moreOpen, setMoreOpen] = useState(false);
  const [scrubberOpen, setScrubberOpen] = useState(false);
  const [whyOpen, setWhyOpen] = useState(false);
  const [breakdownTab, setBreakdownTab] = useState<"past" | "now" | "next" | null>(null);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [compareOpen, setCompareOpen] = useState(false);
  const [shareOpen, setShareOpen] = useState(false);
  const [saved, setSaved] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [scrubDaysByCrop, setScrubDaysByCrop] = useState<Record<string, number>>({});
  const [hasScrubbed, setHasScrubbed] = useState(false);

  void onOpenPlanner;

  const soilEnum = (SOIL_UI_TO_ENUM[answers.soil] || "black") as SoilType;
  const seasonEnum = (SEASON_UI_TO_ENUM[answers.season] || "kharif") as Season;
  const rainEnum = (RAIN_UI_TO_ENUM[answers.rain] || "medium") as RainLevel;
  const waterEnum = (WATER_UI_TO_ENUM[answers.water] || "rainfed") as WaterSource;
  const soilSig = soilCard ? `${soilCard.n}-${soilCard.p}-${soilCard.k}-${soilCard.ph}` : "none";
  const soilTestSig = soilTest
    ? `${soilTest.n}-${soilTest.p}-${soilTest.k}-${soilTest.ph}-${soilTest.ec}-${soilTest.oc}-${soilTest.n_rating}-${soilTest.p_rating}-${soilTest.k_rating}`
    : "none";
  const queryKey = offlineMode
    ? null
    : `recommend:${soilEnum}:${seasonEnum}:${rainEnum}:${waterEnum}:${soilSig}:${soilTestSig}:${locale}`;

  const reqPayload: RecommendRequest = {
    soil: soilEnum,
    season: seasonEnum,
    rain: rainEnum,
    water: waterEnum,
    ...(soilCard ? { soil_card: soilCard } : {}),
    ...(soilTest ? { soil_test: soilTest } : {}),
    locale,
  };

  const { data, isLoading, error } = useCachedQuery<UiRecommendPayload>(
    queryKey,
    (signal) => fetchRecommend(reqPayload, signal),
    { staleTimeMs: 10 * 60 * 1000 },
  );

  const offlinePayload = useMemo<UiRecommendPayload | null>(() => {
    if (!offlineMode && !(error && !data)) return null;
    return recommendCropsOffline(reqPayload);
  }, [
    offlineMode,
    error,
    data,
    soilEnum,
    seasonEnum,
    rainEnum,
    waterEnum,
    soilCard,
    soilTest,
    locale,
  ]);

  const resolvedData = data || offlinePayload;
  const crops = resolvedData?.recommendations ?? [];
  const activeCrop = crops[Math.min(active, Math.max(0, crops.length - 1))] ?? null;
  const activeCropId = activeCrop ? normalizeCropId(activeCrop.name) : null;

  const insightsQueryKey = activeCropId
    ? `insights-res:${activeCropId}:${location.lat.toFixed(2)}:${location.lon.toFixed(2)}:${soilEnum}:${seasonEnum}:${locale}`
    : null;
  const insightsQuery = useCachedQuery<InsightsResponse>(
    offlineMode ? null : insightsQueryKey,
    (signal) =>
      fetchInsights(
        {
          crop_id: activeCropId || "rice",
          lat: location.lat,
          lon: location.lon,
          state: location.state,
          district: location.district,
          season: seasonEnum,
          soil: soilEnum,
          ...(soilTest ? { soil_test: soilTest } : {}),
          locale,
        },
        signal,
      ),
    { staleTimeMs: 5 * 60 * 1000 },
  );

  if (!offlineMode && isLoading && !data && !error) {
    return <ActionLoading label={t.loadingResults} safeNote={t.loadingWorkSafe} />;
  }

  if (!resolvedData || crops.length === 0 || !activeCrop || !activeCropId) {
    return (
      <section className="no-match-screen screen">
        <span className="review-icon">
          <Icon name="alert" />
        </span>
        <h1 tabIndex={-1}>{t.resultsUnavailable}</h1>
      </section>
    );
  }

  if (resolvedData.no_strong_match) {
    return <NoStrongMatch crops={crops} improve={resolvedData.improve} locale={locale} />;
  }

  const crop = activeCrop;
  const cropId = activeCropId;
  const scrubDay = scrubDaysByCrop[cropId] ?? getDefaultShowcaseDay(cropId, "flowering");
  const stageInfo = getStageForDay(cropId, scrubDay);
  const stageLabel = getLocalizedStageLabel(cropId, stageInfo.stage, locale);

  const primaryCropName = crop.local[locale] || crop.name;
  const showEnglishSecondary =
    locale !== "en" && crop.name.trim().toLowerCase() !== primaryCropName.trim().toLowerCase();

  const currentCropEffect = resolvedData.soil_test_effect?.find(
    (e) => e.crop_id.toLowerCase() === crop.name.toLowerCase(),
  );
  const insightsChips = buildInsightsSummaryChips(insightsQuery.data, locale);
  const friendlySources = buildFriendlySourcesList({
    insights: insightsQuery.data,
    weather: weatherData,
    weatherFetchedAt: weatherUpdatedAt,
    weatherCached: weatherFromCache,
    rulesTodoVerify: resolvedData.sources?.some((s) => s.verification === "TODO-VERIFY"),
    locale,
  });
  const hasPendingReview = friendlySources.some((s) => s.pendingReview);

  const askPayload: AskCropContextInput = {
    crop_id: cropId,
    crop_name: primaryCropName,
    soil: soilEnum,
    season: seasonEnum,
    rain: rainEnum,
    water: waterEnum,
  };

  return (
    <section className={`results-screen screen ${crop.tone}`}>
      <div className="result-pattern" />

      {/* Clean Top Bar: Back | 1 of 3 | Listen | More */}
      <header className="result-topbar">
        <div className="result-topbar-left">
          {onBack && (
            <button aria-label={t.back} className="result-back-btn" onClick={onBack} type="button">
              <Icon name="back" size={18} />
            </button>
          )}
          <span className="rank-pill" data-testid="results-counter">
            {t.ux.resultsCounter
              .replace("{index}", String(active + 1))
              .replace("{total}", String(crops.length))}
          </span>
        </div>

        <div className="result-topbar-right">
          <button
            aria-label={t.listen}
            className={speaking ? "is-speaking" : ""}
            onClick={() => {
              setSpeaking(true);
              void speakText(`${primaryCropName}. ${crop.fit}. ${crop.reason}`, locale, () =>
                setSpeaking(false),
              );
            }}
            type="button"
          >
            <Icon name="speaker" size={18} />
            <span>{t.listen}</span>
          </button>

          <div className="result-more-wrap">
            <button
              aria-expanded={moreOpen}
              data-testid="results-more-btn"
              onClick={() => setMoreOpen((v) => !v)}
              type="button"
            >
              <Icon name="gear" size={18} />
              <span>{t.ux.more}</span>
            </button>

            {moreOpen && (
              <div className="result-more-menu" data-testid="results-more-menu" role="menu">
                <button
                  onClick={() => {
                    setMoreOpen(false);
                    if (!saved) {
                      setSaved(true);
                      void onSaveToFields?.(crop);
                    }
                  }}
                  role="menuitem"
                  type="button"
                >
                  <Icon name={saved ? "check" : "save"} size={16} />
                  <span>{saved ? t.saved : t.save}</span>
                </button>
                <button
                  onClick={() => {
                    setMoreOpen(false);
                    setShareOpen(true);
                  }}
                  role="menuitem"
                  type="button"
                >
                  <Icon name="share" size={16} />
                  <span>{t.share}</span>
                </button>
                <button
                  onClick={() => {
                    setMoreOpen(false);
                    setCompareOpen(true);
                  }}
                  role="menuitem"
                  type="button"
                >
                  <Icon name="field" size={16} />
                  <span>{t.compareAll3}</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Top Crop Switcher Tabs with Crop Icons */}
      <nav aria-label={t.compareTop3} className="crop-top-tabs" role="tablist">
        {crops.map((item, idx) => {
          const cid = normalizeCropId(item.name);
          const tabLabel = item.local[locale] || item.name;
          return (
            <button
              aria-selected={active === idx}
              className={`crop-top-tab ${active === idx ? "is-active" : ""}`}
              data-crop-tab={cid}
              key={item.name}
              onClick={() => {
                setHasScrubbed(false);
                setMoreOpen(false);
                setActive(idx);
              }}
              role="tab"
              type="button"
            >
              <CropIcon cropId={cid} size={18} />
              <span>{tabLabel}</span>
            </button>
          );
        })}
      </nav>

      <div aria-live="polite" className="sr-only">
        {t.resultsUpdatedAnnouncement
          .replace("{count}", String(crops.length))
          .replace("{top}", primaryCropName)}
      </div>

      {/* Main Clutter-Free Poster Stage (strict clip, zero neighbor bleed) */}
      <div className="poster-stage" key={crop.name}>
        <div className="poster-hero">
          <div className="poster-hero-copy">
            <div className="crop-title">
              <h1 tabIndex={-1}>{primaryCropName}</h1>
              {showEnglishSecondary && <small>{crop.name}</small>}
            </div>
            <p className="poster-lead-reason">{crop.reason}</p>
            <button
              aria-expanded={scrubberOpen}
              className="hero-stage-pill"
              data-testid="toggle-growth-scrubber"
              onClick={() => setScrubberOpen((v) => !v)}
              type="button"
            >
              <Icon name="sprout" size={14} />
              <span>
                {stageLabel} ·{" "}
                {t.growthDayReadout
                  .replace("{day}", String(stageInfo.day))
                  .replace("{max}", String(stageInfo.maxDay))}
              </span>
            </button>
          </div>
          <div className="poster-hero-plant">
            <CropPlant
              animateTransition={hasScrubbed}
              cropId={cropId}
              day={scrubDay}
              locale={locale}
              size="lg"
              soilType={soilEnum}
              stage={stageInfo.stage}
            />
          </div>
        </div>

        {scrubberOpen && (
          <GrowthScrubber
            cropId={cropId}
            day={scrubDay}
            locale={locale}
            onChangeDay={(nextDay) => {
              setHasScrubbed(true);
              setScrubDaysByCrop((prev) => ({ ...prev, [cropId]: nextDay }));
            }}
            seasonKey={seasonEnum}
          />
        )}

        {/* Data-Driven 5-Furrow Fit Card at Full Width */}
        <DataDrivenFurrowFit
          crop={crop}
          hintLabel={t.fitTapHint}
          locale={locale}
          onClick={() => {
            setWhyOpen(false);
            setBreakdownTab("now");
          }}
        />

        {/* <= 3 Concise Data Chips from /v1/insights */}
        {insightsChips.length > 0 && (
          <div className="insights-summary-chips" data-testid="results-insights-chips">
            {insightsChips.map((label) => (
              <button
                className="insights-summary-chip"
                key={label}
                onClick={() => {
                  setWhyOpen(false);
                  setBreakdownTab("past");
                }}
                type="button"
              >
                {label}
              </button>
            ))}
          </div>
        )}

        {/* Soil Test Effect / Printed Card Advice (when farmer provided soil test) */}
        {currentCropEffect &&
          (currentCropEffect.score_delta !== 0 ||
            currentCropEffect.original_rank !== currentCropEffect.new_rank ||
            (currentCropEffect.reasons_text?.length ?? 0) > 0 ||
            (currentCropEffect.reasons?.length ?? 0) > 0) && (
            <aside aria-label={t.soilTestChangedTitle} className="soil-test-effect-card">
              <header className="soil-test-effect-header">
                <Icon name="sprout" size={18} />
                <strong>{t.soilTestChangedTitle}</strong>
              </header>
              <div className="soil-test-effect-stats">
                {currentCropEffect.original_rank !== currentCropEffect.new_rank && (
                  <span className="effect-rank-badge">
                    #{currentCropEffect.original_rank} → #{currentCropEffect.new_rank}
                  </span>
                )}
                <span className="effect-delta-badge">
                  {currentCropEffect.score_delta > 0
                    ? `+${currentCropEffect.score_delta} pts`
                    : currentCropEffect.score_delta < 0
                      ? `${currentCropEffect.score_delta} pts`
                      : `0 pts`}
                </span>
              </div>
              {(currentCropEffect.reasons_text ?? currentCropEffect.reasons ?? []).length > 0 && (
                <ul className="soil-test-effect-reasons">
                  {(currentCropEffect.reasons_text ?? currentCropEffect.reasons ?? []).map(
                    (r, idx) => (
                      <li key={idx}>{r}</li>
                    ),
                  )}
                </ul>
              )}
            </aside>
          )}

        {soilTest && cardRecommendations && cardRecommendations.length > 0 && (
          <div className="soil-card-printed-advice">
            <strong>{t.soilCardFromYourCard}</strong>
            <ul>
              {cardRecommendations.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Compact Sources Footer Link (no raw filenames / version strings) */}
        <div className="results-footer-strip">
          <button
            className="sources-link-btn"
            data-testid="results-sources-link"
            onClick={() => setSourcesOpen(true)}
            type="button"
          >
            <Icon name="eye" size={15} />
            <span>{t.ux.sourcesLink}</span>
            {hasPendingReview && (
              <span className="source-pending-pill">{t.ux.sourcesSheet.expertReviewPending}</span>
            )}
          </button>
          <button
            className="ask-crop-button"
            onClick={() => {
              setWhyOpen(false);
              onOpenAsk(askPayload);
            }}
            type="button"
          >
            {t.askAboutCrop}
          </button>
          <WhatsAppResultsLink config={whatsappConfig} locale={locale} />
        </div>
      </div>

      {/* Bottom Sheets (lazy-loaded on interaction for fast Results first paint) */}
      {!breakdownTab && !compareOpen && !shareOpen && !sourcesOpen && !whyOpen && (
        <div className="why-sheet">
          <div className="why-sticky-head">
            <div className="why-head-row">
              <button
                aria-expanded={false}
                className="why-handle"
                onClick={() => setWhyOpen(true)}
                type="button"
              >
                <span />
                <div>
                  <strong>{t.whyThisCrop}</strong>
                  <small>{t.whyPullOpen}</small>
                </div>
              </button>
            </div>
          </div>
        </div>
      )}

      <Suspense fallback={null}>
        {!breakdownTab && !compareOpen && !shareOpen && !sourcesOpen && whyOpen && (
          <WhySheet
            answers={answers}
            crop={crop}
            insightsData={insightsQuery.data}
            locale={locale}
            onOpenAsk={() => {
              setWhyOpen(false);
              onOpenAsk(askPayload);
            }}
            onOpenCompare={() => {
              setWhyOpen(false);
              setCompareOpen(true);
            }}
            onOpenShare={() => {
              setWhyOpen(false);
              setShareOpen(true);
            }}
            onOpenSources={() => {
              setWhyOpen(false);
              setSourcesOpen(true);
            }}
            onSave={() => {
              if (!saved) {
                setSaved(true);
                void onSaveToFields?.(crop);
              }
            }}
            onToggle={() => setWhyOpen(false)}
            open
            saved={saved}
            soilTest={soilTest}
            weatherData={weatherData}
          />
        )}

        {breakdownTab && (
          <FitBreakdownSheet
            answers={answers}
            crop={crop}
            dataSaver={dataSaver}
            daysData={daysData}
            initialTab={breakdownTab}
            insightsData={insightsQuery.data}
            locale={locale}
            location={location}
            onClose={() => setBreakdownTab(null)}
            onOpenScan={onOpenScan}
            onOpenSources={() => setSourcesOpen(true)}
            plantDay={scrubDay}
            seasonEnum={seasonEnum}
            soilCard={soilCard}
            soilTest={soilTest}
            weatherData={weatherData}
          />
        )}

        {sourcesOpen && (
          <SourcesSheet
            locale={locale}
            onClose={() => setSourcesOpen(false)}
            sources={friendlySources}
          />
        )}

        {compareOpen && (
          <CompareSheet
            answers={answers}
            crops={crops}
            locale={locale}
            location={location}
            onClose={() => setCompareOpen(false)}
            seasonEnum={seasonEnum}
            soilTest={soilTest}
          />
        )}

        {shareOpen && (
          <ShareSheet
            answers={answers}
            crop={crop}
            insightsData={insightsQuery.data}
            locale={locale}
            location={location}
            onClose={() => setShareOpen(false)}
            soilTest={soilTest}
            weatherData={weatherData}
            whatsappConfig={whatsappConfig}
          />
        )}
      </Suspense>
    </section>
  );
}
