import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { I18N_COPY, type Locale } from "../i18n";
import type { IconName } from "../engine/advisor";
import { Icon } from "./Icons";

const FOCUSABLE_SELECTOR = [
  "a[href]",
  "button:not([disabled])",
  "input:not([disabled])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  "[tabindex]:not([tabindex='-1'])",
].join(", ");

export function BottomSheet({
  locale,
  title,
  icon,
  sheetClass = "",
  backdropClass = "",
  onClose,
  children,
}: {
  locale: Locale;
  title: string;
  icon: IconName;
  sheetClass?: string;
  backdropClass?: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const t = I18N_COPY[locale];
  const [snap, setSnap] = useState<"half" | "full">("half");
  const [dragOffset, setDragOffset] = useState(0);
  const startYRef = useRef<number | null>(null);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    openerRef.current = document.activeElement as HTMLElement | null;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const dialog = dialogRef.current;
    if (dialog) {
      const focusables = dialog.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR);
      (focusables[0] ?? dialog).focus();
    }

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRef.current();
        return;
      }
      if (event.key === "Tab" && dialog) {
        const items = Array.from(dialog.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)).filter(
          (el) => el.offsetParent !== null,
        );
        if (items.length === 0) {
          event.preventDefault();
          return;
        }
        const first = items[0];
        const last = items[items.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = prevOverflow;
      openerRef.current?.focus?.();
    };
  }, []);

  const sheetTree = (
    <div
      className={`sheet-backdrop ${backdropClass}`}
      onClick={(ev) => {
        if (ev.target === ev.currentTarget) onClose();
      }}
      role="presentation"
    >
      <div
        aria-label={title}
        aria-modal="true"
        className={`bottom-sheet ${sheetClass} snap-${snap}`}
        ref={dialogRef}
        role="dialog"
        style={
          dragOffset !== 0 ? { transform: `translateY(${Math.max(-32, dragOffset)}px)` } : undefined
        }
        tabIndex={-1}
      >
        <div
          className="drag-handle-zone"
          onTouchEnd={() => {
            if (dragOffset > 90) {
              setDragOffset(0);
              onClose();
              return;
            }
            if (dragOffset < -50) setSnap("full");
            else if (dragOffset > 35 && snap === "full") setSnap("half");
            setDragOffset(0);
            startYRef.current = null;
          }}
          onTouchMove={(ev) => {
            if (startYRef.current === null) return;
            setDragOffset(ev.touches[0].clientY - startYRef.current);
          }}
          onTouchStart={(ev) => {
            startYRef.current = ev.touches[0].clientY;
          }}
        >
          <span className="drag-handle" />
        </div>
        <div className="sheet-heading">
          <div>
            <span className="sheet-icon">
              <Icon name={icon} size={26} />
            </span>
            <h2>{title}</h2>
          </div>
          <div className="sheet-controls">
            <button
              aria-expanded={snap === "full"}
              aria-label={snap === "full" ? t.sheetCollapse : t.sheetExpand}
              className="sheet-snap-btn"
              onClick={() => setSnap((prev) => (prev === "full" ? "half" : "full"))}
              type="button"
            >
              <Icon name="chevron" size={20} />
            </button>
            <button aria-label={t.close} onClick={onClose} type="button">
              <Icon name="close" />
            </button>
          </div>
        </div>
        <div className="sheet-body">{children}</div>
      </div>
    </div>
  );

  return typeof document !== "undefined" ? createPortal(sheetTree, document.body) : sheetTree;
}
