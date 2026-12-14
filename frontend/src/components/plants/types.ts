import type { ReactNode } from "react";
import type { SoilType } from "../../api/types";
import type { Locale } from "../../i18n";

export type CropId =
  | "rice"
  | "maize"
  | "ragi"
  | "jowar"
  | "cotton"
  | "tur"
  | "groundnut"
  | "sugarcane";

export type GrowthStageId = "germination" | "vegetative" | "flowering" | "fill" | "maturity";

export type PlantSize = "sm" | "md" | "lg";

export type GrowthStageSpan = {
  id: GrowthStageId;
  start_day: number;
  end_day: number;
};

export type CropPlantProps = {
  cropId: CropId;
  stage: GrowthStageId;
  day: number;
  size?: PlantSize;
  showRoots?: boolean;
  soilType?: SoilType;
  locale?: Locale;
  animateTransition?: boolean;
  ariaLabel?: string;
  className?: string;
};

export type CropStageRenderProps = {
  stage: GrowthStageId;
  stageIndex: number;
  day: number;
  showRoots: boolean;
  soilType: SoilType;
  animateTransition: boolean;
  ariaLabel: string;
  size: PlantSize;
  className?: string;
};

export type CropVisualEntry = {
  cropId: CropId;
  name: string;
  Plant: (props: CropStageRenderProps) => ReactNode;
  Icon: (props: { size?: number; className?: string }) => ReactNode;
  stageLabels: {
    fillKey: "grainFill" | "podFill" | "bollFill" | "caneFill";
  };
};
