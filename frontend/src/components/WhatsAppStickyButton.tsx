import type { PublicWhatsAppConfig } from "../api/usePublicConfig";
import { I18N_COPY, type Locale } from "../i18n";

function sanitizeDigits(raw?: string): string {
  const digits = String(raw || "").replace(/\D/g, "");
  return digits.length >= 7 ? digits : "";
}

/**
 * Build a WhatsApp chat URL strictly from runtime PublicWhatsAppConfig.
 * Never defaults to any hard-coded number.
 * - sandbox mode: prefill MUST be the configured join phrase (returns null if empty).
 * - production mode: prefill uses config.prefill or localized greeting (fallback "hi").
 */
export function buildWhatsAppChatUrl(
  config?: PublicWhatsAppConfig | null,
  localizedGreeting = "hi",
): string | null {
  if (!config || !config.enabled) return null;
  const digits = sanitizeDigits(config.number);
  if (!digits) return null;
  if (config.mode === "sandbox") {
    const joinPhrase = String(config.prefill || "").trim();
    if (!joinPhrase) return null;
    return `https://wa.me/${digits}?text=${encodeURIComponent(joinPhrase)}`;
  }
  const greeting = String(config.prefill || localizedGreeting || "hi").trim() || "hi";
  return `https://wa.me/${digits}?text=${encodeURIComponent(greeting)}`;
}

/** Kept as a thin wrapper for callers passing explicit runtime config. */
export function getWhatsAppRedirectUrl(
  configOrNumber?: PublicWhatsAppConfig | string | null,
  localizedGreeting = "hi",
): string | null {
  if (!configOrNumber) return null;
  if (typeof configOrNumber === "string") {
    const digits = sanitizeDigits(configOrNumber);
    if (!digits) return null;
    return `https://wa.me/${digits}?text=${encodeURIComponent(localizedGreeting || "hi")}`;
  }
  return buildWhatsAppChatUrl(configOrNumber, localizedGreeting);
}

function WhatsAppIcon({ size = 22 }: { size?: number }) {
  return (
    <svg aria-hidden="true" className="wa-inline-icon" fill="none" height={size} viewBox="0 0 24 24" width={size}>
      <path
        d="M12 3a9 9 0 0 0-7.74 13.6L3 21l4.54-1.19A9 9 0 1 0 12 3Z"
        fill="#25D366"
        stroke="#1B1230"
        strokeLinejoin="round"
        strokeWidth="2.2"
      />
      <path
        d="M9.4 8.9c.2-.4.5-.4.8-.4h.4c.2 0 .4.1.5.4l.7 1.6c.1.2 0 .4-.1.6l-.5.6c-.1.1-.2.3-.1.5.5.9 1.3 1.7 2.2 2.2.2.1.4 0 .5-.1l.6-.5c.2-.1.4-.2.6-.1l1.6.7c.3.1.4.3.4.5v.4c0 .3 0 .6-.4.8-.5.3-1.2.4-2.1.1-1.3-.4-2.7-1.4-3.8-2.5s-2.1-2.5-2.5-3.8c-.3-.9-.2-1.6.1-2.1Z"
        fill="#1B1230"
      />
    </svg>
  );
}

/** In-flow Home card (never fixed-positioned on phones). */
export function WhatsAppChatCard({
  locale,
  config,
}: {
  locale: Locale;
  config?: PublicWhatsAppConfig | null;
}) {
  const t = I18N_COPY[locale].ux.whatsappSticky;
  const href = buildWhatsAppChatUrl(config, t.greeting);
  if (!href || !config) return null;

  return (
    <a
      aria-label={t.aria}
      className="wa-home-card"
      data-testid="whatsapp-home-card"
      href={href}
      rel="noreferrer"
      target="_blank"
    >
      <span className="wa-home-card-icon">
        <WhatsAppIcon size={28} />
      </span>
      <span className="wa-home-card-copy">
        <strong>{t.cardTitle}</strong>
        <small>{t.cardHint}</small>
        {config.mode === "sandbox" && (
          <em className="wa-sandbox-note" data-testid="whatsapp-sandbox-note">
            {t.sandboxNote}
          </em>
        )}
      </span>
      <span className="wa-home-card-cta">{t.cta}</span>
    </a>
  );
}

/** Compact in-flow link for the Results screen footer ("Get this on WhatsApp"). */
export function WhatsAppResultsLink({
  locale,
  config,
}: {
  locale: Locale;
  config?: PublicWhatsAppConfig | null;
}) {
  const t = I18N_COPY[locale].ux.whatsappSticky;
  const href = buildWhatsAppChatUrl(config, t.greeting);
  if (!href) return null;

  return (
    <a
      aria-label={t.resultsLine}
      className="wa-results-link"
      data-testid="whatsapp-results-link"
      href={href}
      rel="noreferrer"
      target="_blank"
    >
      <WhatsAppIcon size={18} />
      <span>{t.resultsLine}</span>
    </a>
  );
}

/**
 * Legacy-named component updated to render an in-flow link strictly from runtime config
 * (never fixed-positioned on phones and never defaulting to any baked-in number).
 */
export function WhatsAppStickyButton({
  locale,
  config,
  enabled,
  publicNumber,
  mode = "production",
  prefill,
}: {
  locale: Locale;
  config?: PublicWhatsAppConfig | null;
  enabled?: boolean;
  publicNumber?: string;
  mode?: "sandbox" | "production";
  prefill?: string;
}) {
  const t = I18N_COPY[locale].ux.whatsappSticky;
  const effective: PublicWhatsAppConfig | null =
    config ??
    (enabled
      ? {
          enabled: true,
          mode,
          number: publicNumber ?? "",
          prefill: prefill ?? (mode === "sandbox" ? "" : t.greeting),
        }
      : null);
  const href = buildWhatsAppChatUrl(effective, t.greeting);
  if (!href) return null;

  return (
    <a
      aria-label={t.aria}
      className="wa-sticky-note"
      data-testid="whatsapp-sticky-btn"
      href={href}
      rel="noreferrer"
      target="_blank"
    >
      <WhatsAppIcon size={20} />
      <span className="wa-sticky-label">{t.cardTitle}</span>
    </a>
  );
}
