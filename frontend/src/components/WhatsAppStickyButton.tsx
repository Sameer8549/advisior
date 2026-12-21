import { I18N_COPY, type Locale } from "../i18n";

function sanitizePublicNumber(raw?: string): string {
  const digits = String(raw || "").replace(/\D/g, "");
  return digits.length >= 7 ? digits : "";
}

export function getWhatsAppRedirectUrl(explicitNumber?: string): string | null {
  const envVal =
    explicitNumber ??
    (typeof import.meta !== "undefined"
      ? (import.meta.env?.VITE_WHATSAPP_PUBLIC_NUMBER as string | undefined)
      : undefined);
  const digits = sanitizePublicNumber(envVal);
  if (!digits) return null;
  return `https://wa.me/${digits}?text=hi`;
}

export function WhatsAppStickyButton({
  locale,
  enabled = false,
  publicNumber,
}: {
  locale: Locale;
  enabled?: boolean;
  publicNumber?: string;
}) {
  if (!enabled) return null;
  const href = getWhatsAppRedirectUrl(publicNumber);
  if (!href) return null;
  const t = I18N_COPY[locale].ux.whatsappSticky;

  return (
    <a
      aria-label={t.aria}
      className="wa-sticky-note"
      data-testid="whatsapp-sticky-btn"
      href={href}
      rel="noreferrer"
      target="_blank"
    >
      <span aria-hidden="true" className="wa-sticky-pin" />
      <svg
        aria-hidden="true"
        className="wa-sticky-icon"
        fill="none"
        height="20"
        viewBox="0 0 24 24"
        width="20"
      >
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
      <span className="wa-sticky-label">{t.label}</span>
    </a>
  );
}
