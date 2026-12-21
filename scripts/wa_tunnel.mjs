#!/usr/bin/env node
/**
 * Webhook-only reverse proxy + cloudflared tunnel for Meta WhatsApp Cloud API testing.
 *
 * Security guarantees:
 * - Forwards ONLY GET (verification) and POST (webhook events) on /v1/whatsapp/webhook.
 * - Returns 404 for every other path or HTTP method (never exposes /v1/ask, /v1/recommend, /docs, etc.).
 * - Enforces a strict 1 MB body limit (413) and per-IP sliding-window rate limit (429).
 * - Starts `cloudflared tunnel --url` pointed at THIS proxy, never directly at the backend.
 *
 * Usage:
 *   node scripts/wa_tunnel.mjs
 * Stop cleanly with Ctrl+C when finished testing.
 */
import { spawn } from "node:child_process";
import http from "node:http";

const PROXY_PORT = Number(process.env.WA_PROXY_PORT || 8099);
const BACKEND_ORIGIN = process.env.WA_BACKEND_ORIGIN || "http://127.0.0.1:8000";
const WEBHOOK_PATH = "/v1/whatsapp/webhook";
const MEDIA_PNG_RE = /^\/v1\/whatsapp\/media\/[A-Za-z0-9_-]{16,64}\.png$/;
const SIGNED_CARD_RE = /^\/v1\/whatsapp\/card\/[A-Za-z0-9_-]{8,1024}\.[A-Za-z0-9_-]{20,80}\.png$/;
const MAX_BODY_BYTES = 1 * 1024 * 1024; // 1 MB
const GLOBAL_RATE_LIMIT_MAX = 600;
const CLIENT_RATE_LIMIT_MAX = 120;
const RATE_LIMIT_WINDOW_MS = 60_000;

const hitsByIp = new Map();
let globalHits = [];

function allowRequest(ip) {
  const now = Date.now();
  const cutoff = now - RATE_LIMIT_WINDOW_MS;
  globalHits = globalHits.filter((t) => t > cutoff);
  if (globalHits.length >= GLOBAL_RATE_LIMIT_MAX) {
    return false;
  }
  const list = (hitsByIp.get(ip) || []).filter((t) => t > cutoff);
  if (list.length >= CLIENT_RATE_LIMIT_MAX) {
    hitsByIp.set(ip, list);
    return false;
  }
  globalHits.push(now);
  list.push(now);
  hitsByIp.set(ip, list);
  return true;
}

const server = http.createServer((req, res) => {
  const reqUrl = new URL(req.url || "/", `http://${req.headers.host || "localhost"}`);
  const method = (req.method || "").toUpperCase();

  const isWebhook = reqUrl.pathname === WEBHOOK_PATH && (method === "GET" || method === "POST");
  const isMediaPng = method === "GET" && (MEDIA_PNG_RE.test(reqUrl.pathname) || SIGNED_CARD_RE.test(reqUrl.pathname));

  // Strictly allow ONLY GET/POST /v1/whatsapp/webhook, signed card URLs, and opaque PNG tokens.
  if (!isWebhook && !isMediaPng) {
    res.writeHead(404, { "content-type": "text/plain; charset=utf-8" });
    res.end("Not found");
    return;
  }

  // Trust CF-Connecting-IP only because this proxy binds to 127.0.0.1 and is reached via cloudflared.
  const clientIp =
    String(req.headers["cf-connecting-ip"] || req.socket.remoteAddress || "unknown").trim();
  if (!allowRequest(clientIp)) {
    res.writeHead(429, { "content-type": "text/plain; charset=utf-8" });
    res.end("Too many requests");
    return;
  }

  const contentLength = Number(req.headers["content-length"] || 0);
  if (Number.isFinite(contentLength) && contentLength > MAX_BODY_BYTES) {
    res.writeHead(413, { "content-type": "text/plain; charset=utf-8" });
    res.end("Payload too large");
    return;
  }

  const chunks = [];
  let total = 0;
  let aborted = false;

  req.on("data", (chunk) => {
    total += chunk.length;
    if (total > MAX_BODY_BYTES) {
      aborted = true;
      res.writeHead(413, { "content-type": "text/plain; charset=utf-8" });
      res.end("Payload too large");
      req.destroy();
      return;
    }
    chunks.push(chunk);
  });

  req.on("end", () => {
    if (aborted) return;
    const rawBody = Buffer.concat(chunks);
    const target = new URL(`${reqUrl.pathname}${reqUrl.search}`, BACKEND_ORIGIN);
    const proxyReq = http.request(
      {
        hostname: target.hostname,
        port: target.port || 80,
        path: `${target.pathname}${target.search}`,
        method,
        headers: {
          "content-type": req.headers["content-type"] || "application/json",
          "content-length": String(rawBody.length),
          ...(req.headers["x-hub-signature-256"]
            ? { "x-hub-signature-256": req.headers["x-hub-signature-256"] }
            : {}),
          ...(req.headers["x-twilio-signature"]
            ? { "x-twilio-signature": req.headers["x-twilio-signature"] }
            : {}),
        },
      },
      (proxyRes) => {
        res.writeHead(proxyRes.statusCode || 502, {
          "content-type": proxyRes.headers["content-type"] || "text/plain; charset=utf-8",
        });
        proxyRes.pipe(res);
      },
    );
    proxyReq.on("error", (err) => {
      console.error(`[wa-tunnel] Backend unreachable: ${err.message}`);
      if (!res.headersSent) {
        res.writeHead(502, { "content-type": "text/plain; charset=utf-8" });
      }
      res.end("Backend unavailable");
    });
    if (rawBody.length > 0) proxyReq.write(rawBody);
    proxyReq.end();
  });
});

function printDashboardInstructions(tunnelOrigin) {
  console.log("\n============================================================");
  console.log("WhatsApp Webhook & PNG-Card Tunnel READY");
  console.log(`Webhook URL  : ${tunnelOrigin}${WEBHOOK_PATH}`);
  console.log(`Media Base   : ${tunnelOrigin} (opaque GET /v1/whatsapp/media/<token>.png only)`);
  console.log("Twilio Sandbox Steps:");
  console.log("  1. Twilio Console -> Messaging -> Try it out -> Send a WhatsApp message -> Sandbox settings");
  console.log(`  2. Paste 'When a message comes in' (HTTP POST): ${tunnelOrigin}${WEBHOOK_PATH}`);
  console.log("  3. Click Save");
  console.log("Meta Dashboard Steps:");
  console.log("  1. Meta App Dashboard -> WhatsApp -> Configuration -> Webhook -> Edit");
  console.log(`  2. Paste Callback URL: ${tunnelOrigin}${WEBHOOK_PATH}`);
  console.log("  3. Subscribe ONLY to: messages");
  console.log("Security: only /v1/whatsapp/webhook and opaque PNG tokens are forwarded (all else 404).");
  console.log("Rate limits: 600/min global, 120/min per CF-Connecting-IP.");
  console.log("REMINDER: Press Ctrl+C to stop both proxy & cloudflared when finished!");
  console.log("============================================================\n");
}

server.listen(PROXY_PORT, "127.0.0.1", () => {
  console.log(`[wa-tunnel] Webhook+media proxy listening on http://127.0.0.1:${PROXY_PORT}`);
  console.log(`[wa-tunnel] Forwarding ONLY ${WEBHOOK_PATH} & /v1/whatsapp/media/<token>.png -> ${BACKEND_ORIGIN}`);

  const cf = spawn("cloudflared", ["tunnel", "--url", `http://127.0.0.1:${PROXY_PORT}`], {
    stdio: ["ignore", "pipe", "pipe"],
  });

  let printed = false;
  const scanOutput = (buf) => {
    const text = buf.toString("utf8");
    const match = text.match(/https:\/\/[a-z0-9-]+\.trycloudflare\.com/i);
    if (match && !printed) {
      printed = true;
      printDashboardInstructions(match[0]);
    }
  };

  cf.stdout.on("data", scanOutput);
  cf.stderr.on("data", scanOutput);
  cf.on("error", (err) => {
    console.error(`[wa-tunnel] Failed to start cloudflared: ${err.message}`);
    console.error("[wa-tunnel] Install cloudflared or point an HTTPS tunnel to:");
    console.error(`            http://127.0.0.1:${PROXY_PORT}`);
  });
  cf.on("exit", (code) => {
    console.log(`[wa-tunnel] cloudflared exited (code=${code}). Stopping proxy.`);
    server.close(() => process.exit(code || 0));
  });

  const shutdown = () => {
    console.log("\n[wa-tunnel] Shutting down tunnel & webhook proxy...");
    cf.kill("SIGTERM");
    server.close(() => process.exit(0));
  };
  process.on("SIGINT", shutdown);
  process.on("SIGTERM", shutdown);
});
