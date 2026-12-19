import type { ReactNode } from "react";

type VisualKind = "soil" | "season" | "rain" | "water";

function SoilArt({ value }: { value: string }) {
  switch (value) {
    case "black":
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#E8E1D6" height="72" rx="10" width="120" />
          <path d="M0 30 Q30 24 60 30 T120 28 V72 H0 Z" fill="#2B2622" />
          <path d="M0 48 Q40 42 75 50 T120 46 V72 H0 Z" fill="#1F1B18" />
          <path d="M22 31 L27 46 L23 58 M58 29 L53 45 L60 61 M92 31 L88 47 L95 60" fill="none" stroke="#8C7E70" strokeLinecap="round" strokeWidth="2" />
          <path d="M60 12 C60 12 49 20 51 28 C58 28 60 20 60 12 Z" fill="#0B7A43" stroke="#1B1230" strokeWidth="2" />
          <path d="M60 12 C60 12 71 20 69 28 C62 28 60 20 60 12 Z" fill="#B8F04A" stroke="#1B1230" strokeWidth="2" />
        </svg>
      );
    case "red":
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#FCEAD8" height="72" rx="10" width="120" />
          <path d="M0 28 Q35 22 65 29 T120 26 V72 H0 Z" fill="#A4442B" />
          <path d="M0 48 Q30 42 70 49 T120 45 V72 H0 Z" fill="#7D301D" />
          <circle cx="28" cy="40" fill="#D47452" r="3" />
          <circle cx="62" cy="56" fill="#D47452" r="3.5" />
          <circle cx="94" cy="39" fill="#D47452" r="2.8" />
          <path d="M60 10 L60 28" stroke="#1B1230" strokeWidth="2.5" />
          <ellipse cx="53" cy="18" fill="#B8F04A" rx="7" ry="4" stroke="#1B1230" strokeWidth="2" transform="rotate(-20 53 18)" />
          <ellipse cx="67" cy="18" fill="#0B7A43" rx="7" ry="4" stroke="#1B1230" strokeWidth="2" transform="rotate(20 67 18)" />
        </svg>
      );
    case "alluvial":
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#DDF4F8" height="72" rx="10" width="120" />
          <path d="M0 24 Q30 19 60 25 T120 22 V38 H0 Z" fill="#19C7D9" />
          <path d="M0 36 Q35 30 70 36 T120 34 V72 H0 Z" fill="#B79A6B" />
          <path d="M0 50 Q40 44 80 51 T120 48 V72 H0 Z" fill="#8C7148" />
          <path d="M10 31 Q30 28 50 31 M68 30 Q90 27 110 30" fill="none" stroke="#FFFFFF" strokeLinecap="round" strokeWidth="2" />
        </svg>
      );
    case "sandy":
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#FFF4CF" height="72" rx="10" width="120" />
          <path d="M0 34 Q30 18 65 32 T120 24 V72 H0 Z" fill="#D9C08A" />
          <path d="M0 50 Q45 36 85 52 T120 44 V72 H0 Z" fill="#C4A56A" />
          <circle cx="24" cy="44" fill="#7D6234" r="1.8" />
          <circle cx="42" cy="56" fill="#7D6234" r="1.5" />
          <circle cx="64" cy="40" fill="#7D6234" r="2" />
          <circle cx="88" cy="58" fill="#7D6234" r="1.8" />
          <circle cx="102" cy="36" fill="#7D6234" r="1.5" />
          <circle cx="90" cy="16" fill="#FFB000" r="8" stroke="#1B1230" strokeWidth="2" />
        </svg>
      );
    case "laterite":
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#F6E0D6" height="72" rx="10" width="120" />
          <path d="M0 28 Q30 22 60 28 T120 24 V72 H0 Z" fill="#8E4A32" />
          <path d="M0 48 Q35 42 75 50 T120 44 V72 H0 Z" fill="#63301F" />
          <ellipse cx="26" cy="39" fill="#C9773A" rx="7" ry="4.5" stroke="#1B1230" strokeWidth="1.5" />
          <ellipse cx="60" cy="45" fill="#B66334" rx="6" ry="4" stroke="#1B1230" strokeWidth="1.5" />
          <ellipse cx="92" cy="38" fill="#C9773A" rx="8" ry="4.5" stroke="#1B1230" strokeWidth="1.5" />
          <ellipse cx="44" cy="60" fill="#9E5634" rx="5.5" ry="3.5" stroke="#1B1230" strokeWidth="1.5" />
          <ellipse cx="80" cy="59" fill="#C9773A" rx="6.5" ry="3.8" stroke="#1B1230" strokeWidth="1.5" />
        </svg>
      );
    default: // clay
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#EDE7E1" height="72" rx="10" width="120" />
          <path d="M0 28 H120 V72 H0 Z" fill="#6F5B4A" />
          <path d="M0 42 H120 V72 H0 Z" fill="#5A4738" />
          <path d="M0 56 H120 V72 H0 Z" fill="#46362A" />
          <path d="M12 35 H108 M18 49 H102 M10 63 H110" stroke="#9B8776" strokeDasharray="8 6" strokeLinecap="round" strokeWidth="2" />
        </svg>
      );
  }
}

function SeasonArt({ value }: { value: string }) {
  switch (value) {
    case "kharif":
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#DCEEF9" height="72" rx="10" width="120" />
          <path d="M32 38 H86 A12 12 0 0 0 84 15 A17 17 0 0 0 51 12 A13 13 0 0 0 32 38 Z" fill="#FFFFFF" stroke="#1B1230" strokeWidth="2.5" />
          <path d="M40 46 L36 56 M58 46 L54 58 M76 46 L72 56" stroke="#3A2FD8" strokeLinecap="round" strokeWidth="3.2" />
          <path d="M0 64 Q35 58 65 64 T120 62 V72 H0 Z" fill="#0B7A43" />
        </svg>
      );
    case "rabi":
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#F0E7FF" height="72" rx="10" width="120" />
          <circle cx="60" cy="40" fill="#FFB000" r="18" stroke="#1B1230" strokeWidth="2.5" />
          <path d="M0 48 Q40 40 80 48 T120 46 V72 H0 Z" fill="#0B7A43" />
          <path d="M0 59 Q35 53 75 59 T120 57 V72 H0 Z" fill="#B8F04A" />
        </svg>
      );
    default: // zaid
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#FFF2CC" height="72" rx="10" width="120" />
          <circle cx="60" cy="30" fill="#FFB000" r="14" stroke="#1B1230" strokeWidth="2.5" />
          <path d="M60 8 V12 M60 48 V52 M38 30 H42 M78 30 H82 M44 14 L47 17 M73 43 L76 46 M76 14 L73 17 M47 43 L44 46" stroke="#1B1230" strokeLinecap="round" strokeWidth="2.5" />
          <path d="M0 56 Q35 50 75 57 T120 54 V72 H0 Z" fill="#C9773A" />
        </svg>
      );
  }
}

function RainArt({ value }: { value: string }) {
  const count = value === "low" ? 1 : value === "medium" ? 2 : 3;
  const xs = count === 1 ? [60] : count === 2 ? [45, 75] : [36, 60, 84];
  return (
    <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
      <rect fill={value === "high" ? "#CDE9F7" : value === "medium" ? "#E2F2FB" : "#F5F3FA"} height="72" rx="10" width="120" />
      <path d="M28 32 H88 A10 10 0 0 0 86 13 A14 14 0 0 0 58 10 A11 11 0 0 0 28 32 Z" fill={value === "high" ? "#3A2FD8" : "#FFFFFF"} stroke="#1B1230" strokeWidth="2.2" />
      {xs.map((x) => (
        <path
          d={`M${x} 40 C${x - 7} 51 ${x - 7} 58 ${x} 58 C${x + 7} 58 ${x + 7} 51 ${x} 40 Z`}
          fill={value === "high" ? "#19C7D9" : "#3A2FD8"}
          key={x}
          stroke="#1B1230"
          strokeWidth="2"
        />
      ))}
    </svg>
  );
}

function WaterArt({ value }: { value: string }) {
  switch (value) {
    case "rainfed":
      return <RainArt value="medium" />;
    case "borewell":
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#E9F3FF" height="72" rx="10" width="120" />
          <rect fill="#1B1230" height="36" rx="3" width="14" x="53" y="24" />
          <rect fill="#3A2FD8" height="10" rx="3" width="42" x="48" y="18" stroke="#1B1230" strokeWidth="2" />
          <path d="M88 28 C82 38 82 46 88 46 C94 46 94 38 88 28 Z" fill="#19C7D9" stroke="#1B1230" strokeWidth="2" />
          <path d="M0 58 H120 V72 H0 Z" fill="#A4442B" />
        </svg>
      );
    case "canal":
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#E6F8E8" height="72" rx="10" width="120" />
          <path d="M0 36 L44 26 L76 26 L120 36 V72 H0 Z" fill="#0B7A43" />
          <path d="M44 26 L76 26 L98 72 L22 72 Z" fill="#19C7D9" stroke="#1B1230" strokeWidth="2.2" />
          <path d="M52 40 H68 M46 54 H74" stroke="#FFFFFF" strokeLinecap="round" strokeWidth="2.5" />
        </svg>
      );
    case "tank":
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#E8F6FB" height="72" rx="10" width="120" />
          <ellipse cx="60" cy="44" fill="#19C7D9" rx="44" ry="18" stroke="#1B1230" strokeWidth="2.5" />
          <path d="M36 42 Q48 38 60 42 T84 42" fill="none" stroke="#FFFFFF" strokeLinecap="round" strokeWidth="2.5" />
          <path d="M16 58 Q60 66 104 58" fill="none" stroke="#6F5B4A" strokeLinecap="round" strokeWidth="4" />
        </svg>
      );
    default: // drip
      return (
        <svg aria-hidden="true" className="wa-tile-art" viewBox="0 0 120 72">
          <rect fill="#F4FDE8" height="72" rx="10" width="120" />
          <rect fill="#1B1230" height="7" rx="3.5" width="96" x="12" y="20" />
          {[32, 60, 88].map((x) => (
            <path
              d={`M${x} 29 C${x - 5} 37 ${x - 5} 43 ${x} 43 C${x + 5} 43 ${x + 5} 37 ${x} 29 Z`}
              fill="#19C7D9"
              key={x}
              stroke="#1B1230"
              strokeWidth="1.8"
            />
          ))}
          <path d="M0 54 H120 V72 H0 Z" fill="#6F5B4A" />
          <path d="M46 54 C44 45 50 42 54 46 M74 54 C76 45 70 42 66 46" fill="none" stroke="#B8F04A" strokeLinecap="round" strokeWidth="3.5" />
        </svg>
      );
  }
}

export function VisualOptionTile({
  kind,
  value,
  label,
  selected,
  onSelect,
}: {
  kind: VisualKind;
  value: string;
  label: string;
  selected: boolean;
  onSelect: () => void;
}) {
  let art: ReactNode;
  if (kind === "soil") art = <SoilArt value={value} />;
  else if (kind === "season") art = <SeasonArt value={value} />;
  else if (kind === "rain") art = <RainArt value={value} />;
  else art = <WaterArt value={value} />;

  return (
    <button
      aria-pressed={selected}
      className={`wa-visual-tile ${selected ? "is-selected" : ""}`}
      data-testid={`wa-tile-${kind}-${value}`}
      onClick={onSelect}
      type="button"
    >
      <div className="wa-visual-tile-media">
        {art}
        {selected && (
          <span aria-hidden="true" className="wa-tile-check">
            ✓
          </span>
        )}
      </div>
      <span className="wa-visual-tile-label">{label}</span>
    </button>
  );
}
