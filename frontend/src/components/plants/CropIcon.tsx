import { getCropVisual } from "./cropVisual";

export function CropIcon({
  cropId,
  size = 20,
  className = "",
}: {
  cropId: string;
  size?: number;
  className?: string;
}) {
  const entry = getCropVisual(cropId);
  const IconComp = entry.Icon;
  return <IconComp className={className} size={size} />;
}
