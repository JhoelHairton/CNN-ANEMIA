// Cliente del backend de provenance (OE7) con auth JWT (plataforma completa, ADR 0018).
// Rutas del mismo origen (proxy de Vite -> :8000). El token se guarda en localStorage y se adjunta
// como Bearer; un 401 limpia la sesión y dispara el handler (volver al login).

const TOKEN_KEY = "anemia_token";
let onUnauthorized = null;

export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}
export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(t) {
  localStorage.setItem(TOKEN_KEY, t);
}
export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

async function request(path, { method = "GET", body, auth = true } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (auth && token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (res.status === 401 && auth) {
    clearToken();
    if (onUnauthorized) onUnauthorized();
    throw new Error("Sesión expirada. Inicia sesión de nuevo.");
  }
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const j = await res.json();
      if (j && j.detail) detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch {
      /* sin cuerpo JSON */
    }
    throw new Error(detail);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  // auth
  login: (username, password) =>
    request("/api/auth/login", { method: "POST", body: { username, password }, auth: false }),
  me: () => request("/api/auth/me"),
  changePassword: (current, next) =>
    request("/api/auth/change-password", { method: "POST", body: { current_password: current, new_password: next } }),

  // sistema
  version: () => request("/version", { auth: false }),

  // provenance (lectura: supervisor+)
  stats: () => request("/api/stats"),
  summary: () => request("/api/summary"), // agregado en 1 request (remedia el N+1)
  geo: () => request("/api/geo"),
  devices: () => request("/api/devices"),
  chain: (id) => request(`/api/provenance/${encodeURIComponent(id)}`),
  verify: (id) => request(`/api/provenance/${encodeURIComponent(id)}/verify`),
  fhir: (id, idx) => request(`/api/provenance/${encodeURIComponent(id)}/${idx}/fhir`),

  // usuarios (admin)
  listUsers: () => request("/api/users"),
  createUser: (u) => request("/api/users", { method: "POST", body: u }),
  updateUser: (id, u) => request(`/api/users/${id}`, { method: "PATCH", body: u }),
  deleteUser: (id) => request(`/api/users/${id}`, { method: "DELETE" }),
};
