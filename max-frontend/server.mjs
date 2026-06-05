/**
 * Статика Vite с base=/miniapp/: файлы в dist/assets, URL — /miniapp/assets/…
 * SPA fallback для маршрутов React (/miniapp/auth и т.д.).
 */
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DIST = path.join(__dirname, "dist");
const BASE = "/miniapp";
const PORT = Number(process.env.PORT || 4173);

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".gif": "image/gif",
  ".svg": "image/svg+xml",
  ".ico": "image/x-icon",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
  ".webp": "image/webp",
  ".map": "application/json",
};

function pathnameFromUrl(reqUrl) {
  try {
    return new URL(reqUrl, "http://127.0.0.1").pathname;
  } catch {
    return "/";
  }
}

function resolveFile(urlPath) {
  const p = urlPath.replace(/\/+$/, "") || "/";

  if (p === BASE || p === `${BASE}/index.html`) {
    return path.join(DIST, "index.html");
  }

  if (p.startsWith(`${BASE}/`)) {
    const rel = p.slice(BASE.length);
    const candidate = path.join(DIST, rel);
    if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
      return candidate;
    }
    return path.join(DIST, "index.html");
  }

  const rootCandidate = path.join(DIST, p === "/" ? "index.html" : p.replace(/^\//, ""));
  if (fs.existsSync(rootCandidate) && fs.statSync(rootCandidate).isFile()) {
    return rootCandidate;
  }

  return null;
}

function send(res, status, body, headers = {}) {
  res.writeHead(status, headers);
  res.end(body);
}

const server = http.createServer((req, res) => {
  if (req.method !== "GET" && req.method !== "HEAD") {
    send(res, 405, "Method Not Allowed");
    return;
  }

  const file = resolveFile(pathnameFromUrl(req.url ?? "/"));
  if (!file) {
    send(res, 404, "Not Found");
    return;
  }

  fs.readFile(file, (err, data) => {
    if (err) {
      send(res, 500, "Internal Server Error");
      return;
    }
    const ext = path.extname(file);
    const type = MIME[ext] ?? "application/octet-stream";
    if (req.method === "HEAD") {
      send(res, 200, "", { "Content-Type": type, "Content-Length": String(data.length) });
      return;
    }
    send(res, 200, data, { "Content-Type": type, "Cache-Control": ext === ".html" ? "no-cache" : "public, max-age=31536000, immutable" });
  });
});

server.listen(PORT, "0.0.0.0", () => {
  console.log(`frontend static server listening on :${PORT}, base ${BASE}`);
});
