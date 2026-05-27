/**
 * Vite dev-сервер и прокси /api → FastAPI.
 *
 * Продакшен: этот proxy не используется — nginx/ingress должен:
 * - проксировать /api на бэкенд;
 * - пробрасывать Set-Cookie (Path=/api, Secure, SameSite=None при HTTPS);
 * - передавать X-Forwarded-Proto / Origin (как xfwd ниже).
 */
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";
import type { IncomingMessage } from "node:http";

/**
 * Браузер на localhost не принимает cookie с Domain бэкенда;
 * ngrok HTTPS требует Secure + SameSite=None вместо Lax.
 */
function normalizeSetCookieHeader(
  raw: string | string[] | undefined,
  clientReq: IncomingMessage,
): string[] | undefined {
  if (!raw) return undefined;
  const list = Array.isArray(raw) ? raw : [raw];
  const clientHttps =
    clientReq.headers["x-forwarded-proto"] === "https" ||
    (typeof clientReq.headers.referer === "string" && clientReq.headers.referer.startsWith("https://"));

  return list.map((cookie) => {
    let next = cookie.replace(/;\s*domain=[^;]*/gi, "");
    if (!/;\s*path=/i.test(next)) {
      next += "; Path=/api";
    } else {
      next = next.replace(/;\s*path=[^;]*/i, "; Path=/api");
    }
    if (clientHttps && !/;\s*secure/i.test(next)) {
      next += "; Secure";
    }
    if (clientHttps && /;\s*samesite=lax/i.test(next)) {
      next = next.replace(/;\s*samesite=lax/i, "; SameSite=None");
    }
    return next;
  });
}

/** Публичный путь mini app в MAX: https://<домен>/miniapp/ */
const MINIAPP_BASE = "/miniapp/";

export default defineConfig({
  base: MINIAPP_BASE,
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    port: 5173,
    host: true,
    allowedHosts: true,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
        xfwd: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
        configure: (proxy) => {
          proxy.on("proxyReq", (proxyReq, incoming) => {
            for (const header of ["x-forwarded-proto", "x-forwarded-host", "x-forwarded-for", "origin", "referer"]) {
              const value = incoming.headers[header];
              if (value) {
                proxyReq.setHeader(header, value);
              }
            }
          });
          proxy.on("proxyRes", (proxyRes, req) => {
            const clientReq = req as IncomingMessage;
            const normalized = normalizeSetCookieHeader(proxyRes.headers["set-cookie"], clientReq);
            if (normalized) {
              proxyRes.headers["set-cookie"] = normalized;
            }
          });
        },
      },
    },
  },
});
