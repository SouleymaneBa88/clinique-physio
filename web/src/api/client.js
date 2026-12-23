const BASE_URL = '/api/v1';

// Gardé en mémoire seulement : il disparaît avec la page (décision 0002).
let accessToken = null;
let refreshing = null;

export function setAccessToken(token) {
  accessToken = token;
}

// Prévenu quand la session est finie (témoin expiré ou révoqué) : la page oublie tout.
let sessionEnded = () => {};

export function onSessionEnd(callback) {
  sessionEnded = callback;
  return () => {
    sessionEnded = () => {};
  };
}

export class ApiError extends Error {
  constructor(status, detail) {
    super(`HTTP ${status}`);
    this.status = status;
    this.code = detail?.code ?? null;
    // Champs refusés par l'API, par exemple ['phone'].
    this.fields = Array.isArray(detail) ? detail.map((item) => item.loc[1] ?? 'password') : [];
  }
}

/** La réponse JSON ; avec raw, la réponse elle-même (un fichier, par exemple). */
export async function api(path, options = {}) {
  let response = await send(path, options);
  if (response.status === 401 && accessToken) {
    const { code } = await readDetail(response.clone());
    if (code === 'not_authenticated' && (await refresh())) {
      response = await send(path, options);
    }
  }
  return parse(response, options.raw);
}

/** Renouvelle la session grâce au témoin httpOnly. Renvoie les jetons, ou null si elle est finie. */
export function refresh() {
  // Un jeton ne sert qu'une fois : les demandes simultanées partagent le même renouvellement.
  refreshing ??= withLock(renew).finally(() => {
    refreshing = null;
  });
  return refreshing;
}

async function renew() {
  const response = await send('/auth/refresh', { method: 'POST' });
  if (response.status === 401) {
    const hadSession = accessToken !== null;
    accessToken = null;
    if (hadSession) sessionEnded();
    return null;
  }
  const tokens = await parse(response);
  accessToken = tokens.access_token;
  return tokens;
}

/** Les autres onglets attendent leur tour, sinon l'API croirait à un jeton volé. */
function withLock(task) {
  return navigator.locks ? navigator.locks.request('session', task) : task();
}

function send(path, { method = 'GET', body, signal } = {}) {
  const headers = {};
  if (body) headers['Content-Type'] = 'application/json';
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  return fetch(BASE_URL + path, {
    method,
    headers,
    signal,
    body: body ? JSON.stringify(body) : undefined,
  });
}

async function parse(response, raw = false) {
  if (!response.ok) throw new ApiError(response.status, await readDetail(response));
  if (raw) return response;
  return response.status === 204 ? null : response.json();
}

async function readDetail(response) {
  try {
    return (await response.json()).detail ?? {};
  } catch {
    return {};
  }
}
