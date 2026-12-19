import { useEffect, useImperativeHandle, useMemo, useRef, forwardRef } from "react";
import {
  AmbientLight,
  BoxGeometry,
  CanvasTexture,
  CatmullRomCurve3,
  DirectionalLight,
  Group,
  Mesh,
  MeshStandardMaterial,
  PerspectiveCamera,
  PlaneGeometry,
  Raycaster,
  SRGBColorSpace,
  Scene,
  SphereGeometry,
  TubeGeometry,
  Vector2,
  Vector3,
  WebGLRenderer,
} from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import type { SoilProfileBlock, SoilType } from "../../api/types";
import type { CropId } from "../plants/types";
import { SoilTextureCache } from "./proceduralTextures";
import {
  type HorizonRowVM,
  type OverlayMode,
  moistureToColorHex,
  temperatureToColorHex,
} from "./soilProfileUtils";

export type CrossSectionCameraHandle = {
  rotateBy: (deltaAzimuthRad: number) => void;
  tiltBy: (deltaPolarRad: number) => void;
  zoomBy: (scale: number) => void;
  resetView: () => void;
};

type Props = {
  cropId: CropId;
  soilType: SoilType;
  profile: SoilProfileBlock | null;
  rows: HorizonRowVM[];
  totalDepthCm: number;
  selectedLayerIdx: number;
  overlay: OverlayMode;
  showRoots: boolean;
  measuredTopsoil: boolean;
  ariaLabel: string;
  onSelectLayer: (idx: number) => void;
  onWebglError: () => void;
};

const BLOCK_WIDTH = 2.4;
const BLOCK_DEPTH = 1.9;
const COLUMN_HEIGHT = 2.2;
const TOP_SURFACE_Y = 0.85;

function createAboveGroundPlantTexture(cropId: CropId, soilType: SoilType): CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.clearRect(0, 0, 256, 256);
    // Folk-print botanical silhouette synced to crop family above the topsoil horizon
    ctx.strokeStyle = "#1b1230";
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.lineWidth = 10;

    // Ground collar
    ctx.beginPath();
    ctx.moveTo(86, 240);
    ctx.lineTo(170, 240);
    ctx.stroke();

    // Central stem(s)
    ctx.strokeStyle = cropId === "cotton" || cropId === "tur" ? "#c9773a" : "#0b7a43";
    ctx.lineWidth = cropId === "sugarcane" ? 14 : 10;
    ctx.beginPath();
    ctx.moveTo(128, 240);
    ctx.lineTo(128, 72);
    ctx.stroke();

    // Folk-print leaves
    ctx.fillStyle = "#b8f04a";
    ctx.strokeStyle = "#1b1230";
    ctx.lineWidth = 6;
    const leaves =
      cropId === "rice" || cropId === "ragi" || cropId === "sugarcane"
        ? [
            [128, 185, 62, 130],
            [128, 165, 198, 112],
            [128, 128, 56, 78],
          ]
        : [
            [128, 185, 58, 152],
            [128, 160, 198, 128],
            [128, 122, 68, 92],
          ];
    for (const [sx, sy, ex, ey] of leaves) {
      ctx.beginPath();
      ctx.moveTo(sx, sy);
      ctx.quadraticCurveTo((sx + ex) / 2, ey - 18, ex, ey);
      ctx.quadraticCurveTo((sx + ex) / 2, sy + 6, sx, sy);
      ctx.fill();
      ctx.stroke();
    }

    // Crop reproductive signature
    if (cropId === "cotton") {
      ctx.fillStyle = "#ffffff";
      for (const [bx, by] of [
        [128, 58],
        [92, 102],
        [164, 96],
      ]) {
        ctx.beginPath();
        ctx.arc(bx, by, 18, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }
    } else if (cropId === "jowar" || cropId === "rice" || cropId === "ragi") {
      ctx.fillStyle = "#ffb000";
      ctx.beginPath();
      ctx.ellipse(128, 54, cropId === "jowar" ? 20 : 14, 28, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    } else {
      ctx.fillStyle = cropId === "maize" ? "#ffb000" : "#c9773a";
      ctx.beginPath();
      ctx.arc(146, 128, 14, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
    void soilType;
  }
  const tex = new CanvasTexture(canvas);
  tex.colorSpace = SRGBColorSpace;
  tex.userData = { disposable: true };
  tex.needsUpdate = true;
  return tex;
}

function buildRootTubesGroup(
  cropId: CropId,
  rootDepthNormalized: number,
  highlighted: boolean,
): Group {
  const group = new Group();
  const depthY = Math.max(
    0.35,
    Math.min(COLUMN_HEIGHT - 0.12, rootDepthNormalized * COLUMN_HEIGHT),
  );
  const rootColor = highlighted ? "#fff5d6" : "#d9c4a1";
  const rootMat = new MeshStandardMaterial({
    color: rootColor,
    roughness: 0.7,
    emissive: highlighted ? "#ffb000" : "#000000",
    emissiveIntensity: highlighted ? 0.25 : 0,
  });

  const isFibrous =
    cropId === "rice" ||
    cropId === "maize" ||
    cropId === "ragi" ||
    cropId === "jowar" ||
    cropId === "sugarcane";

  const frontZ = BLOCK_DEPTH / 2 + 0.03;

  if (isFibrous) {
    const spreads = [-0.62, -0.32, 0, 0.32, 0.62];
    for (const sx of spreads) {
      const curve = new CatmullRomCurve3([
        new Vector3(0, TOP_SURFACE_Y - 0.02, frontZ),
        new Vector3(sx * 0.55, TOP_SURFACE_Y - depthY * 0.45, frontZ + 0.01),
        new Vector3(sx, TOP_SURFACE_Y - depthY * (sx === 0 ? 1 : 0.85), frontZ),
      ]);
      const geo = new TubeGeometry(curve, 14, sx === 0 ? 0.028 : 0.02, 8, false);
      group.add(new Mesh(geo, rootMat));
    }
  } else {
    // Taproot system (Tur, Cotton, Groundnut)
    const tapCurve = new CatmullRomCurve3([
      new Vector3(0, TOP_SURFACE_Y - 0.02, frontZ),
      new Vector3(0.04, TOP_SURFACE_Y - depthY * 0.5, frontZ + 0.01),
      new Vector3(-0.02, TOP_SURFACE_Y - depthY, frontZ),
    ]);
    group.add(new Mesh(new TubeGeometry(tapCurve, 16, 0.034, 8, false), rootMat));

    for (const [lx, ratio] of [
      [-0.48, 0.34],
      [0.48, 0.45],
      [-0.36, 0.68],
      [0.36, 0.78],
    ]) {
      const lat = new CatmullRomCurve3([
        new Vector3(0, TOP_SURFACE_Y - depthY * ratio * 0.65, frontZ),
        new Vector3(lx, TOP_SURFACE_Y - depthY * ratio, frontZ),
      ]);
      group.add(new Mesh(new TubeGeometry(lat, 8, 0.018, 6, false), rootMat));
    }

    // Groundnut underground pegs & pods
    if (cropId === "groundnut") {
      const podMat = new MeshStandardMaterial({ color: "#c9773a", roughness: 0.65 });
      for (const px of [-0.38, 0.38]) {
        const peg = new CatmullRomCurve3([
          new Vector3(px * 0.5, TOP_SURFACE_Y + 0.05, frontZ),
          new Vector3(px, TOP_SURFACE_Y - 0.28, frontZ),
        ]);
        group.add(new Mesh(new TubeGeometry(peg, 8, 0.016, 6, false), podMat));
        const podMesh = new Mesh(new SphereGeometry(0.068, 12, 10), podMat);
        podMesh.scale.set(1.5, 0.85, 0.85);
        podMesh.position.set(px, TOP_SURFACE_Y - 0.31, frontZ + 0.02);
        group.add(podMesh);
      }
    }

    // Tur rhizobial nodules
    if (cropId === "tur") {
      const nodMat = new MeshStandardMaterial({ color: "#ffb000", roughness: 0.5 });
      for (const [nx, ny] of [
        [-0.25, TOP_SURFACE_Y - depthY * 0.35],
        [0.28, TOP_SURFACE_Y - depthY * 0.5],
      ]) {
        const nod = new Mesh(new SphereGeometry(0.042, 10, 8), nodMat);
        nod.position.set(nx, ny, frontZ + 0.02);
        group.add(nod);
      }
    }
  }

  return group;
}

export const FieldCrossSection3D = forwardRef<CrossSectionCameraHandle, Props>(
  function FieldCrossSection3D(
    {
      cropId,
      soilType,
      profile,
      rows,
      totalDepthCm,
      selectedLayerIdx,
      overlay,
      showRoots,
      measuredTopsoil,
      ariaLabel,
      onSelectLayer,
      onWebglError,
    },
    ref,
  ) {
    const mountRef = useRef<HTMLDivElement | null>(null);
    const canvasRef = useRef<HTMLCanvasElement | null>(null);
    const controlsRef = useRef<OrbitControls | null>(null);
    const cameraRef = useRef<PerspectiveCamera | null>(null);
    const requestRenderRef = useRef<() => void>(() => {});
    const onSelectLayerRef = useRef(onSelectLayer);
    onSelectLayerRef.current = onSelectLayer;

    const layerMeshesRef = useRef<Array<{ mesh: Mesh; layerIndex: number }>>([]);
    const textureCacheRef = useRef<SoilTextureCache | null>(null);
    const sceneObjectsRef = useRef<Group | null>(null);

    const typicalRootCm = profile?.crop_root_depth_cm?.typical ?? 80;
    const rootDepthRatio = useMemo(
      () => Math.max(0.25, Math.min(1, typicalRootCm / Math.max(totalDepthCm, 1))),
      [typicalRootCm, totalDepthCm],
    );

    const applyImmediateControlUpdate = (ctrl: OrbitControls) => {
      const prevDamp = ctrl.enableDamping;
      ctrl.enableDamping = false;
      ctrl.update();
      ctrl.enableDamping = prevDamp;
      requestRenderRef.current();
    };

    useImperativeHandle(ref, () => ({
      rotateBy(deltaAzimuthRad: number) {
        const cam = cameraRef.current;
        const ctrl = controlsRef.current;
        if (!cam || !ctrl) return;
        const offset = cam.position.clone().sub(ctrl.target);
        const radius = offset.length();
        const theta = Math.atan2(offset.x, offset.z) + deltaAzimuthRad;
        const phi = Math.acos(Math.max(-1, Math.min(1, offset.y / Math.max(radius, 0.001))));
        offset.x = radius * Math.sin(phi) * Math.sin(theta);
        offset.z = radius * Math.sin(phi) * Math.cos(theta);
        cam.position.copy(ctrl.target).add(offset);
        applyImmediateControlUpdate(ctrl);
      },
      tiltBy(deltaPolarRad: number) {
        const cam = cameraRef.current;
        const ctrl = controlsRef.current;
        if (!cam || !ctrl) return;
        const offset = cam.position.clone().sub(ctrl.target);
        const radius = offset.length();
        const theta = Math.atan2(offset.x, offset.z);
        let phi = Math.acos(Math.max(-1, Math.min(1, offset.y / Math.max(radius, 0.001))));
        phi = Math.max(0.65, Math.min(1.48, phi + deltaPolarRad));
        offset.x = radius * Math.sin(phi) * Math.sin(theta);
        offset.y = radius * Math.cos(phi);
        offset.z = radius * Math.sin(phi) * Math.cos(theta);
        cam.position.copy(ctrl.target).add(offset);
        applyImmediateControlUpdate(ctrl);
      },
      zoomBy(scale: number) {
        const cam = cameraRef.current;
        const ctrl = controlsRef.current;
        if (!cam || !ctrl) return;
        const offset = cam.position.clone().sub(ctrl.target).multiplyScalar(scale);
        const dist = Math.max(3.2, Math.min(7.2, offset.length()));
        offset.setLength(dist);
        cam.position.copy(ctrl.target).add(offset);
        applyImmediateControlUpdate(ctrl);
      },
      resetView() {
        const cam = cameraRef.current;
        const ctrl = controlsRef.current;
        if (!cam || !ctrl) return;
        ctrl.target.set(0, -0.08, 0);
        cam.position.set(2.55, 1.35, 3.85);
        applyImmediateControlUpdate(ctrl);
      },
    }));

    // Core WebGL renderer lifecycle (on-demand frameloop + disposal on unmount)
    useEffect(() => {
      const container = mountRef.current;
      const canvas = canvasRef.current;
      if (!container || !canvas) return;

      let renderer: WebGLRenderer;
      try {
        renderer = new WebGLRenderer({
          canvas,
          antialias: true,
          alpha: true,
          powerPreference: "low-power",
        });
      } catch {
        onWebglError();
        return;
      }

      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      const initW = Math.max(container.clientWidth || 320, 260);
      const initH = Math.max(container.clientHeight || 290, 250);
      renderer.setSize(initW, initH, false);

      const scene = new Scene();
      const camera = new PerspectiveCamera(38, initW / initH, 0.1, 40);
      camera.position.set(2.55, 1.35, 3.85);
      cameraRef.current = camera;

      const ambient = new AmbientLight("#ffffff", 1.15);
      const keyLight = new DirectionalLight("#fff8e8", 1.35);
      keyLight.position.set(4, 6, 5);
      const fillLight = new DirectionalLight("#d8e8ff", 0.5);
      fillLight.position.set(-4, 2, -2);
      scene.add(ambient, keyLight, fillLight);

      const rootHolder = new Group();
      scene.add(rootHolder);
      sceneObjectsRef.current = rootHolder;
      textureCacheRef.current = new SoilTextureCache();

      const controls = new OrbitControls(camera, canvas);
      controls.target.set(0, -0.08, 0);
      controls.enableDamping = true;
      controls.dampingFactor = 0.09;
      controls.enablePan = false;
      controls.minPolarAngle = 0.65;
      controls.maxPolarAngle = 1.48;
      controls.minAzimuthAngle = -1.25;
      controls.maxAzimuthAngle = 1.25;
      controls.minDistance = 3.2;
      controls.maxDistance = 7.2;
      controls.update();
      controlsRef.current = controls;

      let rafId = 0;
      let dampingTicks = 0;
      let disposed = false;

      const renderFrame = () => {
        rafId = 0;
        if (disposed) return;
        const needsMore = controls.update();
        renderer.render(scene, camera);
        if (needsMore && dampingTicks < 24) {
          dampingTicks += 1;
          rafId = window.requestAnimationFrame(renderFrame);
        } else {
          dampingTicks = 0;
        }
      };

      const scheduleRender = () => {
        if (disposed || rafId !== 0) return;
        rafId = window.requestAnimationFrame(renderFrame);
      };
      requestRenderRef.current = scheduleRender;

      const onControlChange = () => {
        dampingTicks = 0;
        scheduleRender();
      };
      controls.addEventListener("change", onControlChange);

      // Raycaster tap-to-inspect layer without hijacking drag gestures
      const raycaster = new Raycaster();
      const pointerDownPos = { x: 0, y: 0 };
      const onPointerDown = (ev: PointerEvent) => {
        pointerDownPos.x = ev.clientX;
        pointerDownPos.y = ev.clientY;
      };
      const onPointerUp = (ev: PointerEvent) => {
        const dist = Math.hypot(ev.clientX - pointerDownPos.x, ev.clientY - pointerDownPos.y);
        if (dist > 7) return;
        const rect = canvas.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const ndc = new Vector2(
          ((ev.clientX - rect.left) / rect.width) * 2 - 1,
          -((ev.clientY - rect.top) / rect.height) * 2 + 1,
        );
        raycaster.setFromCamera(ndc, camera);
        const hits = raycaster.intersectObjects(
          layerMeshesRef.current.map((entry) => entry.mesh),
          false,
        );
        if (hits.length > 0) {
          const hitMesh = hits[0].object as Mesh;
          const match = layerMeshesRef.current.find((entry) => entry.mesh === hitMesh);
          if (match) {
            onSelectLayerRef.current(match.layerIndex);
          }
        }
      };
      canvas.addEventListener("pointerdown", onPointerDown);
      canvas.addEventListener("pointerup", onPointerUp);

      const onContextLost = (ev: Event) => {
        ev.preventDefault();
        onWebglError();
      };
      canvas.addEventListener("webglcontextlost", onContextLost);

      const ro = new ResizeObserver((entries) => {
        const box = entries[0]?.contentRect;
        if (!box || box.width < 40 || box.height < 40) return;
        camera.aspect = box.width / box.height;
        camera.updateProjectionMatrix();
        renderer.setSize(Math.round(box.width), Math.round(box.height), false);
        scheduleRender();
      });
      ro.observe(container);

      scheduleRender();

      return () => {
        disposed = true;
        if (rafId) window.cancelAnimationFrame(rafId);
        ro.disconnect();
        controls.removeEventListener("change", onControlChange);
        controls.dispose();
        canvas.removeEventListener("pointerdown", onPointerDown);
        canvas.removeEventListener("pointerup", onPointerUp);
        canvas.removeEventListener("webglcontextlost", onContextLost);
        rootHolder.traverse((obj) => {
          const mesh = obj as Mesh;
          if (mesh.geometry) mesh.geometry.dispose();
          if (mesh.material) {
            const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
            for (const m of mats) m.dispose();
          }
        });
        textureCacheRef.current?.disposeAll();
        textureCacheRef.current = null;
        renderer.dispose();
      };
    }, [onWebglError]);

    // Synchronize horizons, overlays, roots, and plant specimen inside the scene
    useEffect(() => {
      const rootHolder = sceneObjectsRef.current;
      const texCache = textureCacheRef.current;
      if (!rootHolder || !texCache) return;

      // Dispose previous dynamic children safely
      for (const child of [...rootHolder.children]) {
        child.traverse((obj) => {
          const mesh = obj as Mesh;
          if (mesh.geometry) mesh.geometry.dispose();
          if (mesh.material) {
            const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
            for (const m of mats) {
              const std = m as MeshStandardMaterial;
              if (std.map?.userData?.disposable) std.map.dispose();
              m.dispose();
            }
          }
        });
        rootHolder.remove(child);
      }
      layerMeshesRef.current = [];

      // Soil Horizon Layers stacked from surface down
      let cursorY = TOP_SURFACE_Y;
      const effectiveRows =
        rows.length > 0
          ? rows
          : [
              {
                horizon: {
                  horizon: "Ap",
                  depth_cm: "0-30",
                  texture: "Typical topsoil",
                  colour: "",
                  drainage: "Typical",
                },
                index: 0,
                minCm: 0,
                maxCm: 30,
                moisture: null,
                temperature: null,
                reachesRoot: true,
              },
            ];

      effectiveRows.forEach((row, idx) => {
        const spanCm = Math.max(12, row.maxCm - row.minCm);
        const h = (spanCm / Math.max(totalDepthCm, 1)) * COLUMN_HEIGHT;
        const centerY = cursorY - h / 2;
        cursorY -= h;

        let overlayHex: string | null = null;
        if (overlay === "moisture") {
          overlayHex = moistureToColorHex(row.moisture?.current);
        } else if (overlay === "temperature") {
          overlayHex = temperatureToColorHex(row.temperature?.current);
        }

        const tex = texCache.getHorizonTexture(soilType, idx, overlayHex);
        const isSelected = idx === selectedLayerIdx;
        const mat = new MeshStandardMaterial({
          map: tex,
          roughness: 0.9,
          metalness: 0.04,
          emissive: isSelected ? "#ffb000" : "#000000",
          emissiveIntensity: isSelected ? 0.22 : 0,
        });
        const geo = new BoxGeometry(BLOCK_WIDTH, h - 0.025, BLOCK_DEPTH);
        const slab = new Mesh(geo, mat);
        slab.position.set(0, centerY, isSelected ? 0.07 : 0);
        slab.userData = { layerIndex: idx };
        rootHolder.add(slab);
        layerMeshesRef.current.push({ mesh: slab, layerIndex: idx });
      });

      // Topsoil measured-or-not marker pin on topsoil when Soil Test overlay is enabled
      if (overlay === "soilTest") {
        const pinColor = measuredTopsoil ? "#b8f04a" : "#d7d1e0";
        const pinMat = new MeshStandardMaterial({
          color: pinColor,
          roughness: 0.45,
          emissive: measuredTopsoil ? "#0b7a43" : "#000000",
          emissiveIntensity: measuredTopsoil ? 0.2 : 0,
        });
        const badgePlate = new Mesh(new BoxGeometry(0.95, 0.08, 0.95), pinMat);
        badgePlate.position.set(-0.55, TOP_SURFACE_Y + 0.03, 0.35);
        rootHolder.add(badgePlate);
      }

      // 3D roots drawn down along the cutaway front face to typical root depth
      if (showRoots || overlay === "roots") {
        const rootsGroup = buildRootTubesGroup(cropId, rootDepthRatio, overlay === "roots");
        rootHolder.add(rootsGroup);
      }

      // Folk-print crop specimen anchored cleanly atop the topsoil block
      const plantTex = createAboveGroundPlantTexture(cropId, soilType);
      const plantMat = new MeshStandardMaterial({
        map: plantTex,
        transparent: true,
        alphaTest: 0.15,
        roughness: 0.85,
        side: 2,
      });
      const plantPlane = new Mesh(new PlaneGeometry(1.18, 1.18), plantMat);
      plantPlane.position.set(0, TOP_SURFACE_Y + 0.56, 0.04);
      rootHolder.add(plantPlane);

      const crossPlant = plantPlane.clone();
      crossPlant.rotation.y = Math.PI / 2;
      rootHolder.add(crossPlant);

      // Bedrock / sub-slab frame
      const baseMesh = new Mesh(
        new BoxGeometry(BLOCK_WIDTH + 0.08, 0.08, BLOCK_DEPTH + 0.08),
        new MeshStandardMaterial({ color: "#1b1230", roughness: 0.95 }),
      );
      baseMesh.position.set(0, cursorY - 0.04, 0);
      rootHolder.add(baseMesh);

      requestRenderRef.current();
    }, [
      cropId,
      soilType,
      rows,
      totalDepthCm,
      selectedLayerIdx,
      overlay,
      showRoots,
      measuredTopsoil,
      rootDepthRatio,
    ]);

    return (
      <div className="cross-section-canvas-wrap" ref={mountRef}>
        <canvas
          aria-label={ariaLabel}
          className="cross-section-canvas"
          data-testid="soil-3d-canvas"
          ref={canvasRef}
          role="img"
        />
      </div>
    );
  },
);

export default FieldCrossSection3D;
