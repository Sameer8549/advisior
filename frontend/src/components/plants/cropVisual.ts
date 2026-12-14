import { CottonIcon, CottonPlant } from "./CottonPlant";
import { GroundnutIcon, GroundnutPlant } from "./GroundnutPlant";
import { JowarIcon, JowarPlant } from "./JowarPlant";
import { MaizeIcon, MaizePlant } from "./MaizePlant";
import { RagiIcon, RagiPlant } from "./RagiPlant";
import { RiceIcon, RicePlant } from "./RicePlant";
import { SugarcaneIcon, SugarcanePlant } from "./SugarcanePlant";
import { TurIcon, TurPlant } from "./TurPlant";
import type { CropId, CropVisualEntry } from "./types";

export const cropVisual: Record<CropId, CropVisualEntry> = {
  rice: {
    cropId: "rice",
    name: "Rice",
    Plant: RicePlant,
    Icon: RiceIcon,
    stageLabels: { fillKey: "grainFill" },
  },
  maize: {
    cropId: "maize",
    name: "Maize",
    Plant: MaizePlant,
    Icon: MaizeIcon,
    stageLabels: { fillKey: "grainFill" },
  },
  ragi: {
    cropId: "ragi",
    name: "Ragi",
    Plant: RagiPlant,
    Icon: RagiIcon,
    stageLabels: { fillKey: "grainFill" },
  },
  jowar: {
    cropId: "jowar",
    name: "Jowar",
    Plant: JowarPlant,
    Icon: JowarIcon,
    stageLabels: { fillKey: "grainFill" },
  },
  cotton: {
    cropId: "cotton",
    name: "Cotton",
    Plant: CottonPlant,
    Icon: CottonIcon,
    stageLabels: { fillKey: "bollFill" },
  },
  tur: {
    cropId: "tur",
    name: "Tur",
    Plant: TurPlant,
    Icon: TurIcon,
    stageLabels: { fillKey: "podFill" },
  },
  groundnut: {
    cropId: "groundnut",
    name: "Groundnut",
    Plant: GroundnutPlant,
    Icon: GroundnutIcon,
    stageLabels: { fillKey: "podFill" },
  },
  sugarcane: {
    cropId: "sugarcane",
    name: "Sugarcane",
    Plant: SugarcanePlant,
    Icon: SugarcaneIcon,
    stageLabels: { fillKey: "caneFill" },
  },
};

export function getCropVisual(rawCropId: string): CropVisualEntry {
  const key = rawCropId.trim().toLowerCase() as CropId;
  const entry = cropVisual[key];
  if (!entry) {
    throw new Error(`Missing botanical SVG visual in cropVisual registry for "${rawCropId}"`);
  }
  return entry;
}
