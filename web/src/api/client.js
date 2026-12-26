/**
 * Client HTTP de tout le site : chaque appel à l'API passe par api(). Il ajoute le jeton d'accès,
 * renouvelle la session une fois sur un 401 puis rejoue la requête, et transforme une erreur en
 * ApiError (status, code stable de l'API, champs refusés).
 *
 * Jetons (ADR 0002) : le jeton d'accès vit dans une variable de ce module, jamais dans
 * localStorage ; le jeton de rafraîchissement est un témoin httpOnly que JavaScript ne peut pas
 * lire. Toutes les adresses commencent par /api/v1, relayé par Vercel vers Render (ADR 0003).
 */

const BASE_URL = '/api/v1';

// Gardé en mémoire seulement : il disparaît avec la page (décision 0002).
let accessToken = null;
let refreshing = null;

/** Garde le jeton d'accès reçu à la connexion ; null l'oublie (déconnexion). */
export function setAccessToken(token) {
  accessToken = token;
}

// Prévenu quand la session est finie (témoin expiré ou révoqué) : la page oublie tout.
let sessionEnded = () => {};

/**
 * Appelle callback quand la session finit (rafraîchissement refusé). Renvoie la fonction qui annule
 * l'abonnement.
 */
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

/**
 * Demande un nouveau jeton d'accès avec le témoin. Sur un 401, oublie le jeton et prévient
 * onSessionEnd.
 */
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

/** Envoie la requête à l'API avec le jeton d'accès et le corps en JSON. */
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

/** Corps JSON d'une réponse réussie, null pour un 204 ; lève ApiError sinon. */
async function parse(response, raw = false) {
  if (!response.ok) throw new ApiError(response.status, await readDetail(response));
  if (raw) return response;
  return response.status === 204 ? null : response.json();
}

/** Champ « detail » d'une réponse d'erreur, ou {} si le corps n'est pas du JSON. */
async function readDetail(response) {
  try {
    return (await response.json()).detail ?? {};
  } catch {
    return {};
  }
}
