import { CanvasTexture, RepeatWrapping, SRGBColorSpace } from "three";
import type { SoilType } from "../../api/types";
import { BASE_SOIL_PALETTES } from "./soilProfileUtils";

/** Deterministic PRNG so textures remain consistent per soil + horizon without flicker. */
function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export class SoilTextureCache {
  private readonly cache = new Map<string, CanvasTexture>();

  getHorizonTexture(
    soilType: SoilType,
    horizonIdx: number,
    overlayHex: string | null,
  ): CanvasTexture {
    const key = `${soilType}:${horizonIdx}:${overlayHex ?? "base"}`;
    const existing = this.cache.get(key);
    if (existing) return existing;

    const palette = BASE_SOIL_PALETTES[soilType] || BASE_SOIL_PALETTES.black;
    const baseColor = palette.layers[Math.min(horizonIdx, palette.layers.length - 1)];

    const canvas = document.createElement("canvas");
    canvas.width = 256;
    canvas.height = 256;
    const ctx = canvas.getContext("2d");

    if (ctx) {
      ctx.fillStyle = baseColor;
      ctx.fillRect(0, 0, 256, 256);

      // Tint softly when a live Moisture / Temperature overlay is toggled
      if (overlayHex) {
        ctx.fillStyle = overlayHex;
        ctx.globalAlpha = 0.44;
        ctx.fillRect(0, 0, 256, 256);
        ctx.globalAlpha = 1;
      }

      const rand = mulberry32(horizonIdx * 997 + soilType.charCodeAt(0) * 131);

      // Universal soil crumb & mineral grain
      const grainCount = soilType === "sandy" ? 420 : 210;
      for (let i = 0; i < grainCount; i += 1) {
        const gx = rand() * 256;
        const gy = rand() * 256;
        const r = soilType === "sandy" ? 0.8 + rand() * 2.1 : 1 + rand() * 2.4;
        ctx.fillStyle = i % 3 === 0 ? "rgba(27,18,48,0.22)" : palette.speckColor;
        ctx.globalAlpha = soilType === "sandy" ? 0.55 : 0.34;
        ctx.beginPath();
        ctx.arc(gx, gy, r, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;

      // Shrink-swell desiccation cracks for black cotton / Vertisol soil
      if (soilType === "black") {
        ctx.strokeStyle = palette.crackColor ?? "#14110f";
        ctx.lineWidth = horizonIdx === 0 ? 3.2 : 2.2;
        ctx.lineCap = "round";
        for (let c = 0; c < 9; c += 1) {
          let x = rand() * 256;
          let y = rand() * 140;
          ctx.beginPath();
          ctx.moveTo(x, y);
          for (let seg = 0; seg < 4; seg += 1) {
            x += (rand() - 0.5) * 44;
            y += 18 + rand() * 28;
            ctx.lineTo(x, y);
          }
          ctx.stroke();
        }
      }

      // Rounded iron-manganese pebbles & concretions for laterite soil
      if (soilType === "laterite") {
        const pebbleCount = horizonIdx === 0 ? 18 : 28;
        for (let p = 0; p < pebbleCount; p += 1) {
          const px = 12 + rand() * 232;
          const py = 12 + rand() * 232;
          const rx = 4 + rand() * 8;
          const ry = 3 + rand() * 5;
          ctx.fillStyle = p % 2 === 0 ? (palette.pebbleColor ?? "#c96f40") : "#4a2216";
          ctx.strokeStyle = "#1b1230";
          ctx.lineWidth = 1.6;
          ctx.beginPath();
          ctx.ellipse(px, py, rx, ry, rand() * Math.PI, 0, Math.PI * 2);
          ctx.fill();
          ctx.stroke();
        }
      }

      // Riverine horizontal stratification for alluvial / heavy clay soil
      if (soilType === "alluvial" || soilType === "clay") {
        ctx.strokeStyle = soilType === "clay" ? "rgba(27,18,48,0.22)" : "rgba(255,255,255,0.22)";
        ctx.lineWidth = 2;
        for (let lineY = 22; lineY < 245; lineY += 28) {
          ctx.beginPath();
          ctx.moveTo(0, lineY);
          ctx.bezierCurveTo(80, lineY - 5, 170, lineY + 5, 256, lineY);
          ctx.stroke();
        }
      }

      // Bold folk-print edge ink frame
      ctx.strokeStyle = "rgba(27, 18, 48, 0.45)";
      ctx.lineWidth = 6;
      ctx.strokeRect(3, 3, 250, 250);
    }

    const texture = new CanvasTexture(canvas);
    texture.colorSpace = SRGBColorSpace;
    texture.wrapS = RepeatWrapping;
    texture.wrapT = RepeatWrapping;
    texture.needsUpdate = true;
    this.cache.set(key, texture);
    return texture;
  }

  disposeAll(): void {
    for (const tex of this.cache.values()) {
      tex.dispose();
    }
    this.cache.clear();
  }
}
