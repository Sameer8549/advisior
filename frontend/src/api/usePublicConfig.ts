import { fetchJson } from "./client";
import type { PublicConfigResponse, PublicWhatsAppConfig } from "./types";
import { useCachedQuery } from "./useCachedQuery";

export type { PublicConfigResponse, PublicWhatsAppConfig };

export const DISABLED_WHATSAPP_CONFIG: PublicWhatsAppConfig = {
  enabled: false,
  mode: "production",
  number: "",
  prefill: "",
};

/**
 * Fetches non-secret runtime frontend config from GET /v1/config/public.
 * Cached cleanly with a safe default of "disabled" whenever loading or on error.
 * No WhatsApp number is ever baked into the frontend bundle.
 */
export function usePublicConfig() {
  const query = useCachedQuery<PublicConfigResponse>(
    "public-config:v1",
    (signal) => fetchJson<PublicConfigResponse>("/v1/config/public", { signal }),
    { staleTimeMs: 2 * 60 * 1000 },
  );

  const whatsapp: PublicWhatsAppConfig =
    query.error || !query.data?.whatsapp ? DISABLED_WHATSAPP_CONFIG : query.data.whatsapp;

  return {
    whatsapp,
    isLoading: query.isLoading,
    error: query.error,
  };
}
