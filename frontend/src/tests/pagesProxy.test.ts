import { describe, expect, it, vi } from "vitest";
import {
  buildDownstreamHeaders,
  buildUpstreamHeaders,
  isAllowedProxyPath,
  proxyToBackend,
} from "../../functions/proxy";
import { resolveApiBase } from "../api/client";

describe("resolveApiBase", () => {
  it("supports empty string, '/', 'same-origin', trailing slashes, and pages.dev fallback", () => {
    expect(resolveApiBase({ VITE_API_URL: "" }, "localhost")).toBe("");
    expect(resolveApiBase({ VITE_API_URL: "/" }, "localhost")).toBe("");
    expect(resolveApiBase({ VITE_API_URL: "same-origin" }, "localhost")).toBe("");
    expect(resolveApiBase({ VITE_API_URL: "https://api.example.com///" }, "localhost")).toBe(
      "https://api.example.com",
    );
    expect(resolveApiBase(undefined, "advisior.pages.dev")).toBe("");
    expect(resolveApiBase(undefined, "127.0.0.1")).toBe("http://127.0.0.1:8000");
  });
});

describe("Cloudflare Pages same-origin proxy", () => {
  it("allows only /v1/*, /health, and /ready paths", () => {
    expect(isAllowedProxyPath("/health")).toBe(true);
    expect(isAllowedProxyPath("/ready")).toBe(true);
    expect(isAllowedProxyPath("/v1/recommend")).toBe(true);
    expect(isAllowedProxyPath("/v1/ask")).toBe(true);
    expect(isAllowedProxyPath("/docs")).toBe(false);
    expect(isAllowedProxyPath("/admin")).toBe(false);
  });

  it("strips hop-by-hop headers and replaces spoofed X-Forwarded-For with CF-Connecting-IP", () => {
    const incoming = new Headers({
      "Content-Type": "application/json",
      Connection: "keep-alive",
      "Transfer-Encoding": "chunked",
      Host: "advisior.pages.dev",
      Origin: "https://advisior.pages.dev",
      "CF-Connecting-IP": "203.0.113.42",
      "X-Forwarded-For": "1.2.3.4, 5.6.7.8",
      "X-Real-IP": "9.9.9.9",
    });
    const out = buildUpstreamHeaders(incoming);
    expect(out.get("content-type")).toBe("application/json");
    expect(out.get("connection")).toBeNull();
    expect(out.get("transfer-encoding")).toBeNull();
    expect(out.get("host")).toBeNull();
    expect(out.get("origin")).toBeNull();
    expect(out.get("x-forwarded-for")).toBe("203.0.113.42");
    expect(out.get("x-real-ip")).toBe("203.0.113.42");
  });

  it("streams SSE responses incrementally without buffering and strips cookies", async () => {
    const encoder = new TextEncoder();
    const sseStream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(encoder.encode('event: token\ndata: {"delta":"PM-"}\n\n'));
        controller.enqueue(encoder.encode('event: done\ndata: {"done":true}\n\n'));
        controller.close();
      },
    });
    const mockFetch = vi.fn(async (_url: RequestInfo | URL, _init?: RequestInit) => {
      return new Response(sseStream, {
        status: 200,
        headers: {
          "content-type": "text/event-stream",
          "set-cookie": "zalb=secret; Path=/; HttpOnly",
          connection: "keep-alive",
        },
      });
    });

    const req = new Request("https://advisior.pages.dev/v1/ask", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "CF-Connecting-IP": "198.51.100.7",
      },
      body: JSON.stringify({ question: "What is PM-KISAN?" }),
    });

    const resp = await proxyToBackend(
      {
        request: req,
        env: { BACKEND_ORIGIN: "https://advisior-api.example.in/" },
      },
      mockFetch as unknown as typeof fetch,
    );

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [calledUrl, calledInit] = mockFetch.mock.calls[0];
    expect(calledUrl).toBe("https://advisior-api.example.in/v1/ask");
    expect(calledInit?.method).toBe("POST");
    const sentHeaders = calledInit?.headers as Headers;
    expect(sentHeaders.get("x-forwarded-for")).toBe("198.51.100.7");

    expect(resp.status).toBe(200);
    expect(resp.headers.get("content-type")).toBe("text/event-stream");
    expect(resp.headers.get("cache-control")).toBe("no-store");
    expect(resp.headers.get("x-accel-buffering")).toBe("no");
    expect(resp.headers.get("set-cookie")).toBeNull();
    expect(resp.headers.get("connection")).toBeNull();

    const text = await resp.text();
    expect(text).toContain('event: token\ndata: {"delta":"PM-"}');
    expect(text).toContain('event: done\ndata: {"done":true}');
  });

  it("rejects disallowed paths with 404 and unconfigured origin with 503", async () => {
    const r404 = await proxyToBackend({
      request: new Request("https://advisior.pages.dev/docs"),
      env: { BACKEND_ORIGIN: "https://advisior-api.example.in" },
    });
    expect(r404.status).toBe(404);

    const r503 = await proxyToBackend({
      request: new Request("https://advisior.pages.dev/health"),
      env: { BACKEND_ORIGIN: "" },
    });
    expect(r503.status).toBe(503);

    const ds = buildDownstreamHeaders(
      new Headers({ "set-cookie": "a=b", "content-type": "application/json" }),
      "/health",
    );
    expect(ds.get("set-cookie")).toBeNull();
    expect(ds.get("content-type")).toBe("application/json");
  });
});
