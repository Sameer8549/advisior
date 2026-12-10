import type { ReactNode } from "react";
import type { IconName, UiCropResult } from "../engine/advisor";

export function Icon({ name, size = 24 }: { name: IconName; size?: number }) {
  const attrs = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2.2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };
  const paths: Record<IconName, ReactNode> = {
    sprout: (
      <>
        <path d="M12 21v-9" />
        <path d="M12 14c-5.2 0-7.2-2.8-7.2-7.2C9.3 6.8 12 8.9 12 14Z" />
        <path d="M12 11c0-4.6 2.5-7 7.5-7 0 4.5-2.2 7-7.5 7Z" />
        <path d="M6 21h12" />
      </>
    ),
    mic: (
      <>
        <rect x="8.2" y="3" width="7.6" height="12" rx="3.8" />
        <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3M8.5 21h7" />
      </>
    ),
    location: (
      <>
        <path d="M20 10c0 5.5-8 11-8 11S4 15.5 4 10a8 8 0 1 1 16 0Z" />
        <circle cx="12" cy="10" r="2.5" />
      </>
    ),
    rain: (
      <>
        <path d="M6 16.5h11.4a3.7 3.7 0 0 0 .2-7.4A5.6 5.6 0 0 0 7.1 8 4.3 4.3 0 0 0 6 16.5Z" />
        <path d="m8 19-1 2M13 19l-1 2M18 19l-1 2" />
      </>
    ),
    scan: (
      <>
        <path d="M8 3H4a1 1 0 0 0-1 1v4M16 3h4a1 1 0 0 1 1 1v4M8 21H4a1 1 0 0 1-1-1v-4M16 21h4a1 1 0 0 0 1-1v-4" />
        <path d="M7 12h10M12 7v10" />
      </>
    ),
    field: (
      <>
        <path d="M3 8c3.2-2.2 5.5 2 8.8-.3C15 5.4 17.9 8.9 21 7" />
        <path d="M3 13c3.2-2.2 5.5 2 8.8-.3C15 10.4 17.9 13.9 21 12" />
        <path d="M3 18c3.2-2.2 5.5 2 8.8-.3C15 15.4 17.9 18.9 21 17" />
      </>
    ),
    language: (
      <>
        <path d="M4 5h10M9 3v2M6 5c.5 4 3.2 7.2 7 8.5M12 5c-.6 3.7-3.2 7-7 9" />
        <path d="m14 20 3.2-8 3.2 8M15.2 17h4" />
      </>
    ),
    type: (
      <>
        <path d="M4 7V4h12v3M10 4v16M7 20h6" />
        <path d="M16 11h5M18.5 11v9M17 20h3" />
      </>
    ),
    arrow: <path d="M5 12h14M14 7l5 5-5 5" />,
    close: <path d="m5 5 14 14M19 5 5 19" />,
    chevron: <path d="m9 6 6 6-6 6" />,
    cloud: (
      <>
        <path d="M5.5 16.5h12a3.5 3.5 0 0 0 0-7 5.7 5.7 0 0 0-10.8-1A4.1 4.1 0 0 0 5.5 16.5Z" />
        <path d="m8 19-1 2M13 19l-1 2M18 19l-1 2" />
      </>
    ),
    back: <path d="m15 5-7 7 7 7M8 12h12" />,
    speaker: (
      <>
        <path d="M5 9H2.8v6H5l5 4V5L5 9Z" />
        <path d="M14 9a4.2 4.2 0 0 1 0 6M17 6a8 8 0 0 1 0 12" />
      </>
    ),
    check: <path d="m5 12.5 4.2 4.2L19 7" />,
    camera: (
      <>
        <path d="M4 7h3l1.5-2h7L17 7h3a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2Z" />
        <circle cx="12" cy="13" r="4" />
      </>
    ),
    edit: (
      <>
        <path d="m4 20 4.5-1 10-10-3.5-3.5-10 10L4 20Z" />
        <path d="m13.5 7 3.5 3.5" />
      </>
    ),
    water: (
      <>
        <path d="M12 2.8S5.8 10 5.8 15.2a6.2 6.2 0 0 0 12.4 0C18.2 10 12 2.8 12 2.8Z" />
        <path d="M9 16.2c.5 1.5 1.5 2.2 3 2.3" />
      </>
    ),
    sun: (
      <>
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M19.1 4.9l-1.4 1.4M6.3 17.7l-1.4 1.4" />
      </>
    ),
    save: (
      <>
        <path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1Z" />
        <path d="M9 8h6" />
      </>
    ),
    share: (
      <>
        <circle cx="18" cy="5" r="2.5" />
        <circle cx="6" cy="12" r="2.5" />
        <circle cx="18" cy="19" r="2.5" />
        <path d="m8.2 10.8 7.6-4.5M8.2 13.2l7.6 4.5" />
      </>
    ),
    phone: (
      <>
        <path d="M5 3h4l2 5-2.5 1.8a16 16 0 0 0 5.7 5.7L16 13l5 2v4c0 1.1-.9 2-2 2C10.2 20.5 3.5 13.8 3 5c0-1.1.9-2 2-2Z" />
      </>
    ),
    alert: (
      <>
        <path d="M12 3 2.7 20h18.6L12 3Z" />
        <path d="M12 9v5M12 17.2v.1" />
      </>
    ),
    calendar: (
      <>
        <rect x="3" y="5" width="18" height="16" rx="2" />
        <path d="M7 3v4M17 3v4M3 10h18M8 14h3M14 14h2M8 17h2" />
      </>
    ),
    clock: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </>
    ),
    gear: (
      <>
        <circle cx="12" cy="12" r="3" />
        <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4V21a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9A1.7 1.7 0 0 0 3 14H2.8v-4H3a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1a1.7 1.7 0 0 0 1.9.3A1.7 1.7 0 0 0 10 3V2.8h4V3a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v4H21a1.7 1.7 0 0 0-1.6 1Z" />
      </>
    ),
    trash: (
      <>
        <path d="M4 7h16M9 7V4h6v3M7 7l1 14h8l1-14M10 11v6M14 11v6" />
      </>
    ),
    wifi: (
      <>
        <path d="M3 9a14 14 0 0 1 18 0M6.5 12.5a9 9 0 0 1 11 0M10 16a4 4 0 0 1 4 0" />
        <circle cx="12" cy="19.5" r=".8" fill="currentColor" stroke="none" />
      </>
    ),
    update: (
      <>
        <path d="M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6" />
      </>
    ),
    download: (
      <>
        <path d="M12 3v12M7 10l5 5 5-5M4 21h16" />
      </>
    ),
    eye: (
      <>
        <path d="M2.5 12s3.5-6 9.5-6 9.5 6 9.5 6-3.5 6-9.5 6-9.5-6-9.5-6Z" />
        <circle cx="12" cy="12" r="2.5" />
      </>
    ),
  };
  return <svg {...attrs}>{paths[name]}</svg>;
}

export function BrandMark({ size = 48 }: { size?: number }) {
  return (
    <svg
      aria-label="Crop Advisor field and seedling mark"
      className="brand-mark-svg"
      height={size}
      role="img"
      viewBox="0 0 64 64"
      width={size}
    >
      <rect
        fill="var(--lime)"
        height="58"
        rx="18"
        stroke="var(--ink)"
        strokeWidth="4"
        width="58"
        x="3"
        y="3"
      />
      <path
        d="M13 45c9-3 29-3 38 0M16 51c8-2 24-2 32 0"
        fill="none"
        stroke="var(--ink)"
        strokeLinecap="round"
        strokeWidth="4"
      />
      <path d="M32 44V25" fill="none" stroke="var(--ink)" strokeLinecap="round" strokeWidth="5" />
      <path
        d="M30 29C21 30 16 25 16 17c9-1 15 3 14 12Z"
        fill="var(--marigold)"
        stroke="var(--ink)"
        strokeLinejoin="round"
        strokeWidth="4"
      />
      <path
        d="M34 25c1-9 7-13 15-11 0 9-6 14-15 11Z"
        fill="var(--mist)"
        stroke="var(--ink)"
        strokeLinejoin="round"
        strokeWidth="4"
      />
    </svg>
  );
}

export function Logo({
  light = false,
  label = "Crop Advisor",
}: {
  light?: boolean;
  label?: string;
}) {
  return (
    <div className={`logo ${light ? "logo-light" : ""}`}>
      <BrandMark size={44} />
      <strong>{label}</strong>
    </div>
  );
}

export function CropIllustration({ crop }: { crop: UiCropResult }) {
  return (
    <svg
      className={`result-crop-art art-${crop.name.toLowerCase()}`}
      viewBox="0 0 240 280"
      aria-hidden="true"
    >
      <path
        className="plant-stem"
        d="M118 262V72M116 128 69 98M120 163l55-40M117 200l-58-35M121 226l53-34"
      />
      <path className="plant-leaf" d="M111 129C76 131 62 116 62 92c31-2 48 11 49 37Z" />
      <path className="plant-leaf" d="M125 164c37 1 54-17 56-47-34 0-54 16-56 47Z" />
      <path className="plant-leaf" d="M110 202c-36 1-51-14-53-42 31-1 49 13 53 42Z" />
      <path className="plant-leaf" d="M126 228c34 1 50-15 52-42-31 0-49 14-52 42Z" />
      {crop.name === "Cotton" ? (
        <>
          <circle className="crop-fruit light-fruit" cx="117" cy="58" r="28" />
          <path className="fruit-line" d="M117 31v54M90 58h54M98 39l39 38M137 39 98 77" />
        </>
      ) : crop.name === "Jowar" ? (
        <path className="crop-fruit grain-head" d="M115 18c-30 12-31 47 2 65 32-19 31-54-2-65Z" />
      ) : (
        <>
          <path className="crop-fruit pod" d="M86 72c-20 7-26 26-13 42 20-6 29-25 13-42Z" />
          <path className="crop-fruit pod" d="M161 85c20 7 26 26 13 42-20-6-29-25-13-42Z" />
          <circle className="seed-dot" cx="80" cy="94" r="4" />
          <circle className="seed-dot" cx="168" cy="106" r="4" />
        </>
      )}
      <path className="ground-line" d="M54 263h128" />
    </svg>
  );
}
