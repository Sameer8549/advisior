import { useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import { fetchRecommend } from "../api/client";
import type { RainLevel, Season, SoilType, WaterSource } from "../api/types";
import { useCachedQuery } from "../api/useCachedQuery";
import {
  type Answers,
  type FieldLocation,
  RAIN_UI_TO_ENUM,
  SEASON_UI_TO_ENUM,
  SOIL_UI_TO_ENUM,
  type SoilCardValues,
  type UiCropResult,
  type UiRecommendPayload,
  WATER_UI_TO_ENUM,
} from "../engine/advisor";
import { speakText } from "../api/client";
import { CropIllustration, Icon } from "../components/Icons";
import { ActionLoading, PrimaryButton } from "../components/Chrome";
import { CompareSheet, MandiSheet, ShareSheet, WhySheet } from "../components/FieldSheets";
import { ProvenanceChip } from "../components/ProvenanceChip";

function ResultFit({ crop, active }: { crop: UiCropResult; active: boolean }) {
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
      <h1>{t.noStrongMatchTitle}</h1>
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
  onOpenPlanner,
  onOpenAsk,
}: {
  locale: Locale;
  answers: Answers;
  location: FieldLocation;
  soilCard: SoilCardValues | null;
  onOpenPlanner: (cropId: string) => void;
  onOpenAsk: () => void;
}) {
  const t = I18N_COPY[locale];
  const [active, setActive] = useState(0);
  const [whyOpen, setWhyOpen] = useState(false);
  const [compareOpen, setCompareOpen] = useState(false);
  const [shareOpen, setShareOpen] = useState(false);
  const [mandiCrop, setMandiCrop] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [touchStart, setTouchStart] = useState<number | null>(null);

  const soilEnum = (SOIL_UI_TO_ENUM[answers.soil] || "black") as SoilType;
  const seasonEnum = (SEASON_UI_TO_ENUM[answers.season] || "kharif") as Season;
  const rainEnum = (RAIN_UI_TO_ENUM[answers.rain] || "medium") as RainLevel;
  const waterEnum = (WATER_UI_TO_ENUM[answers.water] || "rainfed") as WaterSource;
  const soilSig = soilCard ? `${soilCard.n}-${soilCard.p}-${soilCard.k}-${soilCard.ph}` : "none";
  const queryKey = `recommend:${soilEnum}:${seasonEnum}:${rainEnum}:${waterEnum}:${soilSig}:${locale}`;

  const { data, isLoading, error, fromCache, updatedAt, cacheAgeSeconds, refetch } =
    useCachedQuery<UiRecommendPayload>(
      queryKey,
      (signal) =>
        fetchRecommend(
          {
            soil: soilEnum,
            season: seasonEnum,
            rain: rainEnum,
            water: waterEnum,
            ...(soilCard ? { soil_card: soilCard } : {}),
            locale,
          },
          signal,
        ),
      { staleTimeMs: 10 * 60 * 1000 },
    );

  if (isLoading && !data) {
    return <ActionLoading label={t.loadingResults} safeNote={t.loadingWorkSafe} />;
  }

  if ((error && !data) || !data || data.recommendations.length === 0) {
    return (
      <section className="no-match-screen screen">
        <span className="review-icon">
          <Icon name="alert" />
        </span>
        <h1>{t.resultsUnavailable}</h1>
        <PrimaryButton onClick={refetch}>{t.retry}</PrimaryButton>
      </section>
    );
  }

  const crops = data.recommendations;
  if (data.no_strong_match) {
    return <NoStrongMatch crops={crops} improve={data.improve} locale={locale} />;
  }

  const crop = crops[Math.min(active, crops.length - 1)];
  const rulesSource = data.sources.length
    ? `${data.sources.map((s) => s.name).join(", ")} (${data.rules_version})`
    : `Crop Advisor Rules ${data.rules_version}`;

  const move = (direction: number) => {
    setActive((current) => Math.max(0, Math.min(crops.length - 1, current + direction)));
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
        <span className="rank-pill">{t.rankMatch.replace("{rank}", String(active + 1))}</span>
        <div>
          <button
            aria-label={t.listen}
            className={speaking ? "is-speaking" : ""}
            onClick={() => {
              setSpeaking(true);
              void speakText(
                `${crop.local[locale] || crop.name}. ${crop.fit}. ${crop.reason}`,
                locale,
                () => setSpeaking(false),
              );
            }}
            type="button"
          >
            <Icon name="speaker" />
            <span>{t.listen}</span>
          </button>
          <button
            aria-label={saved ? t.saved : t.save}
            className={saved ? "is-saved" : ""}
            onClick={() => setSaved(!saved)}
            type="button"
          >
            <Icon name={saved ? "check" : "save"} />
            <span>{saved ? t.saved : t.save}</span>
          </button>
          <button aria-label={t.share} onClick={() => setShareOpen(true)} type="button">
            <Icon name="share" />
            <span>{t.share}</span>
          </button>
        </div>
      </header>

      <div className="poster-stage" key={crop.name}>
        <div className="crop-title">
          <span>{crop.local[locale] || crop.name}</span>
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
          <ProvenanceChip
            cacheAgeSeconds={cacheAgeSeconds}
            cached={fromCache}
            compact
            fetchedAt={updatedAt}
            locale={locale}
            note={data.ml_used ? "Rules + Soil ML" : undefined}
            source={rulesSource}
          />
        </div>
      </div>

      <div className="result-navigation">
        <button className="compare-button" onClick={() => setCompareOpen(true)} type="button">
          {t.compareAll3}
        </button>
        <div className="crop-pager" aria-label={t.appTitle}>
          {crops.map((item, index) => (
            <button
              aria-label={item.name}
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

      <WhySheet
        crop={crop}
        fetchedAt={updatedAt}
        fromCache={fromCache}
        locale={locale}
        onOpenAsk={onOpenAsk}
        onOpenMandi={() => setMandiCrop(crop.name.toLowerCase())}
        onOpenPlanner={() => onOpenPlanner(crop.name.toLowerCase())}
        onToggle={() => setWhyOpen(!whyOpen)}
        open={whyOpen}
        rulesVersion={data.rules_version}
        sources={data.sources}
      />
      {mandiCrop && (
        <MandiSheet
          initialCommodity={mandiCrop}
          locale={locale}
          location={location}
          onClose={() => setMandiCrop(null)}
        />
      )}
      {compareOpen && (
        <CompareSheet crops={crops} locale={locale} onClose={() => setCompareOpen(false)} />
      )}
      {shareOpen && (
        <ShareSheet
          answers={answers}
          crop={crop}
          locale={locale}
          onClose={() => setShareOpen(false)}
        />
      )}
    </section>
  );
}
