import { useCachedQuery } from "./useCachedQuery";
import { fetchJson } from "./client";

export type FeatureFlagsResponse = {
  version: string;
  updated_at: string;
  flags: Record<string, boolean>;
};

export function useFeatureFlags() {
  const query = useCachedQuery<FeatureFlagsResponse>(
    "feature-flags:v1",
    (signal) => fetchJson<FeatureFlagsResponse>("/v1/flags", { signal }),
    { staleTimeMs: 5 * 60 * 1000 },
  );

  const isEnabled = (key: string): boolean => {
    return Boolean(query.data?.flags?.[key]);
  };

  return {
    flags: query.data?.flags ?? {},
    version: query.data?.version ?? "offline",
    isLoading: query.isLoading,
    isEnabled,
  };
}
