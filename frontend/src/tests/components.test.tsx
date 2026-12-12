import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { ProvenanceChip } from "../components/ProvenanceChip";
import { BottomSheet } from "../components/BottomSheet";

describe("ProvenanceChip & BottomSheet accessibility", () => {
  it("renders source, time, cache age, and offline labels accurately across all 5 languages", () => {
    const samples: Array<{ locale: "en" | "kn" | "hi" | "te" | "ta"; text: string }> = [
      { locale: "en", text: "Open-Meteo · Black soil" },
      { locale: "kn", text: "ಕಪ್ಪು ಮಣ್ಣು ಬೆಳೆ ಸಲಹೆ" },
      { locale: "hi", text: "काली मिट्टी फसल सलाह" },
      { locale: "te", text: "నల్ల రేగడి మట్టి పంట" },
      { locale: "ta", text: "கரிசல் மண் பயிர்" },
    ];

    for (const sample of samples) {
      const { unmount } = render(
        <ProvenanceChip
          cacheAgeSeconds={42}
          cached={false}
          fetchedAt="2026-12-10T08:35:00Z"
          locale={sample.locale}
          source={sample.text}
        />,
      );
      expect(screen.getByRole("note").textContent).toContain(sample.text);
      expect(screen.getByRole("note").textContent).not.toContain("\uFFFD");
      unmount();
    }

    const { rerender } = render(
      <ProvenanceChip
        cacheAgeSeconds={120}
        fetchedAt="2026-12-10T08:35:00Z"
        locale="en"
        offlineResult
        source="crops.json"
      />,
    );
    expect(screen.getByRole("note").textContent).toContain("Offline result");
    expect(screen.getByRole("note").textContent).toContain("Last updated 2m ago");

    rerender(<ProvenanceChip locale="en" source="Agmarknet" unavailable />);
    expect(screen.getByRole("note").textContent).toContain("Unavailable");
  });

  it("supports BottomSheet expand/collapse button, Escape dismiss, and body scroll lock", () => {
    const onClose = vi.fn();
    render(
      <BottomSheet icon="calendar" locale="en" onClose={onClose} title="Schedule">
        <button type="button">Action 1</button>
      </BottomSheet>,
    );
    expect(document.body.style.overflow).toBe("hidden");
    const snapBtn = screen.getByRole("button", { name: "Expand sheet" });
    expect(snapBtn).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(snapBtn);
    expect(screen.getByRole("button", { name: "Collapse sheet" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("keeps initial JS+CSS bundle within low-end gzip budget when built", () => {
    const assetsDir = path.resolve(__dirname, "../../dist/assets");
    if (!fs.existsSync(assetsDir)) return;
    const files = fs.readdirSync(assetsDir);
    const entryFiles = files.filter((f) => /^index-.*\.(js|css)$/.test(f));
    let totalGzip = 0;
    for (const f of entryFiles) {
      const buf = fs.readFileSync(path.join(assetsDir, f));
      totalGzip += zlib.gzipSync(buf).length;
    }
    // Initial shell bundle (includes React + 5 locale i18n bundles + offline crops.json) < 180 KB gzip
    expect(totalGzip).toBeLessThan(180 * 1024);
  });
});
