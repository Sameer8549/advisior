import { useEffect, useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import {
  type AdvisorDaysResponse,
  type InsightsResponse,
  type MandiPricesResponse,
  type PlannerResponse,
  type WeatherResponse,
  downloadPlannerIcs,
  fetchAdvisorDays,
  fetchCropList,
  fetchInsights,
  fetchMandiPrices,
  fetchPlanner,
  fetchShareText,
  fetchWeather,
  speakText,
} from "../api/client";
import type { AdvisorDay, DayAlert, Season, SoilTest, SoilType } from "../api/types";
import { useCachedQuery } from "../api/useCachedQuery";
import {
  type Answers,
  DEFAULT_CROP_IDS,
  type FieldLocation,
  SEASON_UI_TO_ENUM,
  SOIL_UI_TO_ENUM,
  type SoilCardValues,
  type UiCropResult,
} from "../engine/advisor";
import {
  buildComputedWarnings,
  buildWhatIfHints,
  getCropFactorRequirementText,
  localizeOptionValue,
} from "../engine/whyAnalysis";
import {
  DrySpellsChart,
  ForecastRainStripChart,
  MspAndMandiChart,
  RainHistoryChart,
  YieldTrendChart,
} from "./charts/InsightCharts";
import { BottomSheet } from "./BottomSheet";
import { CropIcon } from "./plants/CropIcon";
import { CropPlant } from "./plants/CropPlant";
import { FieldCrossSection } from "./soil/FieldCrossSection";
import { getDefaultShowcaseDay, getStageForDay, normalizeCropId } from "../engine/growthStages";
import { Icon, Logo } from "./Icons";
import { PrimaryButton } from "./Chrome";
import { ProvenanceChip } from "./ProvenanceChip";

export function SoilTestSheet({ locale, onClose }: { locale: Locale; onClose: () => void }) {
  const t = I18N_COPY[locale];
  const stepClasses = ["colour-test", "squeeze-test", "ribbon-test"];
  return (
    <BottomSheet
      backdropClass="soil-test-backdrop"
      icon="field"
      locale={locale}
      onClose={onClose}
      sheetClass="soil-test-sheet"
      title={t.soilTestTitle}
    >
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
    </BottomSheet>
  );
}

export function WhySheet({
  locale,
  crop,
  answers,
  soilTest,
  insightsData,
  weatherData,
  open,
  onToggle,
  onOpenSources,
  onOpenAsk,
  onOpenCompare,
  onSave,
  saved,
  onOpenShare,
}: {
  locale: Locale;
  crop: UiCropResult;
  answers: Answers;
  soilTest?: SoilTest | null;
  insightsData?: InsightsResponse | null;
  weatherData?: WeatherResponse | null;
  open: boolean;
  onToggle: () => void;
  onOpenSources: () => void;
  onOpenAsk: () => void;
  onOpenCompare: () => void;
  onSave: () => void;
  saved: boolean;
  onOpenShare: () => void;
}) {
  const t = I18N_COPY[locale];
  const tw = t.ux.why;
  const [snapFull, setSnapFull] = useState(false);
  const [dragStart, setDragStart] = useState<number | null>(null);
  const [speaking, setSpeaking] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") onToggle();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onToggle]);

  const factors = crop.breakdown?.factors ?? [];
  const warnings = buildComputedWarnings({
    crop,
    answers,
    soilTest,
    insights: insightsData,
    weather: weatherData,
    locale,
  });
  const whatIfHints = buildWhatIfHints({ crop, answers, soilTest, locale });
  const cropDisplay = crop.local[locale] || crop.name;

  const userSignalByFactor: Record<string, string> = {
    soil: localizeOptionValue("soil", answers.soil, locale),
    season: localizeOptionValue("season", answers.season, locale),
    rain: localizeOptionValue("rain", answers.rain, locale),
    water: localizeOptionValue("water", answers.water, locale),
    soil_test: soilTest
      ? `${soilTest.ph != null ? `pH ${soilTest.ph}` : ""} ${soilTest.n_rating ? `N:${soilTest.n_rating}` : ""}`.trim() ||
        t.soilTestAddedChip
      : t.crossSection.typicalNotMeasured,
  };

  const suppliedCount =
    [answers.soil, answers.season, answers.rain, answers.water].filter(Boolean).length +
    (soilTest ? 1 : 0);

  const readWholeSheet = () => {
    const parts = [
      `${cropDisplay}. ${crop.fit}.`,
      `${tw.sections.fits}: ${factors
        .map(
          (f) =>
            `${t.ux.furrowFactors[f.factor as keyof typeof t.ux.furrowFactors] || f.factor}: ${f.score_points} / ${f.max_points}`,
        )
        .join(". ")}`,
      `${tw.sections.watchOut}: ${warnings.map((w) => `${w.title}. ${w.body}`).join(" ")}`,
      `${tw.sections.whatIf}: ${whatIfHints.map((h) => h.label).join(". ")}`,
      `${tw.sections.sure}: ${tw.howSure.completeness.replace("{provided}", String(suppliedCount)).replace("{total}", "5")}`,
    ].join(" ");
    setSpeaking(true);
    void speakText(parts, locale, () => setSpeaking(false));
  };

  const scrollToSection = (id: string) => {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <div
      className={`why-sheet ${open ? "is-open" : ""} ${open && snapFull ? "is-full" : ""}`}
      onTouchEnd={(event) => {
        if (dragStart === null) return;
        const distance = event.changedTouches[0].clientY - dragStart;
        if (!open && distance < -35) {
          onToggle();
        } else if (open && distance < -45) {
          setSnapFull(true);
        } else if (open && distance > 45) {
          if (snapFull) setSnapFull(false);
          else onToggle();
        }
        setDragStart(null);
      }}
      onTouchStart={(event) => setDragStart(event.touches[0].clientY)}
    >
      <div className="why-sticky-head">
        <div className="why-head-row">
          <button aria-expanded={open} className="why-handle" onClick={onToggle} type="button">
            <span />
            <div>
              <strong>{t.whyThisCrop}</strong>
              <small>{open ? t.whySwipeClose : t.whyPullOpen}</small>
            </div>
          </button>
          {open && (
            <div className="why-head-controls">
              <button
                aria-label={tw.listenAll}
                className={`why-listen-btn ${speaking ? "is-speaking" : ""}`}
                data-testid="why-listen-btn"
                onClick={readWholeSheet}
                type="button"
              >
                <Icon name="speaker" size={18} />
                <span>{t.listen}</span>
              </button>
              <button
                aria-label={snapFull ? t.sheetCollapse : t.sheetExpand}
                className="why-snap-btn"
                onClick={() => setSnapFull((s) => !s)}
                type="button"
              >
                <Icon name="chevron" size={18} />
              </button>
              <button
                aria-label={t.dismiss}
                className="why-close-btn"
                onClick={onToggle}
                type="button"
              >
                <Icon name="close" size={18} />
              </button>
            </div>
          )}
        </div>

        {open && (
          <nav aria-label={t.whyThisCrop} className="why-section-chips">
            <button onClick={() => scrollToSection("why-sec-fits")} type="button">
              {tw.sections.fits}
            </button>
            <button onClick={() => scrollToSection("why-sec-watch")} type="button">
              {tw.sections.watchOut}
            </button>
            <button onClick={() => scrollToSection("why-sec-whatif")} type="button">
              {tw.sections.whatIf}
            </button>
            <button onClick={() => scrollToSection("why-sec-sure")} type="button">
              {tw.sections.sure}
            </button>
            <button onClick={() => scrollToSection("why-sec-actions")} type="button">
              {tw.sections.actions}
            </button>
          </nav>
        )}
      </div>

      {open && (
        <div className="why-content" data-testid="why-sheet-content">
          <section className="why-section-card" id="why-sec-fits">
            <h3>{tw.sections.fits}</h3>
            <div className="why-factor-list">
              {factors.map((f) => {
                const pct =
                  f.max_points > 0
                    ? Math.min(100, Math.round((f.score_points / f.max_points) * 100))
                    : 0;
                const factorLabel =
                  t.ux.furrowFactors[f.factor as keyof typeof t.ux.furrowFactors] || f.factor;
                const matchWord =
                  f.match === "best"
                    ? t.fitMatchBest
                    : f.match === "ok"
                      ? t.fitMatchOk
                      : t.fitMatchMismatch;
                const matchIcon =
                  f.match === "best" ? "check" : f.match === "ok" ? "sprout" : "alert";
                const factorIcon =
                  f.factor === "soil"
                    ? "field"
                    : f.factor === "season"
                      ? "calendar"
                      : f.factor === "rain"
                        ? "rain"
                        : f.factor === "water"
                          ? "water"
                          : "sprout";
                return (
                  <article className="why-factor-row" key={f.factor}>
                    <header>
                      <span className="why-factor-name">
                        <Icon name={factorIcon} size={16} />
                        <strong>{factorLabel}</strong>
                      </span>
                      <span className={`nutrient-band-pill match-${f.match}`}>
                        <Icon name={matchIcon} size={13} /> {matchWord}
                      </span>
                    </header>
                    <div className="why-factor-compare">
                      <div>
                        <small>{tw.youToldUs}</small>
                        <span>{userSignalByFactor[f.factor] || "--"}</span>
                      </div>
                      <div>
                        <small>{tw.cropNeeds}</small>
                        <span>{getCropFactorRequirementText(crop.name, f.factor, locale)}</span>
                      </div>
                    </div>
                    <div className="breakdown-bar-track">
                      <div
                        className={`breakdown-bar-fill match-${f.match}`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </article>
                );
              })}
            </div>
          </section>

          <section className="why-section-card" id="why-sec-watch">
            <h3>{tw.sections.watchOut}</h3>
            <div className="why-warnings-list">
              {warnings.map((w) => (
                <article className={`why-warning-item sev-${w.severity}`} key={w.id}>
                  <header>
                    <span className="why-sev-badge">
                      <Icon name={w.severity === "info" ? "phone" : "alert"} size={14} />
                      {tw.severity[w.severity]}
                    </span>
                    <strong>{w.title}</strong>
                  </header>
                  <p>{w.body}</p>
                </article>
              ))}
            </div>
          </section>

          <section className="why-section-card" id="why-sec-whatif">
            <h3>{tw.sections.whatIf}</h3>
            <ul className="why-whatif-list">
              {whatIfHints.map((h) => (
                <li key={h.id}>
                  <Icon name="sprout" size={16} />
                  <span>{h.label}</span>
                </li>
              ))}
            </ul>
          </section>

          <section className="why-section-card" id="why-sec-sure">
            <h3>{tw.sections.sure}</h3>
            <p className="why-sure-summary">
              {tw.howSure.completeness
                .replace("{provided}", String(suppliedCount))
                .replace("{total}", "5")}
            </p>
            <div className="why-inputs-tags">
              <span>{localizeOptionValue("soil", answers.soil, locale)}</span>
              <span>{localizeOptionValue("season", answers.season, locale)}</span>
              <span>{localizeOptionValue("rain", answers.rain, locale)}</span>
              <span>{localizeOptionValue("water", answers.water, locale)}</span>
              {soilTest && <span>{t.soilTestAddedChip}</span>}
            </div>
            <div className="why-pending-pill-row">
              <span className="source-pending-pill">{t.ux.sourcesSheet.expertReviewPending}</span>
              <small>{tw.howSure.pendingNotice}</small>
            </div>
            <button className="why-sources-link-btn" onClick={onOpenSources} type="button">
              {t.ux.sourcesLink} <Icon name="chevron" size={16} />
            </button>
          </section>

          <section className="why-section-card" id="why-sec-actions">
            <h3>{tw.sections.actions}</h3>
            <div className="why-actions-grid">
              <button onClick={onOpenAsk} type="button">
                <Icon name="mic" size={18} />
                <span>{t.askAboutCrop}</span>
              </button>
              <button onClick={onOpenCompare} type="button">
                <Icon name="field" size={18} />
                <span>{t.compareAll3}</span>
              </button>
              <button onClick={onSave} type="button">
                <Icon name={saved ? "check" : "save"} size={18} />
                <span>{saved ? t.saved : t.save}</span>
              </button>
              <button onClick={onOpenShare} type="button">
                <Icon name="share" size={18} />
                <span>{t.share}</span>
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

export function CompareSheet({
  locale,
  crops,
  onClose,
}: {
  locale: Locale;
  crops: UiCropResult[];
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  const top3 = crops.slice(0, 3);
  const rows: Array<{ label: string; key: keyof UiCropResult; best: number[] }> = [
    { label: t.compareRows.fit, key: "fit", best: [0] },
    { label: t.compareRows.water, key: "water", best: [0, 1] },
    { label: t.compareRows.duration, key: "duration", best: [1] },
    { label: t.compareRows.risk, key: "risk", best: [0] },
  ];
  return (
    <BottomSheet
      backdropClass="result-backdrop"
      icon="field"
      locale={locale}
      onClose={onClose}
      sheetClass="compare-sheet"
      title={t.compareTop3}
    >
      <div className="compare-table-scroll">
        <div className="compare-table">
          <div className="compare-head">
            <span />
            {top3.map((crop) => (
              <strong className={crop.tone} key={crop.name}>
                <CropIcon cropId={normalizeCropId(crop.name)} size={16} />
                <span className="compare-crop-name">{crop.local[locale] || crop.name}</span>
              </strong>
            ))}
          </div>
          {rows.map((row) => (
            <div className="compare-row" key={row.label}>
              <strong>{row.label}</strong>
              {top3.map((crop, index) => (
                <span key={crop.name}>
                  {String(crop[row.key])}
                  {row.best.includes(index) && <b>{t.best}</b>}
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>
    </BottomSheet>
  );
}

export function ShareSheet({
  locale,
  crop,
  answers,
  onClose,
}: {
  locale: Locale;
  crop: UiCropResult;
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
      const body = await fetchShareText({
        cropId: crop.name.toLowerCase(),
        fit: fitNum,
        soil: answers.soil || "black",
        season: answers.season || "kharif",
        rain: answers.rain || "medium",
        water: answers.water || "rainfed",
        locale,
      });
      if (body.text) message = body.text;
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
    <BottomSheet
      backdropClass="result-backdrop"
      icon="share"
      locale={locale}
      onClose={onClose}
      sheetClass="share-sheet"
      title={t.shareYourMatch}
    >
      <div className={`share-card ${crop.tone}`}>
        <Logo label={t.appTitle} />
        <div>
          <span>{t.bestCropMatch}</span>
          <h3>{cropDisplay}</h3>
          <strong>{crop.fit}</strong>
        </div>
        <CropPlant
          cropId={normalizeCropId(crop.name)}
          day={getDefaultShowcaseDay(normalizeCropId(crop.name), "flowering")}
          locale={locale}
          size="md"
          stage="flowering"
        />
        <p>
          {answers.soil} · {answers.season} · {answers.rain} · {answers.water}
        </p>
      </div>
      <PrimaryButton icon="share" onClick={send}>
        {t.sendOnWhatsApp}
      </PrimaryButton>
    </BottomSheet>
  );
}

export function AdvisorDaysSheet({
  locale,
  daysData,
  fromCache,
  updatedAt,
  cacheAgeSeconds,
  onClose,
}: {
  locale: Locale;
  daysData: AdvisorDaysResponse | null;
  fromCache?: boolean;
  updatedAt?: string | null;
  cacheAgeSeconds?: number;
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  const days = daysData?.days ?? [];
  const isOk = daysData?.status === "ok";

  return (
    <BottomSheet
      icon="calendar"
      locale={locale}
      onClose={onClose}
      sheetClass="info-sheet-scroll"
      title={t.daysAdvisorTitle}
    >
      {!isOk ? (
        <>
          <p className="provenance-meta">{t.weatherUnavailable}</p>
          <ProvenanceChip
            locale={locale}
            source={daysData?.source || t.weatherLiveSource}
            unavailable
          />
        </>
      ) : (
        <>
          <div className="days-sheet-list">
            {days.map((day) => (
              <article className="day-rule-card" key={day.date}>
                <header>
                  <strong>{day.date}</strong>
                  <small>
                    {day.precipitation_sum_mm ?? 0} mm · {day.temp_max_c ?? "--"} C ·{" "}
                    {day.wind_speed_max_kmh ?? "--"} km/h
                  </small>
                </header>
                <div className="day-actions-grid">
                  {(day.activities ?? []).map((act) => (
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
                {(day.alerts ?? []).map((al) => (
                  <div className="alert-pill" key={`${day.date}-${al.code}`}>
                    {al.message}
                  </div>
                ))}
              </article>
            ))}
          </div>
          <ProvenanceChip
            cacheAgeSeconds={cacheAgeSeconds ?? daysData.cache_age_seconds}
            cached={Boolean(fromCache || daysData.cached)}
            fetchedAt={daysData.fetched_at || updatedAt}
            locale={locale}
            source={daysData.source || t.weatherLiveSource}
          />
          {daysData.thresholds_source && (
            <p className="provenance-meta">
              {t.thresholdsNote
                .replace("{verification}", daysData.thresholds_verification || t.todoVerifyBadge)
                .replace("{source}", daysData.thresholds_source)}
            </p>
          )}
        </>
      )}
    </BottomSheet>
  );
}

export function MandiSheet({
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
  const { data: apiCropIds } = useCachedQuery<string[]>(
    "crops:list",
    (signal) => fetchCropList(signal),
    { staleTimeMs: 60 * 60 * 1000 },
  );
  const crops: readonly string[] =
    apiCropIds && apiCropIds.length > 0 ? apiCropIds : DEFAULT_CROP_IDS;
  const [commodity, setCommodity] = useState(initialCommodity);

  const queryKey = `mandi:${location.state}:${location.district}:${commodity}:${locale}`;
  const { data, isLoading, fromCache, updatedAt, cacheAgeSeconds } =
    useCachedQuery<MandiPricesResponse>(
      queryKey,
      (signal) =>
        fetchMandiPrices(
          {
            state: location.state,
            district: location.district,
            commodity,
            lat: location.lat,
            lon: location.lon,
            locale,
          },
          signal,
        ),
      { staleTimeMs: 15 * 60 * 1000 },
    );

  const records = data?.records ?? [];

  return (
    <BottomSheet
      icon="sprout"
      locale={locale}
      onClose={onClose}
      sheetClass="info-sheet-scroll"
      title={t.mandiTitle}
    >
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
              .replace("{type}", data.msp.price_type || "MSP")
              .replace("{year}", data.msp.year)
              .replace("{price}", String(data.msp.msp))}
          </div>
          <small>
            {data.msp.verification || t.todoVerifyBadge} · {data.msp.source_url}
          </small>
        </div>
      )}
      {isLoading && <p>{t.mandiLoading}</p>}
      {!isLoading && (!data || data.status === "unavailable") && (
        <>
          <p className="provenance-meta">{t.mandiUnavailable}</p>
          <ProvenanceChip locale={locale} source={data?.source || "Agmarknet"} unavailable />
        </>
      )}
      {!isLoading && data?.status === "empty" && <p className="provenance-meta">{t.mandiEmpty}</p>}
      {!isLoading && data?.status === "ok" && (
        <div className="mandi-list">
          {records.slice(0, 10).map((rec, idx) => (
            <article className="mandi-card" key={`${rec.market}-${rec.variety ?? ""}-${idx}`}>
              <header>
                <strong>
                  {rec.market} ({rec.district})
                </strong>
                <span className="status-badge status-good">{rec.price_label || "Latest"}</span>
              </header>
              <div>
                <strong>{t.mandiModal.replace("{price}", String(rec.modal_price ?? "--"))}</strong>{" "}
                ·{" "}
                <span>
                  {t.mandiRange
                    .replace("{min}", String(rec.min_price ?? "--"))
                    .replace("{max}", String(rec.max_price ?? "--"))}
                </span>
              </div>
              <small className="provenance-meta">
                {t.mandiArrival}: {rec.arrival_date} · {rec.commodity} ({rec.variety || "-"})
                {rec.distance_km != null ? ` · ${rec.distance_km} km` : ""}
              </small>
            </article>
          ))}
        </div>
      )}
      {data && (
        <>
          <ProvenanceChip
            cacheAgeSeconds={cacheAgeSeconds}
            cached={fromCache || Boolean(data.cached)}
            fetchedAt={data.fetched_at || updatedAt}
            locale={locale}
            source={data.source || "Agmarknet (data.gov.in)"}
            unavailable={data.status === "unavailable"}
          />
          {data.trend_note && <p className="provenance-meta">{data.trend_note}</p>}
        </>
      )}
    </BottomSheet>
  );
}

export function PlannerSheet({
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
  const { data: apiCropIds } = useCachedQuery<string[]>(
    "crops:list",
    (signal) => fetchCropList(signal),
    { staleTimeMs: 60 * 60 * 1000 },
  );
  const crops: readonly string[] =
    apiCropIds && apiCropIds.length > 0 ? apiCropIds : DEFAULT_CROP_IDS;
  const [selectedCrop, setSelectedCrop] = useState(cropId || crops[0] || "tur");
  const [downloading, setDownloading] = useState(false);

  const seasonEnum = SEASON_UI_TO_ENUM[season] || season.toLowerCase() || "kharif";
  const queryKey = `planner:${selectedCrop}:${seasonEnum}:${location.lat}:${location.lon}:${locale}`;

  const {
    data: plan,
    isLoading,
    fromCache,
    updatedAt,
    cacheAgeSeconds,
  } = useCachedQuery<PlannerResponse>(
    queryKey,
    (signal) =>
      fetchPlanner(
        {
          cropId: selectedCrop,
          season: seasonEnum,
          lat: location.lat,
          lon: location.lon,
          locale,
        },
        signal,
      ),
    { staleTimeMs: 15 * 60 * 1000 },
  );

  const alerts = (plan?.alerts ?? []) as unknown as DayAlert[];
  const forecastDays = (plan?.forecast_days ?? []) as unknown as AdvisorDay[];

  const downloadIcs = async () => {
    setDownloading(true);
    try {
      const blob = await downloadPlannerIcs({
        crop_id: selectedCrop,
        season: seasonEnum as "kharif" | "rabi" | "zaid",
        sowing_date: plan?.sowing_date || null,
        lat: location.lat,
        lon: location.lon,
        lang: locale,
        field_label: `${location.district} Field`,
      });
      if (blob) {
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
    <BottomSheet
      icon="calendar"
      locale={locale}
      onClose={onClose}
      sheetClass="days-sheet"
      title={t.plannerTitle}
    >
      <div className="chip-row">
        {crops.map((cid) => (
          <button
            className={`filter-chip ${selectedCrop === cid ? "is-active" : ""}`}
            key={cid}
            onClick={() => setSelectedCrop(cid)}
            type="button"
          >
            {cid.toUpperCase()}
          </button>
        ))}
      </div>
      {isLoading ? (
        <p className="sheet-copy">{t.loadingResults}</p>
      ) : !plan ? (
        <>
          <p className="sheet-copy">{t.plannerUnavailable}</p>
          <ProvenanceChip locale={locale} source="Crop Advisor Planner" unavailable />
        </>
      ) : (
        <div className="days-list">
          <article className="day-rule-card">
            <header>
              <strong>
                {plan.crop_name} · {plan.season}
              </strong>
              <span className="status-badge status-good">
                {plan.verification || t.todoVerifyBadge}
              </span>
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
                  {plan.expected_harvest_start} → {plan.expected_harvest_end} ({plan.duration_label}
                  )
                </strong>
              </div>
            </div>
            {alerts.map((al) => (
              <div className="alert-pill" key={`${al.code}-${al.message}`}>
                <Icon name="alert" size={14} /> {al.message}
              </div>
            ))}
          </article>
          {plan.forecast_status === "ok" &&
            forecastDays.slice(0, 3).map((d) => (
              <article className="day-rule-card" key={d.date}>
                <header>
                  <strong>{d.date}</strong>
                  <span>{d.precipitation_sum_mm ?? "--"} mm</span>
                </header>
                <div className="day-actions-grid">
                  {(d.activities ?? []).slice(0, 2).map((act) => (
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
          <ProvenanceChip
            cacheAgeSeconds={cacheAgeSeconds}
            cached={fromCache}
            fetchedAt={plan.fetched_at || updatedAt}
            locale={locale}
            note={plan.verification}
            source={plan.source}
          />
        </div>
      )}
    </BottomSheet>
  );
}

export function FitBreakdownSheet({
  locale,
  crop,
  answers,
  location,
  seasonEnum = "kharif",
  soilCard,
  soilTest,
  insightsData,
  weatherData,
  daysData,
  initialTab = "now",
  dataSaver = false,
  plantDay,
  onOpenSources,
  onOpenScan,
  onClose,
}: {
  locale: Locale;
  crop: UiCropResult;
  answers: Answers;
  location?: FieldLocation;
  seasonEnum?: Season;
  soilCard: SoilCardValues | null;
  soilTest?: SoilTest | null;
  insightsData?: InsightsResponse | null;
  weatherData?: WeatherResponse | null;
  daysData?: AdvisorDaysResponse | null;
  initialTab?: "past" | "now" | "next";
  dataSaver?: boolean;
  plantDay?: number;
  onOpenSources?: () => void;
  onOpenScan?: () => void;
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  const tb = t.ux.breakdown;
  const bd = crop.breakdown;
  const finalScore = bd?.final_score ?? crop.score * 20;
  const cropDisplay = crop.local[locale] || crop.name;
  const resolvedLocation: FieldLocation = location ?? {
    state: "Karnataka",
    district: "Bengaluru",
    lat: 12.9716,
    lon: 77.5946,
  };

  const [tab, setTab] = useState<"past" | "now" | "next">(initialTab);
  const soilEnum = (SOIL_UI_TO_ENUM[answers.soil] || "black") as SoilType;
  const cropId = normalizeCropId(crop.name);
  const resolvedDay = plantDay ?? getDefaultShowcaseDay(cropId, "flowering");
  const resolvedStage = getStageForDay(cropId, resolvedDay);

  const insightsQuery = useCachedQuery<InsightsResponse>(
    insightsData
      ? null
      : `insights-sheet:${cropId}:${resolvedLocation.lat.toFixed(2)}:${resolvedLocation.lon.toFixed(2)}:${soilEnum}:${seasonEnum}:${locale}`,
    (signal) =>
      fetchInsights(
        {
          crop_id: cropId,
          lat: resolvedLocation.lat,
          lon: resolvedLocation.lon,
          state: resolvedLocation.state,
          district: resolvedLocation.district,
          season: seasonEnum,
          soil: soilEnum,
          ...(soilTest ? { soil_test: soilTest } : {}),
          locale,
        },
        signal,
      ),
    { staleTimeMs: 5 * 60 * 1000 },
  );

  const weatherQuery = useCachedQuery<WeatherResponse>(
    weatherData ? null : `weather:${resolvedLocation.lat}:${resolvedLocation.lon}`,
    (signal) => fetchWeather(resolvedLocation.lat, resolvedLocation.lon, signal),
    { staleTimeMs: 15 * 60 * 1000 },
  );

  const daysQuery = useCachedQuery<AdvisorDaysResponse>(
    daysData ? null : `advisor-days:${resolvedLocation.lat}:${resolvedLocation.lon}:${locale}`,
    (signal) => fetchAdvisorDays(resolvedLocation.lat, resolvedLocation.lon, locale, signal),
    { staleTimeMs: 15 * 60 * 1000 },
  );

  const resolvedInsights = insightsData ?? insightsQuery.data;
  const resolvedWeather = weatherData ?? weatherQuery.data;
  const resolvedDays = daysData ?? daysQuery.data;
  const soilProfile = resolvedInsights?.soil_profile;
  const todaySummary = resolvedWeather?.daily?.[0];

  return (
    <BottomSheet
      backdropClass="result-backdrop"
      icon="sprout"
      locale={locale}
      onClose={onClose}
      sheetClass="info-sheet-scroll breakdown-full-sheet"
      title={t.fitBreakdownTitle}
    >
      <div className="breakdown-hero">
        <div className="breakdown-soil-plant-stage">
          <div className="breakdown-plant-mount">
            <CropPlant
              cropId={cropId}
              day={resolvedStage.day}
              locale={locale}
              showRoots
              size="sm"
              soilType={soilEnum}
              stage={resolvedStage.stage}
            />
          </div>
          <div>
            <strong style={{ fontSize: "20px", display: "block" }}>{cropDisplay}</strong>
            <span>
              {crop.fit} ({crop.score}/5 · {Math.round(finalScore)}%)
            </span>
          </div>
        </div>
        {onOpenSources && (
          <button className="breakdown-sources-btn" onClick={onOpenSources} type="button">
            {t.ux.sourcesLink}
          </button>
        )}
      </div>

      <div aria-label={t.fitBreakdownTitle} className="breakdown-segmented" role="tablist">
        {(["past", "now", "next"] as const).map((tabId) => (
          <button
            aria-selected={tab === tabId}
            className={tab === tabId ? "is-active" : ""}
            data-breakdown-tab={tabId}
            key={tabId}
            onClick={() => setTab(tabId)}
            role="tab"
            type="button"
          >
            {tb.tabs[tabId]}
          </button>
        ))}
      </div>

      {tab === "past" && (
        <div className="breakdown-tab-panel" data-testid="breakdown-panel-past" role="tabpanel">
          <RainHistoryChart
            block={resolvedInsights?.rain_history}
            fetchedAt={resolvedInsights?.fetched_at}
            locale={locale}
          />
          <DrySpellsChart
            block={resolvedInsights?.dry_spells}
            fetchedAt={resolvedInsights?.fetched_at}
            locale={locale}
          />
          <YieldTrendChart
            block={resolvedInsights?.yield}
            district={resolvedLocation.district}
            fetchedAt={resolvedInsights?.fetched_at}
            locale={locale}
          />
          <MspAndMandiChart
            block={resolvedInsights?.price}
            fetchedAt={resolvedInsights?.fetched_at}
            locale={locale}
          />
        </div>
      )}

      {tab === "now" && (
        <div className="breakdown-tab-panel" data-testid="breakdown-panel-now" role="tabpanel">
          <FieldCrossSection
            cropDisplayName={cropDisplay}
            cropName={crop.name}
            dataSaver={dataSaver}
            locale={locale}
            location={resolvedLocation}
            seasonEnum={seasonEnum}
            soilCard={soilCard}
            soilTest={soilTest}
            soilType={soilEnum}
          />

          {(soilProfile?.moisture_layers?.length || soilProfile?.temperature_layers?.length) && (
            <article className="insight-chart-card">
              <strong>
                {t.ux.sourcesSheet.weatherFriendlyName} · {resolvedLocation.district}
              </strong>
              <div className="depth-metrics-grid">
                {(soilProfile.moisture_layers ?? []).map((m) => (
                  <div className="depth-metric-pill" key={`m-${m.depth_cm}`}>
                    <small>{m.depth_cm} cm</small>
                    <strong>
                      {m.current != null ? `${m.current.toFixed(2)} ${m.unit}` : "--"}
                    </strong>
                  </div>
                ))}
                {(soilProfile.temperature_layers ?? []).map((tm) => (
                  <div className="depth-metric-pill" key={`t-${tm.depth_cm}`}>
                    <small>{tm.depth_cm} cm</small>
                    <strong>
                      {tm.current != null ? `${tm.current.toFixed(1)} ${tm.unit}` : "--"}
                    </strong>
                  </div>
                ))}
              </div>
            </article>
          )}

          <article className="insight-chart-card">
            <header className="insight-chart-head">
              <strong>{tb.now.soilTestTitle}</strong>
              {!soilTest && onOpenScan && (
                <button
                  className="chart-table-btn"
                  onClick={() => {
                    onClose();
                    onOpenScan();
                  }}
                  type="button"
                >
                  {tb.now.noSoilTestBtn}
                </button>
              )}
            </header>
            {soilTest || soilCard ? (
              <div className="soil-rating-chips-grid">
                {(soilTest?.ph ?? soilCard?.ph) != null && (
                  <span className="soil-rating-chip">
                    {t.phLabel}: <b>{(soilTest?.ph ?? soilCard?.ph)?.toFixed(1)}</b>
                  </span>
                )}
                {soilTest?.ec != null && (
                  <span className="soil-rating-chip">
                    {t.ecLabel}: <b>{soilTest.ec}</b>
                  </span>
                )}
                {soilTest?.oc != null && (
                  <span className="soil-rating-chip">
                    {t.ocLabel}: <b>{soilTest.oc}%</b>
                  </span>
                )}
                {(soilTest?.n_rating ?? (soilCard ? String(soilCard.n) : null)) && (
                  <span className="soil-rating-chip">
                    {t.nLabel}: <b>{String(soilTest?.n_rating ?? soilCard?.n).toUpperCase()}</b>
                  </span>
                )}
                {(soilTest?.p_rating ?? (soilCard ? String(soilCard.p) : null)) && (
                  <span className="soil-rating-chip">
                    {t.pLabel}: <b>{String(soilTest?.p_rating ?? soilCard?.p).toUpperCase()}</b>
                  </span>
                )}
                {(soilTest?.k_rating ?? (soilCard ? String(soilCard.k) : null)) && (
                  <span className="soil-rating-chip">
                    {t.kLabel}: <b>{String(soilTest?.k_rating ?? soilCard?.k).toUpperCase()}</b>
                  </span>
                )}
              </div>
            ) : (
              <p className="chart-empty-msg">{t.crossSection.typicalNotMeasured}</p>
            )}
          </article>

          <article className="insight-chart-card">
            <strong>{tb.now.weatherTitle}</strong>
            {todaySummary ? (
              <div className="depth-metrics-grid">
                <div className="depth-metric-pill">
                  <small>{tb.now.precipToday}</small>
                  <strong>{todaySummary.precipitation_sum_mm ?? 0} mm</strong>
                </div>
                <div className="depth-metric-pill">
                  <small>{tb.now.tempMax}</small>
                  <strong>{todaySummary.temp_max_c ?? "--"} °C</strong>
                </div>
                <div className="depth-metric-pill">
                  <small>{tb.now.windMax}</small>
                  <strong>{todaySummary.wind_speed_max_kmh ?? "--"} km/h</strong>
                </div>
              </div>
            ) : (
              <p className="chart-empty-msg">{t.weatherUnavailable}</p>
            )}
          </article>
        </div>
      )}

      {tab === "next" && (
        <div className="breakdown-tab-panel" data-testid="breakdown-panel-next" role="tabpanel">
          <ForecastRainStripChart
            cached={Boolean(resolvedWeather?.cached)}
            daily={resolvedWeather?.daily ?? []}
            fetchedAt={resolvedWeather?.fetched_at}
            locale={locale}
          />

          <article className="insight-chart-card">
            <strong>{tb.next.sowingTitle}</strong>
            {resolvedDays?.status === "ok" && (resolvedDays.days?.length ?? 0) > 0 ? (
              <div className="days-sheet-list">
                {(resolvedDays.days ?? []).map((day) => (
                  <div className="day-rule-card" key={day.date}>
                    <header>
                      <strong>{day.date}</strong>
                      <small>{day.precipitation_sum_mm ?? 0} mm</small>
                    </header>
                    <div className="day-actions-grid">
                      {(day.activities ?? []).map((act) => (
                        <div className="day-action-row" key={act.action}>
                          <span>
                            <strong>{t.dayActions[act.action]}:</strong> {act.reason}
                          </span>
                          <span className={`status-badge status-${act.status}`}>
                            <Icon
                              name={
                                act.status === "good"
                                  ? "check"
                                  : act.status === "wait"
                                    ? "clock"
                                    : "alert"
                              }
                              size={12}
                            />{" "}
                            {t.dayStatuses[act.status]}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="chart-empty-msg">{t.weatherUnavailable}</p>
            )}
          </article>
        </div>
      )}
    </BottomSheet>
  );
}
