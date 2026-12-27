export type ApiError = { status: number; title?: string; detail?: string; code?: string; errors?: any[]; [k: string]: any };

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const m = document.cookie.match(new RegExp("(?:^|; )" + name.replace(/([.$?*|{}()\[\]\\/+^])/g, "\\$1") + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : null;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method || "GET").toUpperCase();
  const headers = new Headers(init.headers || {});
  if (!headers.has("Accept")) headers.set("Accept", "application/json");
  const isForm = typeof FormData !== "undefined" && init.body instanceof FormData;
  if (init.body && !isForm && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    // ensure CSRF cookie exists
    if (!getCookie("ophion_csrf")) {
      await fetch("/api/v1/auth/csrf", { credentials: "include" }).catch(() => null);
    }
    const csrf = getCookie("ophion_csrf");
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }
  const res = await fetch(path, { ...init, headers, credentials: "include" });
  const text = await res.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const err: ApiError = { status: res.status, ...(typeof data === "object" && data ? data : { detail: String(data) }) };
    throw err;
  }
  return data as T;
}

export async function getMe() {
  try { return await api<any>("/api/v1/auth/me"); } catch { return null; }
}

export function fmtDate(v?: string | null) {
  if (!v) return "—";
  const d = new Date(v);
  if (Number.isNaN(d.getTime())) return v;
  return d.toLocaleString();
}

export function statusTone(status: string) {
  const s = (status || "").toLowerCase();
  if (["available", "active", "passed", "submitted", "success", "configured"].includes(s)) return "text-accent border-accent/30 bg-accent/5";
  if (["running", "starting"].includes(s)) return "text-accent2 border-accent2/30 bg-accent2/5";
  if (["failed", "blocked", "suspended", "unavailable", "expired"].includes(s)) return "text-danger border-danger/30 bg-danger/5";
  if (["draft", "planned", "catalog_only", "not_connected", "disabled", "stopped", "not_evaluated", "in_progress"].includes(s)) return "text-warn border-warn/30 bg-warn/5";
  return "text-muted border-line bg-white/5";
}
