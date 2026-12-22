import type {
  InsightsResponse,
  SoilTest,
  WeatherResponse,
} from "../api/types";
import { I18N_COPY, type Locale } from "../i18n";
import type { Answers, FieldLocation, UiCropResult } from "./advisor";
import { localizeOptionValue } from "./whyAnalysis";

export const DEFAULT_PUBLIC_APP_URL = "https://advisior.pages.dev";

export type DynamicShareInput = {
  locale: Locale;
  crop: UiCropResult;
  answers: Answers;
  location?: FieldLocation | null;
  weatherData?: WeatherResponse | null;
  insightsData?: InsightsResponse | null;
  soilTest?: SoilTest | null;
};

export type DynamicShareData = {
  appUrl: string;
  appHost: string;
  cropId: string;
  cropDisplay: string;
  cropEnglish: string;
  fitLabel: string;
  scoreOutOf5: number;
  tone: string;
  fieldChips: string[];
  locationLabel: string;
  metrics: Array<{ label: string; value: string }>;
  liveHighlights: Array<{ label: string; value: string }>;
  reasons: string[];
  disclaimer: string;
  message: string;
};

export function resolvePublicAppUrl(): string {
  if (typeof window !== "undefined") {
    const origin = window.location.origin;
    if (origin && origin.startsWith("https://")) {
      return origin;
    }
  }
  return DEFAULT_PUBLIC_APP_URL;
}

export function buildShareAppUrl(
  crop: Pick<UiCropResult, "name">,
  locale: Locale,
  baseOrigin?: string,
): string {
  const base = (baseOrigin || resolvePublicAppUrl()).replace(/\/+$/, "");
  const slug = crop.name.trim().toLowerCase().replace(/[^a-z0-9_-]/g, "");
  const qs = new URLSearchParams({ lang: locale });
  if (slug) qs.set("crop", slug);
  return `${base}/?${qs.toString()}`;
}

function formatInr(amount: number): string {
  return `₹${Math.round(amount).toLocaleString("en-IN")}`;
}

export function buildDynamicShareData({
  locale,
  crop,
  answers,
  location,
  weatherData,
  insightsData,
  soilTest,
}: DynamicShareInput): DynamicShareData {
  const t = I18N_COPY[locale];
  const sc = t.shareCard;
  const appUrl = buildShareAppUrl(crop, locale);
  let appHost = "advisior.pages.dev";
  try {
    appHost = new URL(appUrl).host;
  } catch {
    appHost = "advisior.pages.dev";
  }

  const cropId = crop.name.trim().toLowerCase();
  const cropDisplay = crop.local[locale] || crop.name;
  const scoreOutOf5 = Math.max(1, Math.min(5, Math.round(crop.score || 4)));

  const fieldChips = [
    localizeOptionValue("soil", answers.soil || "black", locale),
    localizeOptionValue("season", answers.season || "kharif", locale),
    localizeOptionValue("rain", answers.rain || "medium", locale),
    localizeOptionValue("water", answers.water || "rainfed", locale),
  ].filter(Boolean);

  const locationLabel = [location?.district, location?.state]
    .map((s) => (s || "").trim())
    .filter(Boolean)
    .join(", ");

  const metrics: Array<{ label: string; value: string }> = [];
  if (crop.duration) metrics.push({ label: sc.durationLabel, value: crop.duration });
  if (crop.water) metrics.push({ label: sc.waterLabel, value: crop.water });
  if (crop.risk) metrics.push({ label: sc.riskLabel, value: crop.risk });

  const liveHighlights: Array<{ label: string; value: string }> = [];
  const mandi = insightsData?.price?.latest_mandi;
  if (mandi?.status === "ok" && typeof mandi.modal_price === "number" && mandi.modal_price > 0) {
    const unit = mandi.unit || "qtl";
    const where = mandi.market ? ` (${mandi.market})` : "";
    liveHighlights.push({
      label: sc.mandiLabel,
      value: `${formatInr(mandi.modal_price)}/${unit}${where}`,
    });
  } else {
    const mspPoints = insightsData?.price?.msp_history || [];
    const latestMsp = mspPoints.length > 0 ? mspPoints[mspPoints.length - 1] : null;
    if (latestMsp && typeof latestMsp.price === "number" && latestMsp.price > 0) {
      const unit = latestMsp.unit || "qtl";
      liveHighlights.push({
        label: sc.mspLabel,
        value: `${formatInr(latestMsp.price)}/${unit} (${latestMsp.year})`,
      });
    }
  }

  const today = weatherData?.daily?.[0];
  if (today && typeof today.temp_max_c === "number") {
    const rainPart =
      typeof today.precipitation_sum_mm === "number"
        ? ` · ${Math.round(today.precipitation_sum_mm)} mm`
        : "";
    liveHighlights.push({
      label: sc.weatherLabel,
      value: `${Math.round(today.temp_max_c)}°C${rainPart}`,
    });
  }

  if (soilTest && typeof soilTest.ph === "number") {
    const npk =
      typeof soilTest.n === "number" &&
      typeof soilTest.p === "number" &&
      typeof soilTest.k === "number"
        ? ` · NPK ${Math.round(soilTest.n)}/${Math.round(soilTest.p)}/${Math.round(soilTest.k)}`
        : "";
    liveHighlights.push({
      label: sc.soilTestLabel,
      value: `pH ${soilTest.ph.toFixed(1)}${npk}`,
    });
  }

  const reasons = (crop.why?.length ? crop.why : crop.reason ? [crop.reason] : [])
    .map((line) => line.trim())
    .filter(Boolean)
    .slice(0, 2);

  const lines: string[] = [];
  lines.push(
    `🌱 ${t.appTitle}: ${cropDisplay} (${crop.fit} · ${scoreOutOf5}/5)`,
  );
  if (locationLabel) lines.push(`📍 ${locationLabel}`);
  lines.push(`• ${fieldChips.join(" · ")}`);
  if (metrics.length > 0) {
    lines.push(`• ${metrics.map((m) => `${m.label}: ${m.value}`).join(" | ")}`);
  }
  for (const h of liveHighlights) {
    lines.push(`• ${h.label}: ${h.value}`);
  }
  if (reasons.length > 0) {
    lines.push(`✓ ${reasons[0]}`);
  }
  lines.push(`${sc.estimateNote}`);
  lines.push(`${sc.openAppLabel}: ${appUrl}`);

  return {
    appUrl,
    appHost,
    cropId,
    cropDisplay,
    cropEnglish: crop.name,
    fitLabel: crop.fit,
    scoreOutOf5,
    tone: crop.tone || "crop-jowar",
    fieldChips,
    locationLabel,
    metrics,
    liveHighlights,
    reasons,
    disclaimer: sc.estimateNote,
    message: lines.join("\n"),
  };
}

const TONE_PALETTE: Record<string, { bg: string; accent: string; darkText: boolean }> = {
  "crop-jowar": { bg: "#c21555", accent: "#ffb000", darkText: false },
  "crop-tur": { bg: "#ffb000", accent: "#1b1230", darkText: true },
  "crop-rice": { bg: "#0b7a43", accent: "#b8f04a", darkText: false },
  "crop-ragi": { bg: "#3a2fd8", accent: "#b8f04a", darkText: false },
  "crop-cotton": { bg: "#19c7d9", accent: "#1b1230", darkText: true },
  "crop-maize": { bg: "#ffb000", accent: "#0b7a43", darkText: true },
  "crop-groundnut": { bg: "#c9773a", accent: "#ffffff", darkText: false },
  "crop-sugarcane": { bg: "#0b7a43", accent: "#19c7d9", darkText: false },
};

function drawRoundRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  const rad = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.arcTo(x + w, y, x + w, y + h, rad);
  ctx.arcTo(x + w, y + h, x, y + h, rad);
  ctx.arcTo(x, y + h, x, y, rad);
  ctx.arcTo(x, y, x + w, y, rad);
  ctx.closePath();
}

function wrapLines(
  ctx: CanvasRenderingContext2D,
  text: string,
  maxWidth: number,
  maxLines: number,
): string[] {
  const words = text.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let current = "";
  for (const word of words) {
    const candidate = current ? `${current} ${word}` : word;
    if (ctx.measureText(candidate).width <= maxWidth) {
      current = candidate;
    } else {
      if (current) lines.push(current);
      current = word;
      if (lines.length === maxLines - 1) break;
    }
  }
  if (current && lines.length < maxLines) {
    let tail = current;
    while (tail.length > 3 && ctx.measureText(tail).width > maxWidth) {
      tail = `${tail.slice(0, -2)}…`;
    }
    lines.push(tail);
  }
  return lines;
}

async function svgToImage(svgEl: SVGSVGElement | null | undefined): Promise<HTMLImageElement | null> {
  if (!svgEl || typeof XMLSerializer === "undefined" || typeof Image === "undefined") {
    return null;
  }
  try {
    const clone = svgEl.cloneNode(true) as SVGSVGElement;
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    if (!clone.getAttribute("width")) clone.setAttribute("width", "320");
    if (!clone.getAttribute("height")) clone.setAttribute("height", "320");
    const serialized = new XMLSerializer().serializeToString(clone);
    const dataUrl = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(serialized)}`;
    return await new Promise<HTMLImageElement | null>((resolve) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = dataUrl;
    });
  } catch {
    return null;
  }
}

export async function renderShareCardToBlob(
  data: DynamicShareData,
  appTitle: string,
  bestLabel: string,
  whyTitle: string,
  openAppLabel: string,
  plantSvgEl?: SVGSVGElement | null,
): Promise<{ blob: Blob; dataUrl: string } | null> {
  if (typeof document === "undefined") return null;
  const canvas = document.createElement("canvas");
  canvas.width = 1080;
  canvas.height = 1350;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;

  const fontStack =
    '"Anek Latin", "Anek Kannada", "Anek Devanagari", "Anek Telugu", "Anek Tamil", system-ui, sans-serif';
  const palette = TONE_PALETTE[data.tone] || TONE_PALETTE["crop-jowar"];
  const ink = "#1b1230";
  const mist = "#f6f4ff";
  const white = "#ffffff";
  const lime = "#b8f04a";

  // Background frame
  ctx.fillStyle = mist;
  ctx.fillRect(0, 0, 1080, 1350);

  // Outer poster card with hard shadow
  ctx.fillStyle = ink;
  drawRoundRect(ctx, 52, 52, 988, 1258, 44);
  ctx.fill();

  ctx.fillStyle = white;
  drawRoundRect(ctx, 40, 40, 988, 1258, 44);
  ctx.fill();
  ctx.lineWidth = 6;
  ctx.strokeStyle = ink;
  ctx.stroke();

  // Clip inner card
  ctx.save();
  drawRoundRect(ctx, 40, 40, 988, 1258, 44);
  ctx.clip();

  // Colored Hero Band (top 470px)
  ctx.fillStyle = palette.bg;
  ctx.fillRect(40, 40, 988, 470);

  // Decorative subtle circles on hero
  ctx.fillStyle = "rgba(255,255,255,0.12)";
  ctx.beginPath();
  ctx.arc(870, 160, 220, 0, Math.PI * 2);
  ctx.fill();
  ctx.beginPath();
  ctx.arc(840, 320, 155, 0, Math.PI * 2);
  ctx.fill();

  // Hero text color
  const heroInk = palette.darkText ? ink : white;

  // Brand pill top-left
  ctx.fillStyle = white;
  drawRoundRect(ctx, 88, 86, 300, 56, 28);
  ctx.fill();
  ctx.lineWidth = 4;
  ctx.strokeStyle = ink;
  ctx.stroke();
  ctx.fillStyle = ink;
  ctx.font = `800 28px ${fontStack}`;
  ctx.fillText(`🌱 ${appTitle}`, 114, 124);

  // Fit score pill below brand
  ctx.fillStyle = lime;
  drawRoundRect(ctx, 88, 176, 236, 48, 24);
  ctx.fill();
  ctx.lineWidth = 4;
  ctx.strokeStyle = ink;
  ctx.stroke();
  ctx.fillStyle = ink;
  ctx.font = `800 24px ${fontStack}`;
  ctx.fillText(`${bestLabel} · ${data.scoreOutOf5}/5`, 110, 209);

  // Crop Display Name
  ctx.fillStyle = heroInk;
  ctx.font = `900 88px ${fontStack}`;
  const titleLines = wrapLines(ctx, data.cropDisplay, 560, 2);
  let ty = 312;
  for (const line of titleLines) {
    ctx.fillText(line, 88, ty);
    ty += 92;
  }

  // Fit label + optional location
  ctx.fillStyle = heroInk;
  ctx.font = `700 34px ${fontStack}`;
  ctx.fillText(data.fitLabel, 88, Math.min(ty + 6, 456));
  if (data.locationLabel) {
    ctx.font = `600 24px ${fontStack}`;
    ctx.fillText(`📍 ${data.locationLabel}`, 88, 486);
  }

  // Plant SVG medallion on right
  ctx.fillStyle = white;
  ctx.beginPath();
  ctx.arc(835, 290, 146, 0, Math.PI * 2);
  ctx.fill();
  ctx.lineWidth = 6;
  ctx.strokeStyle = ink;
  ctx.stroke();
  const plantImg = await svgToImage(plantSvgEl);
  if (plantImg) {
    ctx.save();
    ctx.beginPath();
    ctx.arc(835, 290, 138, 0, Math.PI * 2);
    ctx.clip();
    ctx.drawImage(plantImg, 705, 160, 260, 260);
    ctx.restore();
  } else {
    ctx.fillStyle = ink;
    ctx.font = `800 110px ${fontStack}`;
    ctx.textAlign = "center";
    ctx.fillText("🌾", 835, 330);
    ctx.textAlign = "left";
  }

  // Divider line under hero
  ctx.fillStyle = ink;
  ctx.fillRect(40, 506, 988, 6);

  // Field pills row (soil, season, rain, water)
  let cy = 548;
  let cx = 88;
  ctx.font = `700 24px ${fontStack}`;
  for (const chip of data.fieldChips) {
    const padX = 24;
    const textW = ctx.measureText(chip).width;
    const pillW = Math.min(400, textW + padX * 2);
    if (cx + pillW > 980) {
      cx = 88;
      cy += 64;
    }
    ctx.fillStyle = mist;
    drawRoundRect(ctx, cx, cy, pillW, 48, 24);
    ctx.fill();
    ctx.lineWidth = 3;
    ctx.strokeStyle = ink;
    ctx.stroke();
    ctx.fillStyle = ink;
    ctx.fillText(chip, cx + padX, cy + 32);
    cx += pillW + 14;
  }
  cy += 84;

  // 3-tile dynamic metrics bar
  if (data.metrics.length > 0) {
    const cols = Math.min(3, data.metrics.length);
    const gap = 18;
    const boxW = (892 - gap * (cols - 1)) / cols;
    for (let i = 0; i < cols; i++) {
      const m = data.metrics[i];
      const bx = 88 + i * (boxW + gap);
      ctx.fillStyle = i === 0 ? "#fff8d6" : i === 1 ? "#e6faff" : "#f3f0ff";
      drawRoundRect(ctx, bx, cy, boxW, 118, 22);
      ctx.fill();
      ctx.lineWidth = 4;
      ctx.strokeStyle = ink;
      ctx.stroke();

      ctx.fillStyle = "#554b63";
      ctx.font = `700 20px ${fontStack}`;
      ctx.fillText(m.label.toUpperCase(), bx + 20, cy + 38);

      ctx.fillStyle = ink;
      ctx.font = `800 30px ${fontStack}`;
      const valLines = wrapLines(ctx, m.value, boxW - 40, 1);
      ctx.fillText(valLines[0] || m.value, bx + 20, cy + 84);
    }
    cy += 150;
  }

  // Live Highlights Strip (Mandi/MSP, Weather, Soil Test)
  if (data.liveHighlights.length > 0) {
    ctx.fillStyle = "#effce8";
    const rowH = 56;
    const stripH = 28 + data.liveHighlights.length * rowH;
    drawRoundRect(ctx, 88, cy, 892, stripH, 22);
    ctx.fill();
    ctx.lineWidth = 4;
    ctx.strokeStyle = ink;
    ctx.stroke();

    let hy = cy + 48;
    for (const item of data.liveHighlights.slice(0, 3)) {
      ctx.fillStyle = "#0b7a43";
      ctx.font = `800 23px ${fontStack}`;
      ctx.fillText(`${item.label}:`, 116, hy);
      const lw = ctx.measureText(`${item.label}: `).width;
      ctx.fillStyle = ink;
      ctx.font = `700 24px ${fontStack}`;
      const vLines = wrapLines(ctx, item.value, 840 - lw, 1);
      ctx.fillText(vLines[0] || item.value, 116 + lw, hy);
      hy += rowH;
    }
    cy += stripH + 28;
  }

  // Why this crop section
  if (data.reasons.length > 0 && cy < 1040) {
    ctx.fillStyle = ink;
    ctx.font = `800 26px ${fontStack}`;
    ctx.fillText(whyTitle, 88, cy + 20);
    cy += 52;
    ctx.font = `600 25px ${fontStack}`;
    for (const r of data.reasons) {
      if (cy > 1090) break;
      const lines = wrapLines(ctx, `✓  ${r}`, 880, 2);
      for (const ln of lines) {
        ctx.fillStyle = ink;
        ctx.fillText(ln, 92, cy);
        cy += 34;
      }
      cy += 8;
    }
  }

  // Dark Footer Bar with prominent App Link & disclaimer
  ctx.fillStyle = ink;
  ctx.fillRect(40, 1138, 988, 160);

  ctx.fillStyle = lime;
  ctx.font = `800 28px ${fontStack}`;
  ctx.fillText(`${openAppLabel} → ${data.appHost}`, 88, 1196);

  ctx.fillStyle = "#d8d2e3";
  ctx.font = `500 22px ${fontStack}`;
  const noteLines = wrapLines(ctx, data.disclaimer, 880, 2);
  let ny = 1236;
  for (const ln of noteLines) {
    ctx.fillText(ln, 88, ny);
    ny += 28;
  }

  ctx.restore();

  const dataUrl = canvas.toDataURL("image/png");
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
  if (!blob) return null;
  return { blob, dataUrl };
}
