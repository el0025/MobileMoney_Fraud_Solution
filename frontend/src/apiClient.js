import axios from "axios";
import {
  getAccessToken,
  refreshAccessToken,
  clearAuthSession,
} from "./authService";

const API_BASE_URL = process.env.REACT_APP_API_URL || "http://127.0.0.1:5000";
const API_KEY = process.env.REACT_APP_API_KEY || "";

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

let refreshPromise = null;

const REFRESHABLE_AUTH_ERRORS = new Set([
  "Token manquant",
  "Token vide",
  "Token expir\u00e9",
  "Token invalide",
]);

function setHeader(headers, name, value) {
  if (!value) {
    return;
  }

  if (headers && typeof headers.set === "function") {
    headers.set(name, value);
    return;
  }

  headers[name] = value;
}

apiClient.interceptors.request.use((config) => {
  config.headers = config.headers || {};

  const accessToken = getAccessToken();

  setHeader(config.headers, "Authorization", accessToken ? `Bearer ${accessToken}` : null);
  setHeader(config.headers, "x-api-key", API_KEY || null);

  return config;
});

async function getRefreshedSession() {
  if (!refreshPromise) {
    refreshPromise = refreshAccessToken().finally(() => {
      refreshPromise = null;
    });
  }

  return refreshPromise;
}

function shouldRefreshAccessToken(error) {
  return (
    error.response?.status === 401 &&
    REFRESHABLE_AUTH_ERRORS.has(error.response?.data?.error)
  );
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    if (!originalRequest || !shouldRefreshAccessToken(error)) {
      return Promise.reject(error);
    }

    if (originalRequest._retry) {
      clearAuthSession();
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      const session = await getRefreshedSession();
      originalRequest.headers = originalRequest.headers || {};

      setHeader(
        originalRequest.headers,
        "Authorization",
        session.accessToken ? `Bearer ${session.accessToken}` : null
      );

      return apiClient(originalRequest);
    } catch (refreshError) {
      clearAuthSession();
      return Promise.reject(refreshError);
    }
  }
);

export default apiClient;
