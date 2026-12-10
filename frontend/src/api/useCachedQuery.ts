import { useCallback, useEffect, useRef, useState } from "react";

type CacheEntry<T> = {
  data: T;
  fetchedAtMs: number;
};

const MEMORY_CACHE = new Map<string, CacheEntry<unknown>>();
const STORAGE_PREFIX = "advisior-swr:";

function readStorageCache<T>(key: string): CacheEntry<T> | null {
  try {
    const raw = localStorage.getItem(`${STORAGE_PREFIX}${key}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as CacheEntry<T>;
    if (parsed && typeof parsed.fetchedAtMs === "number" && parsed.data !== undefined) {
      return parsed;
    }
  } catch {
    // Ignore corrupt or restricted storage entries.
  }
  return null;
}

function writeStorageCache<T>(key: string, entry: CacheEntry<T>): void {
  try {
    localStorage.setItem(`${STORAGE_PREFIX}${key}`, JSON.stringify(entry));
  } catch {
    // Ignore storage quota errors cleanly.
  }
}

function getInitialEntry<T>(key: string | null): CacheEntry<T> | null {
  if (!key) return null;
  const mem = MEMORY_CACHE.get(key) as CacheEntry<T> | undefined;
  if (mem) return mem;
  const persisted = readStorageCache<T>(key);
  if (persisted) {
    MEMORY_CACHE.set(key, persisted);
    return persisted;
  }
  return null;
}

function extractFetchedAt(data: unknown, fallbackMs: number): string {
  if (data && typeof data === "object" && "fetched_at" in data) {
    const candidate = (data as { fetched_at?: unknown }).fetched_at;
    if (typeof candidate === "string" && candidate.trim().length > 0) {
      return candidate;
    }
  }
  return new Date(fallbackMs).toISOString();
}

export type CachedQueryOptions = {
  /** Cache TTL in milliseconds before background revalidation is forced on mount/focus (default 5 min). */
  staleTimeMs?: number;
  /** Revalidate immediately even when fresh cached data exists (SWR behavior, default true). */
  revalidateOnMount?: boolean;
  /** Trigger manually incremented to force a fresh network request. */
  retryToken?: number;
};

export type CachedQueryResult<T> = {
  data: T | null;
  error: Error | null;
  isLoading: boolean;
  isRevalidating: boolean;
  fromCache: boolean;
  updatedAt: string | null;
  cacheAgeSeconds: number;
  refetch: () => void;
};

export function useCachedQuery<T>(
  queryKey: string | null,
  fetcher: (signal: AbortSignal) => Promise<T>,
  options: CachedQueryOptions = {},
): CachedQueryResult<T> {
  const { staleTimeMs = 5 * 60 * 1000, revalidateOnMount = true, retryToken = 0 } = options;

  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;

  const [manualTick, setManualTick] = useState(0);
  const [entry, setEntry] = useState<CacheEntry<T> | null>(() => getInitialEntry<T>(queryKey));
  const [error, setError] = useState<Error | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(() =>
    Boolean(queryKey && !getInitialEntry<T>(queryKey)),
  );
  const [isRevalidating, setIsRevalidating] = useState(false);

  const refetch = useCallback(() => {
    setManualTick((prev) => prev + 1);
  }, []);

  useEffect(() => {
    if (!queryKey) {
      setEntry(null);
      setError(null);
      setIsLoading(false);
      setIsRevalidating(false);
      return;
    }

    const cached = getInitialEntry<T>(queryKey);
    if (cached) {
      setEntry(cached);
      setIsLoading(false);
    } else {
      setEntry(null);
      setIsLoading(true);
    }
    setError(null);

    const isStale = !cached || Date.now() - cached.fetchedAtMs > staleTimeMs;
    if (!revalidateOnMount && !isStale && manualTick === 0 && retryToken === 0) {
      return;
    }

    const controller = new AbortController();
    setIsRevalidating(true);

    fetcherRef
      .current(controller.signal)
      .then((freshData) => {
        if (controller.signal.aborted) return;
        const freshEntry: CacheEntry<T> = {
          data: freshData,
          fetchedAtMs: Date.now(),
        };
        MEMORY_CACHE.set(queryKey, freshEntry);
        writeStorageCache(queryKey, freshEntry);
        setEntry(freshEntry);
        setError(null);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        const normalized = err instanceof Error ? err : new Error("Request failed");
        setError(normalized);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoading(false);
          setIsRevalidating(false);
        }
      });

    return () => {
      controller.abort();
    };
  }, [queryKey, staleTimeMs, revalidateOnMount, manualTick, retryToken]);

  const data = entry?.data ?? null;
  const updatedAt = entry ? extractFetchedAt(entry.data, entry.fetchedAtMs) : null;
  const payloadCached =
    data && typeof data === "object" && "cached" in data
      ? Boolean((data as { cached?: unknown }).cached)
      : false;
  const payloadCacheAge =
    data && typeof data === "object" && "cache_age_seconds" in data
      ? Number((data as { cache_age_seconds?: unknown }).cache_age_seconds ?? 0)
      : 0;

  const clientAgeSeconds = entry
    ? Math.max(0, Math.floor((Date.now() - entry.fetchedAtMs) / 1000))
    : 0;
  const fromCache = Boolean(entry && (payloadCached || isRevalidating || Boolean(error)));
  const cacheAgeSeconds = Math.max(payloadCacheAge, clientAgeSeconds);

  return {
    data,
    error,
    isLoading,
    isRevalidating,
    fromCache,
    updatedAt,
    cacheAgeSeconds,
    refetch,
  };
}
