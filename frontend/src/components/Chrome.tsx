import type { ReactNode } from "react";
import type { IconName } from "../engine/advisor";
import { Icon } from "./Icons";

export function PrimaryButton({
  children,
  icon = "arrow",
  onClick,
  extraClass = "",
  disabled = false,
}: {
  children: ReactNode;
  icon?: IconName;
  onClick: () => void;
  extraClass?: string;
  disabled?: boolean;
}) {
  return (
    <button
      className={`primary-button ${extraClass}`}
      disabled={disabled}
      onClick={onClick}
      type="button"
    >
      <span>{children}</span>
      <Icon name={icon} size={28} />
    </button>
  );
}

export function VoiceButton({
  listening,
  label,
  onClick,
}: {
  listening: boolean;
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      aria-label={label}
      aria-pressed={listening}
      className={`voice-fab ${listening ? "is-listening" : ""}`}
      onClick={onClick}
      type="button"
    >
      <Icon name="mic" size={28} />
      <span>{label}</span>
    </button>
  );
}

export function InnerHeader({
  title,
  backLabel = "Back",
  onBack,
  action,
  asHeading = false,
}: {
  title: string;
  backLabel?: string;
  onBack: () => void;
  action?: ReactNode;
  asHeading?: boolean;
}) {
  return (
    <header className="inner-header">
      <button aria-label={backLabel} onClick={onBack} type="button">
        <Icon name="back" />
      </button>
      {asHeading ? (
        <h1 className="inner-header-title" tabIndex={-1}>
          {title}
        </h1>
      ) : (
        <strong>{title}</strong>
      )}
      <div>{action}</div>
    </header>
  );
}

export function StickerToast({ message, kind }: { message: string; kind: "tick" | "cross" }) {
  return (
    <div className={`sticker-toast toast-${kind}`} role="status">
      <span>
        <Icon name={kind === "tick" ? "check" : "close"} size={20} />
      </span>
      <strong>{message}</strong>
    </div>
  );
}

export function ActionLoading({
  label,
  safeNote = "Your work is safe on this phone.",
}: {
  label: string;
  safeNote?: string;
}) {
  return (
    <div className="action-loading" role="status">
      <div className="loading-field">
        <span>
          <i />
          <i />
          <i />
        </span>
        <span>
          <i />
          <i />
          <i />
        </span>
        <span>
          <i />
          <i />
          <i />
        </span>
      </div>
      <strong>{label}</strong>
      <small>{safeNote}</small>
    </div>
  );
}

export function BigSwitch({
  checked,
  label,
  detail,
  onChange,
}: {
  checked: boolean;
  label: string;
  detail: string;
  onChange: () => void;
}) {
  return (
    <button aria-pressed={checked} className="big-switch-row" onClick={onChange} type="button">
      <span>
        <strong>{label}</strong>
        <small>{detail}</small>
      </span>
      <i>
        <b />
      </i>
    </button>
  );
}
