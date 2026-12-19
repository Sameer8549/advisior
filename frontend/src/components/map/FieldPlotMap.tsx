import { useEffect, useRef } from "react";
import {
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  type GeoJSONSource,
  type MapMouseEvent,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { buildPolygonFromPoints, type LngLat } from "./plotPolygonStorage";

export const OPENFREEMAP_STYLE_URL = "https://tiles.openfreemap.org/styles/liberty";
const DEFAULT_CENTER: LngLat = [77.5946, 12.9716]; // Bengaluru fallback

export default function FieldPlotMap({
  points,
  onAddPoint,
  center = DEFAULT_CENTER,
  ariaLabel,
}: {
  points: LngLat[];
  onAddPoint: (pt: LngLat) => void;
  center?: LngLat;
  ariaLabel: string;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<Marker[]>([]);
  const onAddRef = useRef(onAddPoint);
  onAddRef.current = onAddPoint;

  useEffect(() => {
    const el = containerRef.current;
    if (!el || mapRef.current) return;

    const map = new MapLibreMap({
      container: el,
      style: OPENFREEMAP_STYLE_URL,
      center,
      zoom: 15,
      attributionControl: {
        compact: true,
        customAttribution: "© OpenStreetMap contributors · OpenFreeMap",
      },
    });
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");

    map.on("load", () => {
      map.addSource("plot-draft", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: "plot-draft-fill",
        type: "fill",
        source: "plot-draft",
        paint: { "fill-color": "#b8f04a", "fill-opacity": 0.35 },
      });
      map.addLayer({
        id: "plot-draft-line",
        type: "line",
        source: "plot-draft",
        paint: { "line-color": "#1b1230", "line-width": 3 },
      });
    });

    map.on("click", (ev: MapMouseEvent) => {
      onAddRef.current([
        Math.round(ev.lngLat.lng * 100_000) / 100_000,
        Math.round(ev.lngLat.lat * 100_000) / 100_000,
      ]);
    });

    mapRef.current = map;
    return () => {
      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];
      map.remove();
      mapRef.current = null;
    };
  }, [center]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    markersRef.current.forEach((m) => m.remove());
    markersRef.current = points.map((pt) =>
      new Marker({ color: "#c21555" }).setLngLat(pt).addTo(map),
    );

    const updateSource = () => {
      const source = map.getSource("plot-draft") as GeoJSONSource | undefined;
      if (!source) return;
      const poly = buildPolygonFromPoints(points);
      if (poly) {
        source.setData({ type: "Feature", properties: {}, geometry: poly });
      } else if (points.length >= 2) {
        source.setData({
          type: "Feature",
          properties: {},
          geometry: { type: "LineString", coordinates: points },
        });
      } else {
        source.setData({ type: "FeatureCollection", features: [] });
      }
    };

    if (map.isStyleLoaded()) {
      updateSource();
    } else {
      map.once("load", updateSource);
    }
  }, [points]);

  return (
    <div
      aria-label={ariaLabel}
      className="plot-map-canvas"
      data-tile-source="openfreemap"
      ref={containerRef}
      role="application"
    />
  );
}
