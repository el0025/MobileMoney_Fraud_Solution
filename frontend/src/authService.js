import axios from "axios";

const API_BASE_URL = process.env.REACT_APP_API_URL || "http://127.0.0.1:5000";

let accessToken = null;
let currentUser = null;
let currentRole = null;

const authHttp = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

function decodeBase64Url(value) {
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized.padEnd(Math.ceil(normalized.length / 4) * 4, "=");

  if (typeof window !== "undefined" && typeof window.atob === "function") {
    return window.atob(padded);
  }
  if (typeof atob === "function") {
    return atob(padded);
  }
  return "";
}

function decodeJwtPayload(token) {
  if (!token || typeof token !== "string") {
    return null;
  }

  const parts = token.split(".");
  if (parts.length !== 3) {
    return null;
  }

  try {
    return JSON.parse(decodeBase64Url(parts[1]));
  } catch (error) {
    return null;
  }
}

export function getAccessToken() {
  return accessToken;
}

export function getCurrentUser() {
  return currentUser || decodeJwtPayload(accessToken)?.email || null;
}

export function getCurrentRole() {
  return currentRole || decodeJwtPayload(accessToken)?.role || null;
}

export function getMustChangePassword() {
  const payload = decodeJwtPayload(accessToken);
  return Boolean(payload?.must_change_password);
}

export function isAuthenticated() {
  const payload = decodeJwtPayload(accessToken);
  return Boolean(payload?.exp) && payload.exp * 1000 > Date.now();
}

export function saveAuthSession(session) {
  const token = session?.access_token || session?.accessToken;
  if (!token) {
    throw new Error("Access token missing from authentication response.");
  }

  const payload = decodeJwtPayload(token) || {};
  accessToken = token;
  currentUser = session.email || payload.email || session.user?.email || null;
  currentRole = session.role || payload.role || session.user?.role || null;
  const mustChangePassword = Boolean(
    session.mustChangePassword ??
      session.must_change_password ??
      session.user?.must_change_password ??
      payload.must_change_password
  );

  return {
    accessToken: token,
    email: currentUser,
    role: currentRole,
    mustChangePassword,
  };
}

export function clearAuthSession() {
  accessToken = null;
  currentUser = null;
  currentRole = null;
}

export async function login(email, password) {
  const response = await authHttp.post("/login", { email, password });
  if (response.data?.mfa_required) {
    return {
      mfaRequired: true,
      mfaToken: response.data.mfa_token,
    };
  }
  return saveAuthSession(response.data);
}

export async function verifyMfa(mfaToken, code) {
  const response = await authHttp.post("/login/mfa", {
    mfa_token: mfaToken,
    code,
  });
  return saveAuthSession(response.data);
}

export async function getOidcStatus() {
  const response = await authHttp.get("/auth/oidc/status");
  return Boolean(response.data?.enabled);
}

export function getOidcLoginUrl() {
  const baseUrl = API_BASE_URL.replace(/\/$/, "");
  return `${baseUrl}/auth/oidc/login`;
}

export async function refreshAccessToken() {
  const response = await authHttp.post("/refresh", {});
  return saveAuthSession(response.data);
}

export async function logout() {
  const token = getAccessToken();
  try {
    await authHttp.post(
      "/logout",
      {},
      {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      }
    );
  } finally {
    clearAuthSession();
  }
}

const authService = {
  getAccessToken,
  getCurrentUser,
  getCurrentRole,
  getMustChangePassword,
  isAuthenticated,
  saveAuthSession,
  clearAuthSession,
  login,
  verifyMfa,
  getOidcStatus,
  getOidcLoginUrl,
  refreshAccessToken,
  logout,
};

export default authService;
