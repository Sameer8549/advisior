#!/usr/bin/env node
/**
 * Temporary token-gated LAN preview server for phone testing (Item 6).
 *
 * Security guarantees:
 * - Binds to 0.0.0.0 only while explicitly run by the user (stop with Ctrl+C).
 * - Requires a random one-time `?code=<token>` query param on first visit.
 * - Redeems the one-time code via timingSafeEqual into an HttpOnly SameSite=Lax cookie.
 * - Proxies /v1, /health, /ready to local backend (127.0.0.1:8000) WITHOUT disabling rate limits.
 * - Logs provider-facing endpoint calls so you can track credit use during the session.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DIST_DIR = path.resolve(__dirname, "../frontend/dist");
const PORT = Number(process.env.PREVIEW_PORT || 4173);
const BACKEND_ORIGIN = process.env.VITE_API_PROXY_TARGET || "http://127.0.0.1:8000";
const COOKIE_NAME = "advisior_preview_auth";

const ONE_TIME_CODE = crypto.randomBytes(18).toString("base64url");
const SESSION_TOKEN = crypto.randomBytes(24).toString("base64url");
let codeRedeemed = false;
let providerCallCount = 0;

const PROVIDER_PREFIXES = [
  "/v1/ask",
  "/v1/voice/",
  "/v1/understand",
  "/v1/soil-card/parse",
  "/v1/insights",
  "/v1/mandi/",
  "/v1/weather",
  "/v1/outlook",
];

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".woff2": "font/woff2",
  ".woff": "font/woff",
  ".webmanifest": "application/manifest+json",
  ".wasm": "application/wasm",
};

function safeEqual(a, b) {
  const ba = Buffer.from(String(a));
  const bb = Buffer.from(String(b));
  if (ba.length !== bb.length) return false;
  return crypto.timingSafeEqual(ba, bb);
}

function getCookie(req, name) {
  const raw = req.headers.cookie || "";
  for (const part of raw.split(";")) {
    const idx = part.indexOf("=");
    if (idx === -1) continue;
    const k = part.slice(0, idx).trim();
    if (k === name) return decodeURIComponent(part.slice(idx + 1).trim());
  }
  return "";
}

function isAuthed(req) {
  return safeEqual(getCookie(req, COOKIE_NAME), SESSION_TOKEN);
}

function getLanIp() {
  for (const list of Object.values(os.networkInterfaces())) {
    for (const iface of list || []) {
      if (iface.family === "IPv4" && !iface.internal && !iface.address.startsWith("169.254.")) {
        return iface.address;
      }
    }
  }
  return "127.0.0.1";
}

function proxyToBackend(req, res, pathnameAndSearch) {
  const target = new URL(pathnameAndSearch, BACKEND_ORIGIN);
  const isProviderPath = PROVIDER_PREFIXES.some((p) => target.pathname.startsWith(p));
  const upstreamReq = http.request(
    {
      hostname: target.hostname,
      port: target.port || 80,
      path: `${target.pathname}${target.search}`,
      method: req.method,
      headers: {
        ...req.headers,
        host: target.host,
      },
    },
    (upstreamRes) => {
      if (isProviderPath) {
        providerCallCount += 1;
        console.log(
          `[PHONE-SESSION] ${new Date().toISOString()} ${req.method} ${target.pathname} -> ${upstreamRes.statusCode} (provider_calls=${providerCallCount})`,
        );
      }
      res.writeHead(upstreamRes.statusCode || 502, upstreamRes.headers);
      upstreamRes.pipe(res);
    },
  );
  upstreamReq.on("error", (err) => {
    console.error(`[PHONE-SESSION] upstream error: ${err.message}`);
    if (!res.headersSent) {
      res.writeHead(502, { "content-type": "application/json" });
    }
    res.end(JSON.stringify({ detail: "Local backend unavailable" }));
  });
  req.pipe(upstreamReq);
}

if (!fs.existsSync(path.join(DIST_DIR, "index.html"))) {
  console.error("Missing frontend/dist/index.html. Run `pnpm --dir frontend build` first.");
  process.exit(1);
}

const server = http.createServer((req, res) => {
  const reqUrl = new URL(req.url || "/", `http://${req.headers.host || "localhost"}`);

  // One-time code redemption
  const code = reqUrl.searchParams.get("code");
  if (code) {
    if (!codeRedeemed && safeEqual(code, ONE_TIME_CODE)) {
      codeRedeemed = true;
      res.writeHead(302, {
        "set-cookie": `${COOKIE_NAME}=${encodeURIComponent(SESSION_TOKEN)}; HttpOnly; SameSite=Lax; Path=/`,
        location: "/",
        "cache-control": "no-store",
      });
      res.end();
      console.log("[PHONE-SESSION] One-time access code redeemed. Session cookie issued.");
      return;
    }
    res.writeHead(403, { "content-type": "text/plain; charset=utf-8" });
    res.end("Access code invalid or already used.");
    return;
  }

  if (!isAuthed(req)) {
    res.writeHead(401, {
      "content-type": "text/plain; charset=utf-8",
      "cache-control": "no-store",
    });
    res.end("Unauthorized. Open the one-time ?code= link printed in the terminal.");
    return;
  }

  if (
    reqUrl.pathname.startsWith("/v1/") ||
    reqUrl.pathname === "/health" ||
    reqUrl.pathname === "/ready"
  ) {
    proxyToBackend(req, res, `${reqUrl.pathname}${reqUrl.search}`);
    return;
  }

  // Serve built static assets from frontend/dist safely (no path traversal)
  const safePath = path.normalize(reqUrl.pathname).replace(/^(\.\.[/\\])+/, "");
  let filePath = path.join(DIST_DIR, safePath === "/" ? "index.html" : safePath);
  if (!filePath.startsWith(DIST_DIR)) {
    res.writeHead(403);
    res.end("Forbidden");
    return;
  }
  if (!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
    filePath = path.join(DIST_DIR, "index.html");
  }
  const ext = path.extname(filePath).toLowerCase();
  res.writeHead(200, {
    "content-type": MIME[ext] || "application/octet-stream",
    "cache-control": ext === ".html" ? "no-store" : "private, max-age=300",
  });
  fs.createReadStream(filePath).pipe(res);
});

server.listen(PORT, "0.0.0.0", () => {
  const lanIp = getLanIp();
  console.log("============================================================");
  console.log("Temporary Token-Gated Phone Preview");
  console.log(`One-time phone URL: http://${lanIp}:${PORT}/?code=${ONE_TIME_CODE}`);
  console.log(`Proxying /v1 -> ${BACKEND_ORIGIN} (rate limits remain active)`);
  console.log("Provider-facing calls will be logged with running count.");
  console.log("Plain HTTP note: no SW, mic, camera, or geolocation.");
  console.log("For HTTPS phone testing, run: cloudflared tunnel --url http://127.0.0.1:" + PORT);
  console.log("REMINDER: Press Ctrl+C to stop this preview when finished!");
  console.log("============================================================");
});
