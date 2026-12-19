import { I18N_COPY, type Locale } from "../i18n";
import { Icon } from "../components/Icons";
import { ReviewedBadge } from "../components/ReviewedBadge";

export function EthicsLimitationsScreen({
  locale,
  onBack,
}: {
  locale: Locale;
  onBack: () => void;
}) {
  const t = I18N_COPY[locale];
  const te = t.ux.ethicsPage;

  return (
    <section className="screen settings-screen" data-testid="ethics-limitations-screen">
      <header className="top-bar">
        <button aria-label={t.back} className="back-circle" onClick={onBack} type="button">
          <Icon name="back" />
        </button>
        <h1>{te.title}</h1>
        <span />
      </header>

      <div className="settings-list">
        <section className="settings-group">
          <h2>{te.doesNotTitle}</h2>
          <ul style={{ margin: 0, paddingLeft: "20px", display: "grid", gap: "8px" }}>
            {te.doesNotItems.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>

        <section className="settings-group">
          <h2>{te.privacyTitle}</h2>
          <ul style={{ margin: 0, paddingLeft: "20px", display: "grid", gap: "8px" }}>
            {te.privacyItems.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>

        <section className="settings-group">
          <h2>{te.reviewTitle}</h2>
          <ReviewedBadge locale={locale} />
          <p style={{ margin: 0 }}>{te.reviewPendingNote}</p>
        </section>

        <section className="settings-group">
          <h2>{te.pilotTitle}</h2>
          <p style={{ margin: 0 }}>{te.pilotText}</p>
        </section>

        <section className="settings-group">
          <a className="ask-kcc-link" href="tel:18001801551">
            <Icon name="phone" size={20} />
            <span>{te.helpline}</span>
          </a>
        </section>
      </div>
    </section>
  );
}
