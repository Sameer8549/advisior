import { useState } from "react";
import { I18N_COPY, type Locale } from "../i18n";
import type { SoilTest } from "../api/types";
import { BottomSheet } from "./BottomSheet";
import { PrimaryButton } from "./Chrome";
import { Icon } from "./Icons";

export function SoilTestEntrySheet({
  locale,
  initialValues,
  cardRecommendations,
  onClose,
  onSave,
  onRemove,
}: {
  locale: Locale;
  initialValues?: SoilTest | null;
  cardRecommendations?: string[];
  onClose: () => void;
  onSave: (test: SoilTest) => void;
  onRemove?: () => void;
}) {
  const t = I18N_COPY[locale];

  const [ph, setPh] = useState<string>(initialValues?.ph != null ? String(initialValues.ph) : "");
  const [ec, setEc] = useState<string>(initialValues?.ec != null ? String(initialValues.ec) : "");
  const [oc, setOc] = useState<string>(initialValues?.oc != null ? String(initialValues.oc) : "");

  const [nRating, setNRating] = useState<"low" | "medium" | "high" | null>(
    initialValues?.n_rating ?? null,
  );
  const [pRating, setPRating] = useState<"low" | "medium" | "high" | null>(
    initialValues?.p_rating ?? null,
  );
  const [kRating, setKRating] = useState<"low" | "medium" | "high" | null>(
    initialValues?.k_rating ?? null,
  );

  const [nVal, setNVal] = useState<string>(initialValues?.n != null ? String(initialValues.n) : "");
  const [pVal, setPVal] = useState<string>(initialValues?.p != null ? String(initialValues.p) : "");
  const [kVal, setKVal] = useState<string>(initialValues?.k != null ? String(initialValues.k) : "");

  const [micro, setMicro] = useState<Record<string, string>>(() => {
    const res: Record<string, string> = {};
    if (initialValues?.micronutrients) {
      for (const [k, v] of Object.entries(initialValues.micronutrients)) {
        res[k] = String(v ?? "");
      }
    }
    return res;
  });
  const [validationError, setValidationError] = useState<string | null>(null);

  const stepNumber = (
    val: string,
    delta: number,
    min: number,
    max: number,
    decimals = 1,
  ): string => {
    setValidationError(null);
    const cur = parseFloat(val);
    if (isNaN(cur)) return (min > 0 ? min : delta > 0 ? delta : 0).toFixed(decimals);
    const next = Math.max(min, Math.min(max, cur + delta));
    return next.toFixed(decimals);
  };

  const validateNumeric = (
    raw: string,
    fieldLabel: string,
    min: number,
    max: number,
  ): { ok: true; value: number | null } | { ok: false; error: string } => {
    const trimmed = raw.trim();
    if (trimmed === "") return { ok: true, value: null };
    const num = Number(trimmed);
    if (!Number.isFinite(num) || num < min || num > max) {
      return {
        ok: false,
        error: t.soilTestRangeError
          .replace("{field}", fieldLabel)
          .replace("{min}", String(min))
          .replace("{max}", String(max)),
      };
    }
    return { ok: true, value: num };
  };

  const handleSave = () => {
    const phRes = validateNumeric(ph, t.phLabel, 3.0, 11.0);
    if (!phRes.ok) {
      setValidationError(phRes.error);
      return;
    }
    const ecRes = validateNumeric(ec, t.ecLabel, 0.0, 20.0);
    if (!ecRes.ok) {
      setValidationError(ecRes.error);
      return;
    }
    const ocRes = validateNumeric(oc, t.ocLabel, 0.0, 5.0);
    if (!ocRes.ok) {
      setValidationError(ocRes.error);
      return;
    }
    const nRes = validateNumeric(nVal, t.nLabel, 0, 1000);
    if (!nRes.ok) {
      setValidationError(nRes.error);
      return;
    }
    const pRes = validateNumeric(pVal, t.pLabel, 0, 500);
    if (!pRes.ok) {
      setValidationError(pRes.error);
      return;
    }
    const kRes = validateNumeric(kVal, t.kLabel, 0, 1500);
    if (!kRes.ok) {
      setValidationError(kRes.error);
      return;
    }

    const microLabels: Record<string, string> = {
      zn: t.znLabel,
      fe: t.feLabel,
      mn: t.mnLabel,
      cu: t.cuLabel,
      b: t.bLabel,
      s: t.sLabel,
    };
    const microObj: Record<string, number> = {};
    for (const [k, v] of Object.entries(micro)) {
      const mc = validateNumeric(v, microLabels[k] ?? k.toUpperCase(), 0, 1000);
      if (!mc.ok) {
        setValidationError(mc.error);
        return;
      }
      if (mc.value !== null) microObj[k] = mc.value;
    }

    setValidationError(null);
    const test: SoilTest = {
      ph: phRes.value,
      ec: ecRes.value,
      oc: ocRes.value,
      n: nRes.value,
      p: pRes.value,
      k: kRes.value,
      n_rating: nRating,
      p_rating: pRating,
      k_rating: kRating,
      micronutrients: Object.keys(microObj).length > 0 ? microObj : null,
    };

    onSave(test);
    onClose();
  };

  const handleClear = () => {
    setPh("");
    setEc("");
    setOc("");
    setNRating(null);
    setPRating(null);
    setKRating(null);
    setNVal("");
    setPVal("");
    setKVal("");
    setMicro({});
    setValidationError(null);
  };

  return (
    <BottomSheet
      icon="sprout"
      locale={locale}
      onClose={onClose}
      sheetClass="info-sheet-scroll soil-test-entry-sheet"
      title={t.soilTestEntryTitle}
    >
      <p className="provenance-meta">{t.soilTestEntryDesc}</p>

      <section className="soil-test-stepper-group">
        {/* pH Stepper */}
        <div className="soil-stepper-row">
          <div className="soil-stepper-info">
            <strong>{t.phLabel}</strong>
            <small>3.0 - 11.0</small>
          </div>
          <div className="soil-stepper-controls">
            <button
              aria-label="Decrease pH"
              className="stepper-btn"
              onClick={() => setPh((v) => stepNumber(v, -0.1, 3.0, 11.0, 1))}
              type="button"
            >
              -
            </button>
            <input
              aria-label={t.phLabel}
              className="stepper-input"
              inputMode="decimal"
              onChange={(e) => {
                setValidationError(null);
                setPh(e.target.value);
              }}
              placeholder="--"
              value={ph}
            />
            <button
              aria-label="Increase pH"
              className="stepper-btn"
              onClick={() => setPh((v) => stepNumber(v, 0.1, 3.0, 11.0, 1))}
              type="button"
            >
              +
            </button>
          </div>
        </div>

        {/* EC Stepper */}
        <div className="soil-stepper-row">
          <div className="soil-stepper-info">
            <strong>{t.ecLabel}</strong>
            <small>0.0 - 20.0 dS/m</small>
          </div>
          <div className="soil-stepper-controls">
            <button
              aria-label="Decrease EC"
              className="stepper-btn"
              onClick={() => setEc((v) => stepNumber(v, -0.1, 0.0, 20.0, 1))}
              type="button"
            >
              -
            </button>
            <input
              aria-label={t.ecLabel}
              className="stepper-input"
              inputMode="decimal"
              onChange={(e) => {
                setValidationError(null);
                setEc(e.target.value);
              }}
              placeholder="--"
              value={ec}
            />
            <button
              aria-label="Increase EC"
              className="stepper-btn"
              onClick={() => setEc((v) => stepNumber(v, 0.1, 0.0, 20.0, 1))}
              type="button"
            >
              +
            </button>
          </div>
        </div>

        {/* OC Stepper */}
        <div className="soil-stepper-row">
          <div className="soil-stepper-info">
            <strong>{t.ocLabel}</strong>
            <small>0.00 - 5.00 %</small>
          </div>
          <div className="soil-stepper-controls">
            <button
              aria-label="Decrease OC"
              className="stepper-btn"
              onClick={() => setOc((v) => stepNumber(v, -0.05, 0.0, 5.0, 2))}
              type="button"
            >
              -
            </button>
            <input
              aria-label={t.ocLabel}
              className="stepper-input"
              inputMode="decimal"
              onChange={(e) => {
                setValidationError(null);
                setOc(e.target.value);
              }}
              placeholder="--"
              value={oc}
            />
            <button
              aria-label="Increase OC"
              className="stepper-btn"
              onClick={() => setOc((v) => stepNumber(v, 0.05, 0.0, 5.0, 2))}
              type="button"
            >
              +
            </button>
          </div>
        </div>
      </section>

      {/* Primary Nutrients: Chips + Optional Numeric */}
      <section className="soil-npk-group">
        {/* Nitrogen (N) */}
        <div className="npk-field-block">
          <div className="npk-header-row">
            <strong>{t.nLabel}</strong>
            <input
              aria-label={`${t.nLabel} (kg/ha)`}
              className="npk-numeric-input"
              inputMode="numeric"
              onChange={(e) => {
                setValidationError(null);
                setNVal(e.target.value);
              }}
              placeholder="kg/ha"
              value={nVal}
            />
          </div>
          <div className="rating-chips-row">
            {(["low", "medium", "high"] as const).map((r) => (
              <button
                aria-pressed={nRating === r}
                className={`rating-chip ${nRating === r ? "is-selected" : ""}`}
                key={r}
                onClick={() => setNRating((cur) => (cur === r ? null : r))}
                type="button"
              >
                {r === "low" ? t.ratingLow : r === "medium" ? t.ratingMedium : t.ratingHigh}
              </button>
            ))}
          </div>
        </div>

        {/* Phosphorus (P) */}
        <div className="npk-field-block">
          <div className="npk-header-row">
            <strong>{t.pLabel}</strong>
            <input
              aria-label={`${t.pLabel} (kg/ha)`}
              className="npk-numeric-input"
              inputMode="numeric"
              onChange={(e) => {
                setValidationError(null);
                setPVal(e.target.value);
              }}
              placeholder="kg/ha"
              value={pVal}
            />
          </div>
          <div className="rating-chips-row">
            {(["low", "medium", "high"] as const).map((r) => (
              <button
                aria-pressed={pRating === r}
                className={`rating-chip ${pRating === r ? "is-selected" : ""}`}
                key={r}
                onClick={() => setPRating((cur) => (cur === r ? null : r))}
                type="button"
              >
                {r === "low" ? t.ratingLow : r === "medium" ? t.ratingMedium : t.ratingHigh}
              </button>
            ))}
          </div>
        </div>

        {/* Potassium (K) */}
        <div className="npk-field-block">
          <div className="npk-header-row">
            <strong>{t.kLabel}</strong>
            <input
              aria-label={`${t.kLabel} (kg/ha)`}
              className="npk-numeric-input"
              inputMode="numeric"
              onChange={(e) => {
                setValidationError(null);
                setKVal(e.target.value);
              }}
              placeholder="kg/ha"
              value={kVal}
            />
          </div>
          <div className="rating-chips-row">
            {(["low", "medium", "high"] as const).map((r) => (
              <button
                aria-pressed={kRating === r}
                className={`rating-chip ${kRating === r ? "is-selected" : ""}`}
                key={r}
                onClick={() => setKRating((cur) => (cur === r ? null : r))}
                type="button"
              >
                {r === "low" ? t.ratingLow : r === "medium" ? t.ratingMedium : t.ratingHigh}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Collapsible Micronutrients */}
      <details className="micronutrients-disclosure">
        <summary className="disclosure-summary">
          <span>{t.micronutrientsMore}</span>
          <Icon name="chevron" size={18} />
        </summary>
        <div className="micronutrients-grid">
          {[
            { key: "zn", label: t.znLabel },
            { key: "fe", label: t.feLabel },
            { key: "mn", label: t.mnLabel },
            { key: "cu", label: t.cuLabel },
            { key: "b", label: t.bLabel },
            { key: "s", label: t.sLabel },
          ].map((item) => (
            <label className="micro-field-label" key={item.key}>
              <span>{item.label}</span>
              <input
                aria-label={item.label}
                inputMode="decimal"
                onChange={(e) => {
                  setValidationError(null);
                  setMicro((cur) => ({ ...cur, [item.key]: e.target.value }));
                }}
                placeholder="ppm"
                value={micro[item.key] ?? ""}
              />
            </label>
          ))}
        </div>
      </details>

      {cardRecommendations && cardRecommendations.length > 0 && (
        <div className="soil-card-printed-advice">
          <strong>{t.soilCardFromYourCard}</strong>
          <ul>
            {cardRecommendations.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}

      {validationError && (
        <div className="soil-test-error" role="alert">
          {validationError}
        </div>
      )}

      <div className="soil-test-actions">
        <PrimaryButton icon="check" onClick={handleSave}>
          {t.saveSoilTest}
        </PrimaryButton>
        <div className="secondary-actions-row">
          <button className="quiet-action-btn" onClick={handleClear} type="button">
            {t.clearSoilTest}
          </button>
          {initialValues && onRemove && (
            <button
              className="quiet-action-btn danger"
              onClick={() => {
                onRemove();
                onClose();
              }}
              type="button"
            >
              {t.removeSoilTest}
            </button>
          )}
        </div>
      </div>
    </BottomSheet>
  );
}
