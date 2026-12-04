import axios from "axios";

const API_BASE_URL = process.env.REACT_APP_API_URL || "http://127.0.0.1:5000";

const STORAGE_KEYS = {
  accessToken: "access_token",
  refreshToken: "refresh_token",
  user: "user",
  role: "role",
};

const authHttp = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

function getStorage() {
  if (typeof window === "undefined" || !window.localStorage) {
    return null;
  }

  return window.localStorage;
}

function getStorageValue(key) {
  const storage = getStorage();
  return storage ? storage.getItem(key) : null;
}

function setStorageValue(key, value) {
  const storage = getStorage();

  if (!storage || value === undefined || value === null) {
    return;
  }

  storage.setItem(key, value);
}

function removeStorageValue(key) {
  const storage = getStorage();

  if (!storage) {
    return;
  }

  storage.removeItem(key);
}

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
    const decoded = decodeBase64Url(parts[1]);
    const jsonPayload = decodeURIComponent(
      decoded
        .split("")
        .map((char) => `%${char.charCodeAt(0).toString(16).padStart(2, "0")}`)
        .join("")
    );

    return JSON.parse(jsonPayload);
  } catch (error) {
    try {
      return JSON.parse(decodeBase64Url(parts[1]));
    } catch {
      return null;
    }
  }
}

export function getAccessToken() {
  return getStorageValue(STORAGE_KEYS.accessToken);
}

export function getRefreshToken() {
  return getStorageValue(STORAGE_KEYS.refreshToken);
}

export function getTokenPayload(token = getAccessToken()) {
  return decodeJwtPayload(token);
}

export function getCurrentUser() {
  const payload = getTokenPayload();
  return payload?.email || getStorageValue(STORAGE_KEYS.user);
}

export function getCurrentRole() {
  const payload = getTokenPayload();
  return payload?.role || getStorageValue(STORAGE_KEYS.role);
}

export function isTokenExpired(token = getAccessToken()) {
  const payload = getTokenPayload(token);

  if (!payload?.exp) {
    return true;
  }

  return payload.exp * 1000 <= Date.now();
}

export function isAuthenticated() {
  const token = getAccessToken();
  return Boolean(token) && !isTokenExpired(token);
}

export function saveAuthSession(session) {
  const accessToken = session?.access_token || session?.accessToken;
  const refreshToken = session?.refresh_token || session?.refreshToken;

  if (!accessToken) {
    throw new Error("Access token missing from authentication response.");
  }

  const payload = decodeJwtPayload(accessToken) || {};

  setStorageValue(STORAGE_KEYS.accessToken, accessToken);

  if (refreshToken) {
    setStorageValue(STORAGE_KEYS.refreshToken, refreshToken);
  }

  if (payload.email) {
    setStorageValue(STORAGE_KEYS.user, payload.email);
  }

  if (payload.role) {
    setStorageValue(STORAGE_KEYS.role, payload.role);
  }

  return {
    accessToken,
    refreshToken,
    email: payload.email || null,
    role: payload.role || null,
  };
}

export function clearAuthSession() {
  removeStorageValue(STORAGE_KEYS.accessToken);
  removeStorageValue(STORAGE_KEYS.refreshToken);
  removeStorageValue(STORAGE_KEYS.user);
  removeStorageValue(STORAGE_KEYS.role);
}

export async function login(emailOrCredentials, password) {
  const credentials =
    typeof emailOrCredentials === "object"
      ? emailOrCredentials
      : { email: emailOrCredentials, password };

  const response = await authHttp.post("/login", {
    email: credentials.email,
    password: credentials.password,
  });

  return saveAuthSession(response.data);
}

export async function refreshAccessToken() {
  const refreshToken = getRefreshToken();

  if (!refreshToken) {
    clearAuthSession();
    throw new Error("Refresh token missing.");
  }

  try {
    const response = await authHttp.post("/refresh", {
      refresh_token: refreshToken,
    });

    return saveAuthSession({
      access_token: response.data?.access_token,
      refresh_token: refreshToken,
    });
  } catch (error) {
    clearAuthSession();
    throw error;
  }
}

export async function logout() {
  const token = getAccessToken();

  try {
    if (token) {
      await authHttp.post(
        "/logout",
        {},
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );
    }
  } finally {
    clearAuthSession();
  }
}

const authService = {
  getAccessToken,
  getRefreshToken,
  getTokenPayload,
  getCurrentUser,
  getCurrentRole,
  isTokenExpired,
  isAuthenticated,
  saveAuthSession,
  clearAuthSession,
  login,
  refreshAccessToken,
  logout,
};

export default authService;
