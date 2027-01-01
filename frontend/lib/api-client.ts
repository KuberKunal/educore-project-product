/**
 * EduCore Next.js Client - API Client Gateway
 * Supports JSON, FormData uploads, authenticated Blob downloads, HttpOnly cookies, and typed errors.
 */

import { getBackendUrl } from './api-keys';

export interface RequestOptions extends RequestInit {
  tenantUid?: string;
  timeoutMs?: number;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function parseError(response: Response): Promise<string> {
  const errorBody = await response.json().catch(() => ({}));
  if (typeof errorBody.detail === 'string') return errorBody.detail;
  if (Array.isArray(errorBody.detail)) {
    const msgs = errorBody.detail
      .map((e: { msg?: string }) => e.msg)
      .filter(Boolean)
      .join('; ');
    if (msgs) return msgs;
  }
  return `Request failed (${response.status})`;
}

async function request<T = unknown>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const baseUrl = getBackendUrl();
  const path = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const url = `${baseUrl}${path}`;

  const headers = new Headers(options.headers || {});
  if (!headers.has('Content-Type') && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }
  if (options.tenantUid) {
    headers.set('X-School-Tenant', options.tenantUid);
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), options.timeoutMs ?? 20000);

  try {
    const response = await fetch(url, {
      ...options,
      headers,
      credentials: 'include',
      signal: options.signal ?? controller.signal,
    });

    if (!response.ok) {
      throw new ApiError(response.status, await parseError(response));
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return (await response.json()) as T;
  } finally {
    clearTimeout(timeout);
  }
}

async function downloadFile(endpoint: string, fallbackFilename: string, options: RequestOptions = {}): Promise<void> {
  const baseUrl = getBackendUrl();
  const path = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const url = `${baseUrl}${path}`;

  const headers = new Headers(options.headers || {});
  if (options.tenantUid) {
    headers.set('X-School-Tenant', options.tenantUid);
  }

  const response = await fetch(url, {
    method: 'GET',
    headers,
    credentials: 'include',
  });

  if (!response.ok) {
    throw new ApiError(response.status, await parseError(response));
  }

  const blob = await response.blob();
  const disp = response.headers.get('content-disposition') || '';
  const match = disp.match(/filename="?([^"]+)"?/i);
  const filename = match?.[1] || fallbackFilename;

  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}

export const apiClient = {
  get: <T = unknown>(endpoint: string, options?: RequestOptions) =>
    request<T>(endpoint, { ...options, method: 'GET' }),
  post: <T = unknown>(endpoint: string, body?: unknown, options?: RequestOptions) =>
    request<T>(endpoint, {
      ...options,
      method: 'POST',
      body: body instanceof FormData ? body : JSON.stringify(body ?? {}),
    }),
  put: <T = unknown>(endpoint: string, body?: unknown, options?: RequestOptions) =>
    request<T>(endpoint, {
      ...options,
      method: 'PUT',
      body: body instanceof FormData ? body : JSON.stringify(body ?? {}),
    }),
  patch: <T = unknown>(endpoint: string, body?: unknown, options?: RequestOptions) =>
    request<T>(endpoint, {
      ...options,
      method: 'PATCH',
      body: body instanceof FormData ? body : JSON.stringify(body ?? {}),
    }),
  delete: <T = unknown>(endpoint: string, options?: RequestOptions) =>
    request<T>(endpoint, { ...options, method: 'DELETE' }),
  downloadFile,
};
