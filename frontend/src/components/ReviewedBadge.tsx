import { I18N_COPY, type Locale } from "../i18n";
import { fetchJson } from "../api/client";
import { useCachedQuery } from "../api/useCachedQuery";

export type ReviewBadgeResponse = {
  approved: boolean;
  reviewer_name?: string;
  institution?: string;
  reviewed_at?: string;
  rules_version?: string;
};

export function ReviewedBadge({ locale }: { locale: Locale }) {
  const t = I18N_COPY[locale].ux.reviewBadge;
  const { data } = useCachedQuery<ReviewBadgeResponse>(
    "review-badge:v1",
    (signal) => fetchJson<ReviewBadgeResponse>("/v1/review/badge", { signal }),
    { staleTimeMs: 5 * 60 * 1000 },
  );

  if (!data?.approved || !data.reviewer_name || !data.institution || !data.reviewed_at) {
    return null;
  }

  const formattedDate = data.reviewed_at.slice(0, 10);
  const label = t.reviewedBy
    .replace("{name}", data.reviewer_name)
    .replace("{institution}", data.institution)
    .replace("{date}", formattedDate);

  return (
    <p className="reviewed-signoff-badge" data-testid="reviewed-signoff-badge">
      {label}
    </p>
  );
}
