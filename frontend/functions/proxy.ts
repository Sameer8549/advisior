/**
 * Shared Cloudflare Pages Function proxy helper.
 *
 * Keeps frontend API traffic same-origin (CSP connect-src 'self') because
 * Zoho Catalyst AppSail's ZGS edge intercepts OPTIONS preflight requests
 * without returning Access-Control-Allow-Origin headers.
 */

export interface ProxyEnv {
  BACKEND_ORIGIN?: string;
}

export interface PagesFunctionContext {
  request: Request;
  env: ProxyEnv;
}

const REQUEST_HOP_BY_HOP = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "trailers",
  "transfer-encoding",
  "upgrade",
  "host",
  "content-length",
  "origin",
]);

const RESPONSE_HOP_BY_HOP = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "trailers",
  "transfer-encoding",
  "upgrade",
  "set-cookie",
]);

export function isAllowedProxyPath(pathname: string): boolean {
  return pathname === "/health" || pathname === "/ready" || pathname.startsWith("/v1/");
}

export function buildUpstreamHeaders(incoming: Headers): Headers {
  const out = new Headers();
  incoming.forEach((value, key) => {
    const k = key.toLowerCase();
    if (REQUEST_HOP_BY_HOP.has(k) || k === "x-forwarded-for" || k === "x-real-ip") {
      return;
    }
    out.set(key, value);
  });

  // Trust Cloudflare's edge-populated CF-Connecting-IP and overwrite any client-spoofed XFF.
  const cfIp = (incoming.get("cf-connecting-ip") || "").trim();
  if (cfIp) {
    out.set("x-forwarded-for", cfIp);
    out.set("x-real-ip", cfIp);
  }
  return out;
}

export function buildDownstreamHeaders(upstream: Headers, pathname: string): Headers {
  const out = new Headers();
  upstream.forEach((value, key) => {
    if (RESPONSE_HOP_BY_HOP.has(key.toLowerCase())) {
      return;
    }
    out.set(key, value);
  });
  if (pathname === "/v1/ask") {
    out.set("cache-control", "no-store");
    out.set("x-accel-buffering", "no");
  }
  return out;
}

export async function proxyToBackend(
  context: PagesFunctionContext,
  fetchImpl: typeof fetch = fetch,
): Promise<Response> {
  const incomingUrl = new URL(context.request.url);
  if (!isAllowedProxyPath(incomingUrl.pathname)) {
    return new Response(JSON.stringify({ detail: "Not found." }), {
      status: 404,
      headers: { "content-type": "application/json" },
    });
  }

  const rawOrigin = (context.env.BACKEND_ORIGIN || "").trim().replace(/\/+$/, "");
  if (!rawOrigin || !rawOrigin.startsWith("https://")) {
    return new Response(
      JSON.stringify({ detail: "Backend proxy origin is not configured." }),
      { status: 503, headers: { "content-type": "application/json" } },
    );
  }

  const targetUrl = `${rawOrigin}${incomingUrl.pathname}${incomingUrl.search}`;
  const method = context.request.method.toUpperCase();
  const headers = buildUpstreamHeaders(context.request.headers);

  const init: RequestInit & { duplex?: "half" } = {
    method,
    headers,
    redirect: "manual",
  };
  if (method !== "GET" && method !== "HEAD" && context.request.body !== null) {
    init.body = context.request.body;
    init.duplex = "half";
  }

  const upstreamResp = await fetchImpl(targetUrl, init);
  const respHeaders = buildDownstreamHeaders(upstreamResp.headers, incomingUrl.pathname);

  // Return upstream ReadableStream untouched so SSE chunks flush immediately.
  return new Response(upstreamResp.body, {
    status: upstreamResp.status,
    statusText: upstreamResp.statusText,
    headers: respHeaders,
  });
}
