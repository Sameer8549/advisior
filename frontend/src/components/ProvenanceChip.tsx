import { I18N_COPY, type Locale } from "../i18n";
import { sanitizeFriendlySourceLabel } from "../engine/whyAnalysis";
import { Icon } from "./Icons";

export function formatClockTime(isoOrDate?: string | null): string {
  if (!isoOrDate) return "--:--";
  const parsed = new Date(isoOrDate);
  if (Number.isNaN(parsed.getTime())) {
    const match = isoOrDate.match(/T(\d{2}:\d{2})/);
    return match ? match[1] : isoOrDate.slice(0, 16);
  }
  const hh = String(parsed.getHours()).padStart(2, "0");
  const mm = String(parsed.getMinutes()).padStart(2, "0");
  return `${hh}:${mm}`;
}

export function formatAgeDuration(seconds: number): string {
  if (seconds < 60) return `${Math.max(0, Math.round(seconds))}s`;
  const mins = Math.floor(seconds / 60);
  if (mins < 60) return `${mins}m`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h`;
  return `${Math.floor(hrs / 24)}d`;
}

export function ProvenanceChip({
  locale,
  source,
  fetchedAt,
  cached = false,
  cacheAgeSeconds,
  unavailable = false,
  offlineResult = false,
  note,
  compact = false,
}: {
  locale: Locale;
  source?: string | null;
  fetchedAt?: string | null;
  cached?: boolean;
  cacheAgeSeconds?: number;
  unavailable?: boolean;
  offlineResult?: boolean;
  note?: string | null;
  compact?: boolean;
}) {
  const t = I18N_COPY[locale];
  const src = sanitizeFriendlySourceLabel(
    source?.trim() || "Crop Advisor",
    t.ux.sourcesSheet.agronomyFriendlyName,
    locale,
  );
  const timeStr = formatClockTime(fetchedAt);
  const ageStr =
    typeof cacheAgeSeconds === "number" && cacheAgeSeconds >= 0
      ? formatAgeDuration(cacheAgeSeconds)
      : "0s";
  const parsedTime = fetchedAt ? Date.parse(fetchedAt) : NaN;
  const isFreshLive =
    !unavailable &&
    !offlineResult &&
    !cached &&
    !Number.isNaN(parsedTime) &&
    Date.now() - parsedTime <= 15 * 60 * 1000 &&
    (typeof cacheAgeSeconds !== "number" || cacheAgeSeconds <= 15 * 60);

  const label = unavailable
    ? t.freshnessUnavailable.replace("{source}", src)
    : offlineResult
      ? `${t.offlineResultLabel.replace("{source}", src)} · ${t.offlineLastUpdated.replace("{age}", ageStr)}`
      : cached
        ? `${t.freshnessOfflineCache.replace("{time}", timeStr).replace("{source}", src)} (${t.offlineLastUpdated.replace("{age}", ageStr)})`
        : t.freshnessUpdated.replace("{time}", timeStr).replace("{source}", src);

  const ageBadge = isFreshLive ? t.ux.sourcesSheet.liveBadge : null;

  return (
    <div
      className={`provenance-chip ${unavailable ? "is-unavailable" : cached || offlineResult ? "is-cached" : ""} ${compact ? "is-compact" : ""}`}
      role="note"
    >
      <Icon name={unavailable ? "alert" : "clock"} size={14} />
      <span>{label}</span>
      {ageBadge && <em>{ageBadge}</em>}
      {note && <em>{note}</em>}
    </div>
  );
}
