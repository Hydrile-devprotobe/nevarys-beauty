// Client HTTP de l'API NÉVARYS : jeton en Bearer (jamais dans l'URL), délai maximal, erreurs typées, détection hors
// connexion et version de l'application en en-tête. Module pur (aucune dépendance React Native), testé sous Node.
import { delais } from './delais.ts';

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly fields: string[];
  readonly details: Record<string, string>;
  readonly offline: boolean;
  /** Attente demandée par le serveur (Retry-After, en secondes), ou null. */
  readonly retryAfter: number | null;
  constructor(status: number, code: string, message = '', extra: { fields?: string[]; details?: Record<string, string>; offline?: boolean; retryAfter?: number | null } = {}) {
    super(message || code);
    this.status = status;
    this.code = code;
    this.fields = extra.fields ?? [];
    this.details = extra.details ?? {};
    this.offline = extra.offline ?? false;
    this.retryAfter = extra.retryAfter ?? null;
  }
  /** Jeton absent, expiré ou révoqué : l'application renvoie vers la connexion. */
  get unauthorized() { return this.status === 401; }
  /** Aucune réponse : coupure réseau, délai dépassé ou serveur injoignable. Un 503 « limit_unavailable » est une
   *  réponse du serveur (protection indisponible, E02-A V02) : il n'est pas un défaut de connexion. */
  get unreachable() { return this.offline || this.status === 0 || (this.status >= 502 && this.code !== 'limit_unavailable'); }
}

export type HttpOptions = {
  /** Racine du serveur BEAUTY (sans `/api`). */
  baseUrl: string;
  token?: () => string | null;
  appVersion?: string;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
  onUnauthorized?: () => void;
};
export type Http = ReturnType<typeof createHttp>;
type Query = Record<string, string | number | boolean | undefined | null>;

export function withQuery(path: string, query?: Query) {
  if (!query) return path;
  const parts = Object.entries(query)
    .filter(([, v]) => v !== undefined && v !== null && v !== '' && v !== false)
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v === true ? '1' : String(v))}`);
  return parts.length ? `${path}?${parts.join('&')}` : path;
}

/** Retry-After en secondes : on ignore une valeur illisible et on borne à une heure. */
const attente = (v: string | null | undefined) => v && /^\d{1,6}$/.test(v) ? Math.min(3600, Number(v)) : null;

export function createHttp(options: HttpOptions) {
  const root = options.baseUrl.replace(/\/+$/, '').replace(/\/api$/, '');
  const fetchImpl = options.fetchImpl ?? fetch;

  async function raw(method: string, path: string, body?: unknown, extra: { headers?: Record<string, string>; anonymous?: boolean } = {}) {
    if (!root.startsWith('https://') && !root.startsWith('http://localhost') && !root.startsWith('http://127.0.0.1')) {
      throw new ApiError(0, 'insecure_base', 'La boutique est momentanément indisponible.', { offline: true });
    }
    const jeton = extra.anonymous ? null : options.token?.() ?? null;
    const abort = new AbortController();
    const timer = setTimeout(() => abort.abort(), options.timeoutMs ?? delais.requete);
    let response: Response;
    try {
      response = await fetchImpl(`${root}/api${path}`, {
        method, signal: abort.signal, body: body === undefined ? undefined : JSON.stringify(body),
        headers: {
          Accept: 'application/json',
          ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
          ...(jeton ? { Authorization: `Bearer ${jeton}` } : {}),
          ...(options.appVersion ? { 'X-App-Version': options.appVersion } : {}),
          ...extra.headers,
        },
      });
    } catch {
      throw new ApiError(0, 'offline', 'Connexion interrompue.', { offline: true });
    } finally {
      clearTimeout(timer);
    }
    return response;
  }

  async function call<T>(method: string, path: string, body?: unknown, extra: { headers?: Record<string, string>; anonymous?: boolean } = {}): Promise<T> {
    const response = await raw(method, path, body, extra);
    if (response.status === 204) return undefined as T;
    let corps: Record<string, unknown> | null = null;
    try { corps = await response.json(); } catch { /* corps absent ou illisible */ }
    if (!response.ok) {
      const error = new ApiError(response.status, typeof corps?.error === 'string' ? corps.error : 'error',
        typeof corps?.message === 'string' ? corps.message : '', {
          fields: Array.isArray(corps?.fields) ? (corps.fields as unknown[]).map(String) : [],
          details: corps?.details && typeof corps.details === 'object' ? corps.details as Record<string, string> : {},
          retryAfter: attente(response.headers?.get?.('Retry-After')),
        });
      if (error.unauthorized && !extra.anonymous && jetonPresent()) options.onUnauthorized?.();
      throw error;
    }
    if (corps === null) throw new ApiError(response.status, 'invalid_response', 'Réponse illisible.');
    return corps as T;
  }
  const jetonPresent = () => Boolean(options.token?.());

  return {
    root,
    get: <T>(path: string, query?: Query, extra?: { anonymous?: boolean; headers?: Record<string, string> }) => call<T>('GET', withQuery(path, query), undefined, extra),
    post: <T>(path: string, body: unknown = {}, extra?: { headers?: Record<string, string>; anonymous?: boolean }) => call<T>('POST', path, body, extra),
    put: <T>(path: string, body: unknown) => call<T>('PUT', path, body),
    patch: <T>(path: string, body: unknown) => call<T>('PATCH', path, body),
    del: <T = void>(path: string) => call<T>('DELETE', path),
    /** Fichier binaire (justificatif PDF) : retourne la réponse brute après contrôle du statut. */
    async blob(path: string) {
      const response = await raw('GET', path);
      if (response.status === 401 && jetonPresent()) options.onUnauthorized?.();
      if (!response.ok) throw new ApiError(response.status, response.status === 401 ? 'unauthorized' : 'error', 'Document indisponible.');
      return response;
    },
  };
}
