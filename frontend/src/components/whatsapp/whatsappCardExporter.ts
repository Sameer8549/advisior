import type { UiCropResult } from "../../engine/advisor";

const TONE_HEX: Record<string, { bg: string; fg: string; accent: string }> = {
  "crop-jowar": { bg: "#C21555", fg: "#FFFFFF", accent: "#B8F04A" },
  "crop-cotton": { bg: "#19C7D9", fg: "#1B1230", accent: "#FFB000" },
  "crop-rice": { bg: "#0B7A43", fg: "#FFFFFF", accent: "#B8F04A" },
  "crop-maize": { bg: "#B8F04A", fg: "#1B1230", accent: "#C21555" },
  "crop-ragi": { bg: "#A4442B", fg: "#FFFFFF", accent: "#FFB000" },
  "crop-tur": { bg: "#FFB000", fg: "#1B1230", accent: "#1B1230" },
  "crop-groundnut": { bg: "#C9773A", fg: "#1B1230", accent: "#FFFFFF" },
  "crop-sugarcane": { bg: "#3A2FD8", fg: "#FFFFFF", accent: "#B8F04A" },
};

function wrapCanvasText(
  ctx: CanvasRenderingContext2D,
  text: string,
  maxWidth: number,
): string[] {
  const words = text.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let line = "";
  for (const word of words) {
    const test = line ? `${line} ${word}` : word;
    if (ctx.measureText(test).width > maxWidth && line) {
      lines.push(line);
      line = word;
    } else {
      line = test;
    }
  }
  if (line) lines.push(line);
  return lines.slice(0, 3);
}

/** Render a crisp 1080x1080 folk-print crop advisory PNG card client-side (zero backend deps). */
export async function renderWhatsAppCropCardPng(params: {
  crop: UiCropResult;
  displayName: string;
  secondaryName: string | null;
  answersLine: string;
  weatherLine: string | null;
  stageLabel: string;
  footerLine: string;
}): Promise<Blob | null> {
  if (typeof document === "undefined") return null;
  const canvas = document.createElement("canvas");
  canvas.width = 1080;
  canvas.height = 1080;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;

  const palette = TONE_HEX[params.crop.tone] ?? { bg: "#3A2FD8", fg: "#FFFFFF", accent: "#B8F04A" };

  // Background
  ctx.fillStyle = "#F6F4FF";
  ctx.fillRect(0, 0, 1080, 1080);

  // Outer folk-print card with hard offset shadow
  ctx.fillStyle = "#1B1230";
  ctx.fillRect(72, 72, 956, 956);
  ctx.fillStyle = palette.bg;
  ctx.fillRect(54, 54, 956, 956);
  ctx.strokeStyle = "#1B1230";
  ctx.lineWidth = 10;
  ctx.strokeRect(54, 54, 956, 956);

  // Brand pill
  ctx.fillStyle = "#1B1230";
  ctx.fillRect(102, 102, 340, 62);
  ctx.fillStyle = "#B8F04A";
  ctx.font = "800 30px sans-serif";
  ctx.fillText("ADVISIOR · WHATSAPP", 124, 144);

  // Fit score badge
  ctx.fillStyle = palette.accent;
  ctx.fillRect(740, 102, 222, 62);
  ctx.strokeStyle = "#1B1230";
  ctx.lineWidth = 5;
  ctx.strokeRect(740, 102, 222, 62);
  ctx.fillStyle = "#1B1230";
  ctx.font = "800 30px sans-serif";
  ctx.fillText(`${params.crop.score}/5 FIT`, 782, 144);

  // Crop title
  ctx.fillStyle = palette.fg;
  ctx.font = "800 104px sans-serif";
  ctx.fillText(params.displayName, 102, 310, 860);
  if (params.secondaryName) {
    ctx.font = "700 44px sans-serif";
    ctx.globalAlpha = 0.88;
    ctx.fillText(params.secondaryName, 102, 372, 860);
    ctx.globalAlpha = 1;
  }

  // Fit label + stage pill
  ctx.fillStyle = "#FFFFFF";
  ctx.fillRect(102, 412, 860, 104);
  ctx.strokeStyle = "#1B1230";
  ctx.lineWidth = 6;
  ctx.strokeRect(102, 412, 860, 104);
  ctx.fillStyle = "#1B1230";
  ctx.font = "800 44px sans-serif";
  ctx.fillText(params.crop.fit, 134, 478, 520);
  ctx.font = "700 28px sans-serif";
  ctx.fillText(params.stageLabel, 660, 474, 280);

  // Stats strip
  const stats = [
    ["WATER", params.crop.water],
    ["DURATION", params.crop.duration],
    ["RISK", params.crop.risk],
  ];
  stats.forEach(([k, v], i) => {
    const x = 102 + i * 294;
    ctx.fillStyle = "#1B1230";
    ctx.fillRect(x + 6, 560 + 6, 272, 136);
    ctx.fillStyle = "#F6F4FF";
    ctx.fillRect(x, 560, 272, 136);
    ctx.strokeStyle = "#1B1230";
    ctx.lineWidth = 5;
    ctx.strokeRect(x, 560, 272, 136);
    ctx.fillStyle = "#554B63";
    ctx.font = "700 24px sans-serif";
    ctx.fillText(k, x + 22, 608);
    ctx.fillStyle = "#1B1230";
    ctx.font = "800 34px sans-serif";
    ctx.fillText(v, x + 22, 660, 228);
  });

  // Reason box
  ctx.fillStyle = "#FFFFFF";
  ctx.fillRect(102, 740, 860, 146);
  ctx.strokeStyle = "#1B1230";
  ctx.lineWidth = 5;
  ctx.strokeRect(102, 740, 860, 146);
  ctx.fillStyle = "#1B1230";
  ctx.font = "600 30px sans-serif";
  const reasonText = params.crop.why[0] || params.crop.reason;
  const wrapped = wrapCanvasText(ctx, reasonText, 804);
  wrapped.forEach((ln, idx) => {
    ctx.fillText(ln, 130, 796 + idx * 38);
  });

  // Field summary & footer
  ctx.fillStyle = palette.fg;
  ctx.font = "700 26px sans-serif";
  ctx.fillText(params.answersLine, 102, 926, 860);
  if (params.weatherLine) {
    ctx.font = "600 24px sans-serif";
    ctx.fillText(params.weatherLine, 102, 960, 860);
  }
  ctx.font = "700 24px sans-serif";
  ctx.fillText(params.footerLine, 102, 994, 860);

  return await new Promise<Blob | null>((resolve) => {
    canvas.toBlob((blob) => resolve(blob), "image/png");
  });
}
