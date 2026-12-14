import { useEffect, useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import {
  type AdvisorDaysResponse,
  type MandiPricesResponse,
  type PlannerResponse,
  downloadPlannerIcs,
  fetchCropList,
  fetchMandiPrices,
  fetchPlanner,
  fetchShareText,
} from "../api/client";
import type { AdvisorDay, DayAlert, Season, SoilTest, SoilType, SourceInfo } from "../api/types";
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
  rulesVersion,
  sources,
  fetchedAt,
  fromCache,
  open,
  onToggle,
  onOpenMandi,
  onOpenPlanner,
  onOpenAsk,
}: {
  locale: Locale;
  crop: UiCropResult;
  rulesVersion?: string;
  sources?: SourceInfo[];
  fetchedAt?: string | null;
  fromCache?: boolean;
  open: boolean;
  onToggle: () => void;
  onOpenMandi: () => void;
  onOpenPlanner: () => void;
  onOpenAsk: () => void;
}) {
  const t = I18N_COPY[locale];
  const months = t.months;
  const [dragStart, setDragStart] = useState<number | null>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") onToggle();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onToggle]);

  const sourceLabel = sources?.length
    ? sources.map((s) => s.name).join(", ")
    : `Crop Advisor Rules ${rulesVersion || "v1"}`;
  const hasTodoVerify = Boolean(sources?.some((s) => s.verification === "TODO-VERIFY"));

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
        <ProvenanceChip
          cached={fromCache}
          fetchedAt={fetchedAt}
          locale={locale}
          note={hasTodoVerify ? t.todoVerifyBadge : undefined}
          source={sourceLabel}
        />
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
  dataSaver = false,
  plantDay,
  rulesVersion,
  sources,
  fetchedAt,
  fromCache,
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
  dataSaver?: boolean;
  plantDay?: number;
  rulesVersion?: string;
  sources?: SourceInfo[];
  fetchedAt: string;
  fromCache?: boolean;
  onOpenScan?: () => void;
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  const bd = crop.breakdown;
  const factors = bd?.factors ?? [];
  const finalScore = bd?.final_score ?? crop.score * 20;
  const ruleScore = bd?.rule_score ?? finalScore;
  const mlDelta = bd?.ml_delta ?? 0;
  const cropDisplay = crop.local[locale] || crop.name;
  const sourceLabel = sources?.length
    ? sources.map((s) => s.name).join(", ")
    : `Crop Advisor Rules ${rulesVersion || "v1"}`;
  const hasTodoVerify = Boolean(sources?.some((s) => s.verification === "TODO-VERIFY"));

  const [mode3d, setMode3d] = useState<"iso" | "front">("iso");
  const [activeLayer, setActiveLayer] = useState<"canopy" | "soil" | "water" | "bedrock">("soil");

  const soilEnum = (SOIL_UI_TO_ENUM[answers.soil] || "black") as SoilType;
  const cropId = normalizeCropId(crop.name);
  const resolvedDay = plantDay ?? getDefaultShowcaseDay(cropId, "flowering");
  const resolvedStage = getStageForDay(cropId, resolvedDay);
  const byFactor = Object.fromEntries(factors.map((f) => [f.factor, f]));
  const soilPts = byFactor.soil?.score_points ?? 0;
  const seasonPts = byFactor.season?.score_points ?? 0;
  const moisturePts = Number(
    ((byFactor.rain?.score_points ?? 0) + (byFactor.water?.score_points ?? 0)).toFixed(1),
  );

  const layers: Array<{
    id: "canopy" | "soil" | "water" | "bedrock";
    className: string;
    title: string;
    scoreBadge: string;
    detail: string;
  }> = [
    {
      id: "canopy",
      className: "layer-canopy",
      title: `${cropDisplay} · ${answers.season || "Kharif"}`,
      scoreBadge: `${seasonPts}/30`,
      detail: `${t.fitFactorLabels.season}: ${seasonPts}/30 pts · ${crop.duration}`,
    },
    {
      id: "soil",
      className: `layer-soil soil-${soilEnum}`,
      title: answers.soil || "Soil Horizon",
      scoreBadge: `${soilPts}/35`,
      detail: soilCard
        ? `${t.fitFactorLabels.soil}: ${soilPts}/35 pts · N ${soilCard.n} · P ${soilCard.p} · K ${soilCard.k} · pH ${soilCard.ph}`
        : `${t.fitFactorLabels.soil}: ${soilPts}/35 pts (${t.soilLabel})`,
    },
    {
      id: "water",
      className: "layer-water",
      title: `${answers.rain || "Rain"} · ${answers.water || "Water"}`,
      scoreBadge: `${moisturePts}/35`,
      detail: `${t.fitFactorLabels.rain} (${byFactor.rain?.score_points ?? 0}/20) + ${t.fitFactorLabels.water} (${byFactor.water?.score_points ?? 0}/15)`,
    },
    {
      id: "bedrock",
      className: "layer-bedrock",
      title: soilCard ? `Soil ML (±10)` : `Bedrock · Rules`,
      scoreBadge: `${mlDelta >= 0 ? `+${mlDelta}` : mlDelta}`,
      detail: soilCard
        ? `${t.fitMlBoost}: ${mlDelta >= 0 ? `+${mlDelta}` : mlDelta} pts`
        : t.fitNoSoilCardNote,
    },
  ];
  const activeDetail = layers.find((l) => l.id === activeLayer) || layers[1];

  return (
    <BottomSheet
      backdropClass="result-backdrop"
      icon="sprout"
      locale={locale}
      onClose={onClose}
      sheetClass="info-sheet-scroll"
      title={t.fitBreakdownTitle}
    >
      <div className="breakdown-hero">
        <div>
          <strong style={{ fontSize: "20px", display: "block" }}>{cropDisplay}</strong>
          <span>
            {crop.fit} ({crop.score}/5)
          </span>
          <small style={{ display: "block", marginTop: "4px" }}>
            {t.fitRuleScore}: {ruleScore}/100 · {t.fitMlBoost}:{" "}
            {mlDelta >= 0 ? `+${mlDelta}` : mlDelta}
          </small>
        </div>
        <div className="breakdown-score-pill">
          <strong>{Math.round(finalScore)}%</strong>
          <small>{t.fitTotalScore}</small>
        </div>
      </div>

      <div className="soil-3d-card">
        <div className="soil-3d-toolbar">
          <strong>3D {t.fitBreakdownTitle}</strong>
          <button
            className="soil-3d-toggle"
            onClick={() => setMode3d((m) => (m === "iso" ? "front" : "iso"))}
            type="button"
          >
            {mode3d === "iso" ? "2D Cutaway" : "3D Stack"}
          </button>
        </div>
        <div className="breakdown-soil-plant-stage">
          <div className="breakdown-plant-mount">
            <CropPlant
              cropId={cropId}
              day={resolvedStage.day}
              locale={locale}
              showRoots
              size="md"
              soilType={soilEnum}
              stage={resolvedStage.stage}
            />
          </div>
          <small className="breakdown-root-caption">
            {t.soilHorizonRootNote.replace("{soil}", answers.soil || soilEnum)}
          </small>
        </div>
        <div className="soil-3d-scene">
          <div className={`soil-3d-stack mode-${mode3d}`}>
            {layers.map((layer, idx) => (
              <button
                aria-pressed={activeLayer === layer.id}
                className={`soil-3d-layer ${layer.className} ${activeLayer === layer.id ? "is-active" : ""}`}
                key={layer.id}
                onClick={() => setActiveLayer(layer.id)}
                style={{ animationDelay: `${idx * 90}ms` }}
                type="button"
              >
                <span>{layer.title}</span>
                <b>{layer.scoreBadge}</b>
              </button>
            ))}
          </div>
        </div>
        <div className="soil-3d-detail" aria-live="polite">
          <strong>{activeDetail.title}:</strong> {activeDetail.detail}
        </div>
      </div>

      <FieldCrossSection
        cropDisplayName={cropDisplay}
        cropName={crop.name}
        dataSaver={dataSaver}
        locale={locale}
        location={
          location ?? {
            state: "Karnataka",
            district: "Bengaluru",
            lat: 12.9716,
            lon: 77.5946,
          }
        }
        seasonEnum={seasonEnum}
        soilCard={soilCard}
        soilTest={soilTest}
        soilType={soilEnum}
      />

      <div className="breakdown-bars">
        {factors.map((item, idx) => {
          const pct =
            item.max_points > 0
              ? Math.min(100, Math.round((item.score_points / item.max_points) * 100))
              : 0;
          const matchLabel =
            item.match === "best"
              ? t.fitMatchBest
              : item.match === "ok"
                ? t.fitMatchOk
                : t.fitMatchMismatch;
          const factorTitle = t.fitFactorLabels[item.factor] || item.factor;
          return (
            <div className="breakdown-bar-row" key={item.factor}>
              <div className="breakdown-bar-head">
                <strong>{factorTitle}</strong>
                <div>
                  <span>
                    {item.score_points}/{item.max_points}
                  </span>
                  <span className={`nutrient-band-pill match-${item.match}`}>{matchLabel}</span>
                </div>
              </div>
              <div className="breakdown-bar-track">
                <div
                  className={`breakdown-bar-fill match-${item.match}`}
                  style={{
                    width: `${pct}%`,
                    animationDelay: `${idx * 90}ms`,
                  }}
                />
              </div>
            </div>
          );
        })}
      </div>

      <div className="breakdown-ml-card">
        <strong>{t.fitMlBoost}</strong>
        {soilCard ? (
          <p style={{ margin: 0, fontSize: "14px" }}>
            N {soilCard.n} · P {soilCard.p} · K {soilCard.k} · pH {soilCard.ph} →{" "}
            <b>{mlDelta >= 0 ? `+${mlDelta}` : mlDelta} pts</b>
          </p>
        ) : (
          <>
            <p style={{ margin: 0, fontSize: "14px" }}>{t.fitNoSoilCardNote}</p>
            {onOpenScan && (
              <PrimaryButton
                icon="scan"
                onClick={() => {
                  onClose();
                  onOpenScan();
                }}
              >
                {t.fitScanSoilCardCta}
              </PrimaryButton>
            )}
          </>
        )}
      </div>

      <ProvenanceChip
        cached={fromCache}
        fetchedAt={fetchedAt}
        locale={locale}
        note={hasTodoVerify ? t.todoVerifyBadge : undefined}
        source={sourceLabel}
      />
    </BottomSheet>
  );
}
