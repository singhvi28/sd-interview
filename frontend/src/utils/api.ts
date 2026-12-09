const rawBaseUrl = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');

// Normalize bare hostnames (e.g. from Render Blueprint host properties) to HTTPS
const API_BASE_URL =
  rawBaseUrl && !/^https?:\/\//i.test(rawBaseUrl) ? `https://${rawBaseUrl}` : rawBaseUrl;

/**
 * Resolves an HTTP API path against VITE_API_BASE_URL (or relative path for same-origin/Vite proxy).
 */
export function getApiUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return API_BASE_URL ? `${API_BASE_URL}${normalizedPath}` : normalizedPath;
}

/**
 * Resolves a WebSocket path against VITE_API_BASE_URL (upgrading http/https to ws/wss),
 * or against window.location.host when running same-origin.
 */
export function getWebSocketUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  if (API_BASE_URL) {
    const wsBase = API_BASE_URL.replace(/^http(s?):\/\//i, (_: string, isHttps: string) =>
      isHttps ? 'wss://' : 'ws://'
    );
    return `${wsBase}${normalizedPath}`;
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${protocol}//${window.location.host}${normalizedPath}`;
}
