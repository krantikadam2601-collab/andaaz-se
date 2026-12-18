/**
 * Base API configuration.
 * Keep the backend URL configurable via VITE_API_BASE_URL.
 * Do not invent final production endpoint URLs before backend team agreement.
 */

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '');

export const IS_MOCK_MODE = API_BASE_URL.length === 0;

export class ApiError extends Error {
  status: number;
  constructor(message: string, status = 0) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  if (!API_BASE_URL) {
    throw new ApiError('Backend base URL (VITE_API_BASE_URL) is not configured. Using mock mode.');
  }
  const url = `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
  const response = await fetch(url, init);
  if (!response.ok) {
    throw new ApiError(`Request failed with status ${response.status}`, response.status);
  }
  return (await response.json()) as T;
}
