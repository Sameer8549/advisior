import { useEffect, useMemo, useRef, useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import {
  type AdvisorDaysResponse,
  type InsightsResponse,
  type MandiPricesResponse,
  type PlannerResponse,
  type WeatherResponse,
  downloadPlannerIcs,
  fetchCropList,
  fetchInsights,
  fetchMandiPrices,
  fetchPlanner,
  fetchWeather,
  speakText,
} from "../api/client";
import type { AdvisorDay, DayAlert, Season, SoilTest, SoilType } from "../api/types";
import type { PublicWhatsAppConfig } from "../api/usePublicConfig";
import { useCachedQuery } from "../api/useCachedQuery";
import { buildWhatsAppChatUrl } from "./WhatsAppStickyButton";
import {
  type Answers,
  DEFAULT_CROP_IDS,
  type FieldLocation,
  SEASON_UI_TO_ENUM,
  SOIL_UI_TO_ENUM,
  type SoilCardValues,
  type UiCropResult,
} from "../engine/advisor";
import { buildCompareRows } from "../engine/compareCrops";
import { buildDynamicShareData, renderShareCardToBlob } from "../engine/shareCard";
import {
  buildComputedWarnings,
  buildWhatIfHints,
  getCropFactorRequirementText,
  localizeOptionValue,
} from "../engine/whyAnalysis";
import { DynamicBreakdownGraph } from "./charts/DynamicBreakdownGraph";
import { CompareIncomeBars, IncomeHistoryCard } from "./IncomeHistorySection";
import { BottomSheet } from "./BottomSheet";
import { CropIcon } from "./plants/CropIcon";
import { CropPlant } from "./plants/CropPlant";
import { getDefaultShowcaseDay, normalizeCropId } from "../engine/growthStages";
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
      : t.soilTypicalNotMeasured,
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
                aria-label={`${t.listen}: ${tw.listenAll}`}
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
  location,
  answers,
  seasonEnum,
  soilTest,
  onClose,
}: {
  locale: Locale;
  crops: UiCropResult[];
  location?: FieldLocation;
  answers?: Answers;
  seasonEnum?: Season;
  soilTest?: SoilTest | null;
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  const top3 = crops.slice(0, 3);
  const rows = buildCompareRows(top3, {
    rows: t.compareRows,
    badges: {
      best: t.best,
      lowestWater: t.compareBadges.lowestWater,
      shortest: t.compareBadges.shortest,
      lowestRisk: t.compareBadges.lowestRisk,
    },
  });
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
            <div className="compare-row" key={row.id}>
              <strong>{row.label}</strong>
              {top3.map((crop, index) => (
                <span key={crop.name}>
                  {String(crop[row.key])}
                  {row.highlightedIndices.includes(index) && <b>{row.badgeLabel}</b>}
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>
      <CompareIncomeBars
        answers={answers}
        crops={top3}
        locale={locale}
        location={location}
        seasonEnum={seasonEnum}
        soilTest={soilTest}
      />
    </BottomSheet>
  );
}

export function ShareSheet({
  locale,
  crop,
  answers,
  location,
  weatherData,
  insightsData,
  soilTest,
  whatsappConfig,
  onClose,
}: {
  locale: Locale;
  crop: UiCropResult;
  answers: Answers;
  location?: FieldLocation | null;
  weatherData?: WeatherResponse | null;
  insightsData?: InsightsResponse | null;
  soilTest?: SoilTest | null;
  whatsappConfig?: PublicWhatsAppConfig | null;
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  const sc = t.shareCard;
  const waCopy = t.ux.whatsappSticky;
  const waChatUrl = buildWhatsAppChatUrl(whatsappConfig, waCopy.greeting);
  const plantRef = useRef<HTMLDivElement | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [cardBlob, setCardBlob] = useState<Blob | null>(null);
  const [copied, setCopied] = useState(false);
  const [desktopTip, setDesktopTip] = useState(false);

  const shareData = useMemo(
    () =>
      buildDynamicShareData({
        locale,
        crop,
        answers,
        location,
        weatherData,
        insightsData,
        soilTest,
      }),
    [locale, crop, answers, location, weatherData, insightsData, soilTest],
  );

  useEffect(() => {
    let active = true;
    const render = async () => {
      const svgEl = plantRef.current?.querySelector("svg") ?? null;
      const rendered = await renderShareCardToBlob(
        shareData,
        t.appTitle,
        t.bestCropMatch,
        sc.whyTitle,
        sc.openAppLabel,
        svgEl,
      );
      if (active && rendered) {
        setCardBlob(rendered.blob);
        setPreviewUrl(rendered.dataUrl);
      }
    };
    const timer = window.setTimeout(() => void render(), 40);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [shareData, t.appTitle, t.bestCropMatch, sc.whyTitle, sc.openAppLabel]);

  const fileName = `${shareData.cropId || "crop"}-advisior-card.png`;

  const triggerDownload = (blob: Blob) => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = fileName;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const ensureBlob = async (): Promise<Blob | null> => {
    if (cardBlob) return cardBlob;
    const svgEl = plantRef.current?.querySelector("svg") ?? null;
    const rendered = await renderShareCardToBlob(
      shareData,
      t.appTitle,
      t.bestCropMatch,
      sc.whyTitle,
      sc.openAppLabel,
      svgEl,
    );
    if (rendered) {
      setCardBlob(rendered.blob);
      setPreviewUrl(rendered.dataUrl);
      return rendered.blob;
    }
    return null;
  };

  const send = async () => {
    const message = shareData.message;
    const blob = await ensureBlob();
    if (blob && typeof navigator !== "undefined" && navigator.share) {
      const file = new File([blob], fileName, { type: "image/png" });
      if (navigator.canShare?.({ files: [file] })) {
        try {
          await navigator.share({
            files: [file],
            title: `${t.appTitle}: ${shareData.cropDisplay}`,
            text: message,
          });
          return;
        } catch {
          // User cancelled or browser rejected file share; fall through to WhatsApp link.
        }
      }
    }
    if (blob) {
      triggerDownload(blob);
      setDesktopTip(true);
    }
    window.open(
      `https://wa.me/?text=${encodeURIComponent(message)}`,
      "_blank",
      "noopener,noreferrer",
    );
  };

  const downloadOnly = async () => {
    const blob = await ensureBlob();
    if (blob) triggerDownload(blob);
  };

  const copySummary = async () => {
    try {
      await navigator.clipboard.writeText(shareData.message);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      // Clipboard unavailable in restricted contexts.
    }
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
      {/* Hidden live CropPlant SVG serialized directly onto the downloadable 1080×1350 PNG */}
      <div aria-hidden="true" className="share-svg-source" ref={plantRef}>
        <CropPlant
          cropId={normalizeCropId(crop.name)}
          day={getDefaultShowcaseDay(normalizeCropId(crop.name), "flowering")}
          locale={locale}
          size="md"
          stage="flowering"
        />
      </div>

      {previewUrl ? (
        <div className="share-preview-frame" data-testid="share-card-preview">
          <img
            alt={`${shareData.cropDisplay} — ${shareData.fitLabel} (${shareData.scoreOutOf5}/5)`}
            className="share-preview-img"
            src={previewUrl}
          />
        </div>
      ) : (
        <div className={`share-card share-card-rich ${crop.tone}`} data-testid="share-card-preview">
          <div className="share-card-top">
            <Logo label={t.appTitle} />
            <span className="share-score-pill">
              {shareData.scoreOutOf5}/5
            </span>
          </div>
          <div className="share-card-hero">
            <div>
              <span className="share-best-label">{t.bestCropMatch}</span>
              <h3>{shareData.cropDisplay}</h3>
              <strong>{shareData.fitLabel}</strong>
              {shareData.locationLabel && <small>{shareData.locationLabel}</small>}
            </div>
            <div className="share-plant-badge">
              <CropPlant
                cropId={normalizeCropId(crop.name)}
                day={getDefaultShowcaseDay(normalizeCropId(crop.name), "flowering")}
                locale={locale}
                size="sm"
                stage="flowering"
              />
            </div>
          </div>
          <div className="share-chip-row">
            {shareData.fieldChips.map((chip) => (
              <span className="share-chip" key={chip}>
                {chip}
              </span>
            ))}
          </div>
          {shareData.metrics.length > 0 && (
            <div className="share-metric-grid">
              {shareData.metrics.slice(0, 3).map((m) => (
                <div className="share-metric-box" key={m.label}>
                  <small>{m.label}</small>
                  <strong>{m.value}</strong>
                </div>
              ))}
            </div>
          )}
          {shareData.liveHighlights.length > 0 && (
            <div className="share-live-strip">
              {shareData.liveHighlights.slice(0, 3).map((h) => (
                <div className="share-live-row" key={h.label}>
                  <span>{h.label}:</span> <strong>{h.value}</strong>
                </div>
              ))}
            </div>
          )}
          <div className="share-card-footer">
            <span>{sc.openAppLabel} → {shareData.appHost}</span>
          </div>
        </div>
      )}

      <PrimaryButton icon="share" onClick={send}>
        {sc.shareImageAndLink}
      </PrimaryButton>

      <div className="share-secondary-actions">
        <button
          className="share-action-btn"
          data-testid="share-download-png"
          onClick={downloadOnly}
          type="button"
        >
          <Icon name="download" size={18} />
          <span>{sc.downloadImage}</span>
        </button>
        <button
          className="share-action-btn"
          data-testid="share-copy-summary"
          onClick={copySummary}
          type="button"
        >
          <Icon name={copied ? "check" : "share"} size={18} />
          <span>{copied ? sc.copied : sc.copySummary}</span>
        </button>
      </div>

      {desktopTip && <p className="share-feedback-note">{sc.desktopTip}</p>}

      {waChatUrl && (
        <a
          className="wa-share-chat-link"
          data-testid="whatsapp-share-menu-link"
          href={waChatUrl}
          rel="noreferrer"
          target="_blank"
        >
          <span>{waCopy.shareMenuEntry}</span>
          {whatsappConfig?.mode === "sandbox" && (
            <small className="wa-sandbox-note">{waCopy.sandboxNote}</small>
          )}
        </a>
      )}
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
            {!data.msp.verification || data.msp.verification.includes("TODO-VERIFY")
              ? t.ux.sourcesSheet.expertReviewPending
              : data.msp.verification}
            {data.msp.source_url && (
              <>
                {" · "}
                <a href={data.msp.source_url} rel="noreferrer" target="_blank">
                  {(() => {
                    try {
                      return new URL(data.msp.source_url).hostname.replace(/^www\./, "");
                    } catch {
                      return data.msp.source_url;
                    }
                  })()}
                </a>
              </>
            )}
          </small>
        </div>
      )}
      {isLoading && <p>{t.mandiLoading}</p>}
      {!isLoading && (!data || data.status === "unavailable") && (
        <>
          <p className="provenance-meta">{t.mandiUnavailable}</p>
          <ProvenanceChip locale={locale} source="Agmarknet (data.gov.in)" unavailable />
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
            source={(data.source || "Agmarknet (data.gov.in)").replace(
              /\s*\(resource\s+[0-9a-f-]+\)/gi,
              "",
            )}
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
  initialTab,
  dataSaver,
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
  void daysData;
  void initialTab;
  void dataSaver;
  void plantDay;
  void onOpenSources;
  void onOpenScan;

  const t = I18N_COPY[locale];
  const tb = t.ux.breakdownDynamic;
  const tw = t.ux.why;
  const bd = crop.breakdown;
  const finalScore = bd?.final_score ?? crop.score * 20;
  const cropDisplay = crop.local[locale] || crop.name;
  const resolvedLocation: FieldLocation = location ?? {
    state: "Karnataka",
    district: "Bengaluru",
    lat: 12.9716,
    lon: 77.5946,
  };

  const soilEnum = (SOIL_UI_TO_ENUM[answers.soil] || "black") as SoilType;
  const cropId = normalizeCropId(crop.name);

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

  const resolvedInsights = insightsData ?? insightsQuery.data;
  const resolvedWeather = weatherData ?? weatherQuery.data;

  const soilLabel = localizeOptionValue("soil", answers.soil, locale);
  const seasonLabel = localizeOptionValue("season", answers.season || seasonEnum, locale);
  const rainLabel = localizeOptionValue("rain", answers.rain, locale);
  const waterLabel = localizeOptionValue("water", answers.water, locale);

  const soilTestDetails: string[] = [];
  if (soilTest?.ph != null || soilCard?.ph != null) {
    soilTestDetails.push(`pH ${(soilTest?.ph ?? soilCard?.ph)?.toFixed(1)}`);
  }
  const nTag = soilTest?.n_rating ?? (soilCard ? String(soilCard.n) : null);
  const pTag = soilTest?.p_rating ?? (soilCard ? String(soilCard.p) : null);
  const kTag = soilTest?.k_rating ?? (soilCard ? String(soilCard.k) : null);
  if (nTag) soilTestDetails.push(`N ${nTag.toUpperCase()}`);
  if (pTag) soilTestDetails.push(`P ${pTag.toUpperCase()}`);
  if (kTag) soilTestDetails.push(`K ${kTag.toUpperCase()}`);

  const enteredSentence =
    tb.enteredSummary
      .replace("{soil}", soilLabel)
      .replace("{season}", seasonLabel)
      .replace("{rain}", rainLabel)
      .replace("{water}", waterLabel) +
    (soilTestDetails.length > 0
      ? tb.soilTestExtra.replace("{details}", soilTestDetails.join(", "))
      : "");

  const userSignalByFactor: Record<string, string> = {
    soil: soilLabel,
    season: seasonLabel,
    rain: rainLabel,
    water: waterLabel,
    soil_test: soilTestDetails.join(", ") || t.soilTypicalNotMeasured,
  };

  const factors = bd?.factors ?? [];

  return (
    <BottomSheet
      backdropClass="result-backdrop"
      icon="sprout"
      locale={locale}
      onClose={onClose}
      sheetClass="info-sheet-scroll breakdown-full-sheet"
      title={`${cropDisplay} · ${t.fitBreakdownTitle}`}
    >
      {/* 1. Proper reason why this crop fits the farmer's entries */}
      <section
        className="insight-chart-card breakdown-reason-card"
        data-testid="breakdown-reason-section"
      >
        <div className="breakdown-reason-head">
          <h3>{tb.reasonTitle.replace("{crop}", cropDisplay)}</h3>
          <span className="breakdown-score-chip">
            {crop.fit} · {crop.score}/5 ({Math.round(finalScore)}%)
          </span>
        </div>

        <p className="breakdown-entered-summary">{enteredSentence}.</p>
        {crop.reason && <p className="breakdown-reason-narrative">{crop.reason}</p>}

        {crop.why && crop.why.length > 0 && (
          <ul className="breakdown-why-bullets">
            {crop.why.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        )}

        {factors.length > 0 && (
          <div className="why-factor-list">
            {factors.map((f) => {
              const label =
                t.ux.furrowFactors[f.factor as keyof typeof t.ux.furrowFactors] ?? f.factor;
              const entered = userSignalByFactor[f.factor] || "--";
              const needs = getCropFactorRequirementText(crop.name, f.factor, locale);
              const pct =
                f.max_points > 0
                  ? Math.max(4, Math.min(100, Math.round((f.score_points / f.max_points) * 100)))
                  : 0;
              const matchWord =
                f.match === "best"
                  ? t.fitMatchBest
                  : f.match === "ok"
                    ? t.fitMatchOk
                    : t.fitMatchMismatch;
              const matchIcon =
                f.match === "best" ? "check" : f.match === "ok" ? "sprout" : "alert";
              const iconName =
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
                      <Icon name={iconName} size={16} />
                      <strong>{label}</strong>
                    </span>
                    <span className={`nutrient-band-pill match-${f.match}`}>
                      <Icon name={matchIcon} size={13} /> {matchWord}
                    </span>
                  </header>
                  <div className="why-factor-compare">
                    <div>
                      <small>{tw.youToldUs}</small>
                      <span>{entered}</span>
                    </div>
                    <div>
                      <small>{tw.cropNeeds}</small>
                      <span>{needs}</span>
                    </div>
                  </div>
                  <div aria-hidden="true" className="breakdown-bar-track">
                    <div
                      className={`breakdown-bar-fill match-${f.match}`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </article>
              );
            })}
          </div>
        )}

        {resolvedInsights?.soil_profile?.soilgrids_depths &&
          resolvedInsights.soil_profile.soilgrids_depths.length > 0 &&
          (() => {
            const depths = resolvedInsights.soil_profile.soilgrids_depths;
            const sad = t.ux.soilAutoDetect;
            const hasMeasuredTopsoil = depths.some(
              (d) => d.properties?.phh2o?.measured || d.properties?.soc?.measured,
            );
            return (
              <div className="soil-depth-estimates-box" data-testid="breakdown-soil-depth-box">
                <div className="soil-depth-head">
                  <strong>{sad.depthEstimatesTitle}</strong>
                  <span className="soil-est-disclaimer">
                    {hasMeasuredTopsoil ? sad.measuredTopsoilBadge : sad.disclaimer}
                  </span>
                </div>
                <div className="cross-table-scroll">
                  <table className="cross-section-table">
                    <thead>
                      <tr>
                        <th>{sad.depthCol}</th>
                        <th>{sad.phCol}</th>
                        <th>{sad.socCol}</th>
                        <th>{sad.claySandCol}</th>
                        <th>{sad.sourceTypeCol}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {depths.map((d) => {
                        const ph = d.properties?.phh2o;
                        const soc = d.properties?.soc;
                        const clay = d.properties?.clay;
                        const sand = d.properties?.sand;
                        const rowMeasured = Boolean(ph?.measured || soc?.measured);
                        return (
                          <tr key={d.depth_cm}>
                            <td>{d.depth_cm}</td>
                            <td>
                              {ph?.mean != null
                                ? `${ph.mean.toFixed(1)}${!ph.measured && ph.q05 != null && ph.q95 != null ? ` (${ph.q05.toFixed(1)}–${ph.q95.toFixed(1)})` : ""}`
                                : "--"}
                            </td>
                            <td>{soc?.mean != null ? soc.mean.toFixed(1) : "--"}</td>
                            <td>
                              {clay?.mean != null && sand?.mean != null
                                ? `${Math.round(clay.mean)}% / ${Math.round(sand.mean)}%`
                                : "--"}
                            </td>
                            <td>{rowMeasured ? sad.measuredTopsoilBadge : sad.disclaimer}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            );
          })()}

        {resolvedInsights?.season_risk &&
          (() => {
            const sr = resolvedInsights.season_risk;
            const tsr = t.ux.seasonRisk;
            const riskBadge =
              sr.risk_level === "low"
                ? tsr.levelLow
                : sr.risk_level === "moderate"
                  ? tsr.levelModerate
                  : tsr.levelHigh;
            const abstainText =
              sr.reason === "outside_trained_states"
                ? tsr.abstainedReasonState
                : sr.reason === "missing_weather_features" ||
                    sr.reason === "missing_soil_features"
                  ? tsr.abstainedReasonData
                  : tsr.abstainedReasonGeneric;
            return (
              <div
                className={`season-risk-card is-${sr.status} risk-${sr.risk_level ?? "none"}`}
                data-testid="breakdown-season-risk-card"
              >
                <div className="season-risk-head">
                  <strong>{tsr.title}</strong>
                  {sr.status === "ok" && sr.probability_below_normal != null ? (
                    <span className={`season-risk-pill risk-${sr.risk_level ?? "moderate"}`}>
                      {riskBadge}
                    </span>
                  ) : null}
                </div>
                {sr.status === "ok" && sr.probability_below_normal != null ? (
                  <>
                    <div className="season-risk-metric">
                      <span className="season-risk-pct">
                        {Math.round(sr.probability_below_normal * 100)}%
                      </span>
                      <div className="season-risk-meta">
                        <span>{tsr.probabilityLabel}</span>
                        {sr.uncertainty_low != null && sr.uncertainty_high != null && (
                          <small>
                            {tsr.uncertaintyLabel
                              .replace("{low}", String(Math.round(sr.uncertainty_low * 100)))
                              .replace("{high}", String(Math.round(sr.uncertainty_high * 100)))}
                          </small>
                        )}
                      </div>
                    </div>
                    {sr.display_only && (
                      <small className="season-risk-badge-note">{tsr.displayOnlyBadge}</small>
                    )}
                    {sr.drivers && sr.drivers.length > 0 && (
                      <div className="season-risk-drivers">
                        <small>{tsr.driversTitle}</small>
                        <ul>
                          {sr.drivers.map((d) => {
                            const dlbl =
                              tsr.driverLabels[d.label_key as keyof typeof tsr.driverLabels] ??
                              d.label_key;
                            const dirText =
                              d.direction === "increases_risk"
                                ? tsr.increasesRisk
                                : tsr.decreasesRisk;
                            return (
                              <li className={`driver-${d.direction}`} key={d.feature}>
                                <span>{dlbl}</span>
                                <small>{dirText}</small>
                              </li>
                            );
                          })}
                        </ul>
                      </div>
                    )}
                  </>
                ) : (
                  <p className="season-risk-abstain">
                    {tsr.abstainedPrefix} {abstainText}
                  </p>
                )}
              </div>
            );
          })()}

        {resolvedInsights?.income_history && (
          <IncomeHistoryCard
            block={resolvedInsights.income_history}
            fetchedAt={resolvedInsights.fetched_at}
            locale={locale}
          />
        )}
      </section>

      {/* 2. Dynamic graph analysis (past + present trends with live filters & explanation) */}
      <section className="breakdown-graph-section" data-testid="breakdown-graph-section">
        <DynamicBreakdownGraph
          answers={answers}
          crop={crop}
          cropId={cropId}
          district={resolvedLocation.district}
          insights={resolvedInsights}
          locale={locale}
          soilTest={soilTest}
          weather={resolvedWeather}
        />
      </section>
    </BottomSheet>
  );
}
