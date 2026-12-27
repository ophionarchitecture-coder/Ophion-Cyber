export type ApiError = { status: number; title?: string; detail?: string; code?: string; errors?: any[]; [k: string]: any };

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || "").replace(/\/$/, "");
let csrfTokenMemory: string | null = null;

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const m = document.cookie.match(new RegExp("(?:^|; )" + name.replace(/([.$?*|{}()\[\]\\/+^])/g, "\\$1") + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : null;
}

function apiUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) return path;
  return `${API_BASE}${path}`;
}

export function setCsrfToken(token: string | null) {
  csrfTokenMemory = token;
}

export async function ensureCsrf(): Promise<string | null> {
  const cookieToken = getCookie("ophion_csrf");
  if (cookieToken) {
    csrfTokenMemory = cookieToken;
    return cookieToken;
  }
  if (csrfTokenMemory) return csrfTokenMemory;
  try {
    const res = await fetch(apiUrl("/api/v1/auth/csrf"), { credentials: "include", headers: { Accept: "application/json" } });
    if (res.ok) {
      const data = await res.json();
      if (data?.csrf_token) {
        csrfTokenMemory = data.csrf_token;
        return csrfTokenMemory;
      }
    }
  } catch {
    // ignore; mutation will fail with CSRF error if needed
  }
  return csrfTokenMemory;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method || "GET").toUpperCase();
  const headers = new Headers(init.headers || {});
  if (!headers.has("Accept")) headers.set("Accept", "application/json");
  const isForm = typeof FormData !== "undefined" && init.body instanceof FormData;
  if (init.body && !isForm && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrf = (await ensureCsrf()) || getCookie("ophion_csrf");
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }
  const res = await fetch(apiUrl(path), { ...init, method, headers, credentials: "include" });
  const text = await res.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const err: ApiError = (data && typeof data === "object") ? { status: res.status, ...data } : { status: res.status, detail: String(data || res.statusText) };
    throw err;
  }
  // capture csrf token from auth responses when present
  if (data && typeof data === "object" && typeof data.csrf_token === "string") {
    csrfTokenMemory = data.csrf_token;
  }
  return data as T;
}

export function fmtDate(iso?: string | null) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

export function statusTone(status: string) {
  const s = (status || "").toLowerCase();
  if (["approved", "pass", "passed", "active", "available", "submitted", "running", "stopped", "completed"].includes(s)) return "text-accent border-accent/30 bg-accent/5";
  if (["pending", "draft", "in_progress", "starting", "queued", "provisioning"].includes(s)) return "text-warn border-warn/30 bg-warn/5";
  if (["fail", "failed", "rejected", "blocked", "suspended", "expired", "error", "unavailable"].includes(s)) return "text-danger border-danger/30 bg-danger/5";
  return "text-muted border-line bg-panel/50";
}
