import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import { type SoilCardParseResponse, parseSoilCard } from "../api/client";
import type { SoilCardValues } from "../engine/advisor";
import { Icon } from "../components/Icons";
import { PrimaryButton } from "../components/Chrome";
import { ProvenanceChip } from "../components/ProvenanceChip";

export function ScanFlowScreen({
  locale,
  onBack,
  onParsed,
  onManual,
}: {
  locale: Locale;
  onBack: () => void;
  onParsed: (payload: SoilCardParseResponse) => void;
  onManual: () => void;
}) {
  const t = I18N_COPY[locale];
  const [capturing, setCapturing] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const handleFileChange = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setCapturing(true);
    abortRef.current?.abort();
    abortRef.current = new AbortController();
    try {
      const parsed = await parseSoilCard(file, locale, abortRef.current.signal);
      onParsed(parsed);
      return;
    } catch (err) {
      if (abortRef.current.signal.aborted || (err as Error)?.name === "AbortError") {
        return;
      }
      // Fall back cleanly to manual review when network/vision fails
    } finally {
      setCapturing(false);
    }
    onParsed({
      status: "unavailable",
      fallback: "manual",
      fallback_reason: "network_error",
      n: null,
      p: null,
      k: null,
      ph: null,
      ec: null,
      organic_carbon: null,
      card_recommendations: [],
      recommendations_label: "from your card",
      confidence: 0,
      uncertain_fields: [
        { field: "n", reason: "missing", detail: "Manual entry required" },
        { field: "p", reason: "missing", detail: "Manual entry required" },
        { field: "k", reason: "missing", detail: "Manual entry required" },
        { field: "ph", reason: "missing", detail: "Manual entry required" },
      ],
      source: "Manual fallback",
      fetched_at: new Date().toISOString(),
    });
  };

  return (
    <section className="scan-screen screen">
      <header className="scan-topbar">
        <button aria-label={t.back} onClick={onBack} type="button">
          <Icon name="back" />
        </button>
        <strong>{t.scanTitle}</strong>
        <span />
      </header>
      <div className="camera-stage">
        <div className={`camera-frame ${capturing ? "is-capturing" : ""}`}>
          <i />
          <i />
          <i />
          <i />
          <div className="sample-card">
            <span>{t.scanTitle}</span>
            <b>pH · N · P · K</b>
          </div>
        </div>
        <p>{t.scanInstruction}</p>
      </div>
      <input
        accept="image/*,.pdf"
        aria-label={t.takePhoto}
        capture="environment"
        hidden
        onChange={handleFileChange}
        ref={fileInputRef}
        type="file"
      />
      <div className="scan-actions">
        <PrimaryButton
          disabled={capturing}
          icon="camera"
          onClick={() => fileInputRef.current?.click()}
        >
          {capturing ? t.readingCard : t.takePhoto}
        </PrimaryButton>
        <button onClick={onManual} type="button">
          {t.enterManuallyValues}
        </button>
      </div>
    </section>
  );
}

export function SoilCardReviewScreen({
  locale,
  parsed,
  initialValues,
  onBack,
  onDone,
}: {
  locale: Locale;
  parsed: SoilCardParseResponse | null;
  initialValues: SoilCardValues | null;
  onBack: () => void;
  onDone: (values: SoilCardValues | null) => void;
}) {
  const t = I18N_COPY[locale];
  const [values, setValues] = useState({
    pH: parsed?.ph != null ? String(parsed.ph) : initialValues ? String(initialValues.ph) : "",
    N: parsed?.n != null ? String(parsed.n) : initialValues ? String(initialValues.n) : "",
    P: parsed?.p != null ? String(parsed.p) : initialValues ? String(initialValues.p) : "",
    K: parsed?.k != null ? String(parsed.k) : initialValues ? String(initialValues.k) : "",
  });
  const uncertainSet = new Set(
    (parsed?.uncertain_fields || []).map((u) => (u.field === "ph" ? "pH" : u.field.toUpperCase())),
  );

  const submit = () => {
    const phNum = Number(values.pH);
    const nNum = Number(values.N);
    const pNum = Number(values.P);
    const kNum = Number(values.K);
    const valid =
      values.pH.trim() !== "" &&
      values.N.trim() !== "" &&
      values.P.trim() !== "" &&
      values.K.trim() !== "" &&
      Number.isFinite(phNum) &&
      phNum >= 3 &&
      phNum <= 10 &&
      Number.isFinite(nNum) &&
      nNum >= 0 &&
      nNum <= 2000 &&
      Number.isFinite(pNum) &&
      pNum >= 0 &&
      pNum <= 500 &&
      Number.isFinite(kNum) &&
      kNum >= 0 &&
      kNum <= 2000;
    onDone(valid ? { n: nNum, p: pNum, k: kNum, ph: phNum } : null);
  };

  return (
    <section className="soil-review-screen screen">
      <header className="scan-topbar">
        <button aria-label={t.back} onClick={onBack} type="button">
          <Icon name="back" />
        </button>
        <strong>{t.checkCardValues}</strong>
        <span />
      </header>
      <div className="soil-review-copy">
        <span className="review-icon">
          <Icon name="check" />
        </span>
        <h1>{parsed?.fallback === "manual" ? t.enterManuallyValues : t.foundValuesTitle}</h1>
        <p>
          {parsed?.fallback === "manual"
            ? t.soilCardManualNote
            : parsed?.uncertain_fields?.length
              ? t.soilCardUncertainHint
              : t.foundValuesHint}
        </p>
        {parsed && (
          <ProvenanceChip
            compact
            fetchedAt={parsed.fetched_at}
            locale={locale}
            source={parsed.source || "Sarvam Vision"}
            unavailable={parsed.status === "unavailable"}
          />
        )}
      </div>
      <div className="nutrient-grid">
        {(Object.keys(values) as Array<keyof typeof values>).map((item) => (
          <label className={uncertainSet.has(item) ? "is-uncertain" : ""} key={item}>
            <span>
              {item === "pH" ? t.soilPh : item}
              {uncertainSet.has(item) ? " *" : ""}
            </span>
            <input
              aria-label={item}
              inputMode="decimal"
              onChange={(event) => setValues({ ...values, [item]: event.target.value })}
              placeholder="--"
              value={values[item]}
            />
            <small>{item === "pH" ? t.acidity : "kg/ha"}</small>
          </label>
        ))}
      </div>
      {parsed && (parsed.ec != null || parsed.organic_carbon != null) && (
        <p className="provenance-meta">
          {t.soilCardOptionalStats
            .replace("{ec}", parsed.ec != null ? String(parsed.ec) : "--")
            .replace("{oc}", parsed.organic_carbon != null ? String(parsed.organic_carbon) : "--")}
        </p>
      )}
      {parsed && (parsed.card_recommendations?.length ?? 0) > 0 && (
        <div className="soil-card-printed-advice">
          <strong>{t.soilCardFromYourCard}</strong>
          <ul>
            {(parsed.card_recommendations ?? []).map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}
      <div className="soil-review-action">
        <PrimaryButton onClick={submit}>{t.looksRight}</PrimaryButton>
      </div>
    </section>
  );
}
