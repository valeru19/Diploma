/**
 * Декодирует payload JWT без проверки подписи (достаточно для чтения `sub` на клиенте).
 */
export function decodeJwtPayload(token: string): Record<string, unknown> | null {
  const parts = token.split(".");
  if (parts.length !== 3 || !parts[1]) {
    return null;
  }
  const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
  const pad = base64.length % 4 === 0 ? "" : "=".repeat(4 - (base64.length % 4));
  try {
    const json = atob(base64 + pad);
    return JSON.parse(json) as Record<string, unknown>;
  } catch {
    return null;
  }
}

export function readUserPrimaryKeyFromAccessToken(token: string | null): number | null {
  if (!token) {
    return null;
  }
  const payload = decodeJwtPayload(token);
  const sub = payload?.sub;
  if (typeof sub === "string") {
    const n = Number.parseInt(sub, 10);
    return Number.isFinite(n) ? n : null;
  }
  if (typeof sub === "number" && Number.isFinite(sub)) {
    return sub;
  }
  return null;
}
