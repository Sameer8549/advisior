import { I18N_COPY, type Locale } from "../i18n";
import type { FriendlySourceItem } from "../engine/whyAnalysis";
import { BottomSheet } from "./BottomSheet";
import { formatClockTime } from "./ProvenanceChip";
import { ReviewedBadge } from "./ReviewedBadge";

export function SourcesSheet({
  locale,
  sources,
  onClose,
}: {
  locale: Locale;
  sources: FriendlySourceItem[];
  onClose: () => void;
}) {
  const t = I18N_COPY[locale];
  const ts = t.ux.sourcesSheet;

  return (
    <BottomSheet
      backdropClass="result-backdrop"
      icon="eye"
      locale={locale}
      onClose={onClose}
      sheetClass="info-sheet-scroll sources-sheet"
      title={ts.title}
    >
      <ReviewedBadge locale={locale} />
      <div className="sources-sheet-list" data-testid="sources-sheet-list">
        {sources.map((src) => {
          const statusLabel =
            src.status === "live"
              ? ts.liveBadge
              : src.status === "cached"
                ? ts.cachedBadge
                : ts.staticBadge;

          return (
            <article className="source-detail-card" key={src.id}>
              <header className="source-detail-head">
                <strong>{src.friendlyName}</strong>
                <div className="source-badges">
                  <span className={`source-status-pill status-${src.status}`}>{statusLabel}</span>
                  {src.pendingReview && (
                    <span className="source-pending-pill">{ts.expertReviewPending}</span>
                  )}
                </div>
              </header>
              <dl className="source-detail-meta">
                <div>
                  <dt>{ts.periodLabel}</dt>
                  <dd>{src.period}</dd>
                </div>
                <div>
                  <dt>{ts.licenceLabel}</dt>
                  <dd>{src.licence}</dd>
                </div>
                {src.fetchedAt && (
                  <div>
                    <dt>{ts.fetchedLabel}</dt>
                    <dd>{formatClockTime(src.fetchedAt)}</dd>
                  </div>
                )}
              </dl>
            </article>
          );
        })}
      </div>
    </BottomSheet>
  );
}
