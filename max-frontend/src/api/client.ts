/**
 * Общий HTTP-клиент (axios) для REST бэкенда.
 *
 * - `baseURL`: из `VITE_API_BASE_URL` или прокси `/api` в dev.
 * - `setAccessToken`: выставляет Bearer для всех запросов (см. `AuthContext`).
 */
import axios, { AxiosInstance } from "axios";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api";

let accessToken: string | null = null;

export const apiClient: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 15_000,
});

apiClient.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }
  return config;
});

export function setAccessToken(token: string | null): void {
  accessToken = token;
}
