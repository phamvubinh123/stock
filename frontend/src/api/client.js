/**
 * Centralized API client with cookie + token auth and automatic 429 retry support.
 */

const TOKEN_KEY = "stock_hub_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || "";
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export async function apiFetch(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  const token = getToken();
  if (token) headers["X-Token"] = token;

  const res = await fetch(path, {
    credentials: "include",
    ...options,
    headers,
    body: options.body && typeof options.body !== "string" ? JSON.stringify(options.body) : options.body,
  });

  if (res.status === 429) {
    const data = await res.json().catch(() => ({}));
    const err = new Error(`Nguồn dữ liệu tạm giới hạn, vui lòng thử lại sau ${data.retry_after || 15}s`);
    err.status = 429;
    err.retryAfter = data.retry_after || 15;
    throw err;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.detail || data.message || `HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  // Auth
  me: () => apiFetch("/api/auth/me"),
  login: (username, pin) => apiFetch("/api/auth/login", { method: "POST", body: { username, pin } }),
  register: (username, pin) => apiFetch("/api/auth/register", { method: "POST", body: { username, pin } }),
  logout: () => apiFetch("/api/auth/logout", { method: "POST" }),

  // Companies
  listCompanies: (status = "") => apiFetch(`/api/companies${status ? `?status=${status}` : ""}`),
  upsertCompany: (payload) => apiFetch("/api/companies", { method: "POST", body: payload }),
  getCompany: (ticker) => apiFetch(`/api/companies/${ticker}`),
  deleteCompany: (ticker) => apiFetch(`/api/companies/${ticker}`, { method: "DELETE" }),
  addNote: (ticker, payload) => apiFetch(`/api/companies/${ticker}/notes`, { method: "POST", body: payload }),
  deleteNote: (ticker, noteId) => apiFetch(`/api/companies/${ticker}/notes/${noteId}`, { method: "DELETE" }),

  // Trades & Portfolio
  listTrades: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return apiFetch(`/api/trades${qs ? `?${qs}` : ""}`);
  },
  createTrade: (payload) => apiFetch("/api/trades", { method: "POST", body: payload }),
  updateTrade: (id, payload) => apiFetch(`/api/trades/${id}`, { method: "PUT", body: payload }),
  deleteTrade: (id) => apiFetch(`/api/trades/${id}`, { method: "DELETE" }),
  portfolioOverview: (refresh = false) => apiFetch(`/api/portfolio/overview${refresh ? "?refresh_prices=true" : ""}`),

  // Market Data
  fundamental: (ticker, refresh = false) =>
    apiFetch(`/api/market/fundamental/${ticker}?n=5${refresh ? "&refresh=true" : ""}`),
  technical: (ticker, period = 120, refresh = false) =>
    apiFetch(`/api/market/technical/${ticker}?period=${period}${refresh ? "&refresh=true" : ""}`),
  price: (ticker, refresh = false) =>
    apiFetch(`/api/market/price/${ticker}${refresh ? "?refresh=true" : ""}`),

  // AI
  aiReport: (ticker) => apiFetch(`/api/ai/report/${ticker}`, { method: "POST" }),

  // Tools & Alerts
  calcAvgPrice: (payload) => apiFetch("/api/calc/avg-price", { method: "POST", body: payload }),
  calcDaoHang: (payload) => apiFetch("/api/calc/dao-hang", { method: "POST", body: payload }),
  calcHistory: () => apiFetch("/api/calc/history"),
  deleteCalcHistory: (id) => apiFetch(`/api/calc/history/${id}`, { method: "DELETE" }),
  listAlerts: () => apiFetch("/api/alerts"),
  createAlert: (payload) => apiFetch("/api/alerts", { method: "POST", body: payload }),
  deleteAlert: (id) => apiFetch(`/api/alerts/${id}`, { method: "DELETE" }),
};
