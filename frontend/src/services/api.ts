import axios from 'axios';

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string) || '/api';

export const TOKEN_KEY = 'thermosight_access_token';

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 && !window.location.pathname.startsWith('/login') && !window.location.pathname.startsWith('/register')) {
      localStorage.removeItem(TOKEN_KEY);
      window.location.href = '/login';
    }
    return Promise.reject(err);
  }
);

export function getAuthMediaUrl(path: string): string {
  const token = localStorage.getItem(TOKEN_KEY) || '';
  const sep = path.includes('?') ? '&' : '?';
  return `${API_BASE_URL}${path}${sep}token=${encodeURIComponent(token)}`;
}

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
      return detail.map((d) => `${d.loc?.slice(-1)?.[0] ?? 'field'}: ${d.msg}`).join('; ');
    }
    return err.message || 'Request failed.';
  }
  if (err instanceof Error) return err.message;
  return 'Unexpected error occurred.';
}
