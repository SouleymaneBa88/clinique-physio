/** Connexion à l'API et renouvellement des jetons. Aucun import d'Expo : ce fichier se teste avec Node. */

export type Tokens = {
  access_token: string;
  refresh_token: string;
  mfa_required: boolean;
};

export type Account = { email: string; role: string; mfa_required: boolean };

export type AppointmentStatus =
  | 'confirmed'
  | 'checked_in'
  | 'completed'
  | 'cancelled_by_patient'
  | 'cancelled_by_clinic'
  | 'no_show';

export type Appointment = {
  id: string;
  start: string;
  end: string;
  status: AppointmentStatus;
  therapist_name: string;
  service_name_fr: string;
  service_name_en: string;
  price_cents: number;
};

export type AppointmentPage = { items: Appointment[]; total: number };

/** Coffre du téléphone. Seul le jeton de renouvellement y est gardé. */
export type TokenStore = {
  read(): Promise<string | null>;
  write(token: string): Promise<void>;
  clear(): Promise<void>;
};

export class ApiError extends Error {
  constructor(readonly code: string) {
    super(code);
  }
}

// L'hébergement gratuit met l'API en veille : le premier appel peut prendre une minute.
const TIMEOUT_MS = 90_000;
const PAGE_SIZE = 50;

/**
 * Code d'erreur stable de l'API (detail.code) ; « invalid_input » pour une saisie refusée,
 * « unknown » sinon.
 */
async function readErrorCode(response: Response): Promise<string> {
  try {
    const { detail } = await response.json();
    // Une saisie refusée donne une liste de champs au lieu d'un code.
    return Array.isArray(detail) ? 'invalid_input' : (detail?.code ?? 'unknown');
  } catch {
    return 'unknown';
  }
}

/**
 * Client de l'API pour le mobile (mêmes routes que le web, sous /api/v1).
 *
 * Jetons (ADR 0002) : le jeton d'accès reste en mémoire ; le jeton de renouvellement est gardé dans
 * le coffre (TokenStore). Sur un 401, la session renouvelle une seule fois (POST /auth/refresh)
 * puis rejoue la requête ; un renouvellement refusé efface le coffre et lève « not_authenticated ».
 *
 * Routes : /auth/login (client_app « mobile »), /auth/me, /auth/mfa/verify, /me/appointments et
 * /auth/logout (api/app/routers/auth.py, mfa.py et me.py).
 */
export function createSession(baseUrl: string | undefined, store: TokenStore) {
  let accessToken: string | null = null;
  let renewal: Promise<void> | null = null;

  async function send(method: string, path: string, body?: object): Promise<Response> {
    if (!baseUrl) {
      throw new ApiError('network');
    }
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
    try {
      return await fetch(`${baseUrl}/api/v1${path}`, {
        method,
        headers: {
          ...(body && { 'Content-Type': 'application/json' }),
          ...(accessToken && { Authorization: `Bearer ${accessToken}` }),
        },
        body: body && JSON.stringify(body),
        signal: controller.signal,
      });
    } catch {
      throw new ApiError('network');
    } finally {
      clearTimeout(timer);
    }
  }

  /** Garde les nouveaux jetons : l'accès en mémoire, le renouvellement dans le coffre. */
  async function keep(tokens: Tokens) {
    accessToken = tokens.access_token;
    await store.write(tokens.refresh_token);
  }

  /** Oublie les deux jetons. */
  async function forget() {
    accessToken = null;
    await store.clear();
  }

  /**
   * Échange le jeton de renouvellement contre de nouveaux jetons (rotation : l'ancien ne sert
   * plus).
   */
  async function renew() {
    const refreshToken = await store.read();
    if (!refreshToken) {
      throw new ApiError('not_authenticated');
    }
    const response = await send('POST', '/auth/refresh', { refresh_token: refreshToken });
    if (response.status === 401) {
      await forget();
      throw new ApiError('not_authenticated');
    }
    if (!response.ok) {
      throw new ApiError(await readErrorCode(response));
    }
    await keep(await response.json());
  }

  /** Le jeton de renouvellement ne sert qu'une fois : les demandes simultanées partagent le même appel. */
  function renewOnce(): Promise<void> {
    renewal ??= renew().finally(() => {
      renewal = null;
    });
    return renewal;
  }

  /**
   * Requête authentifiée : renouvelle d'abord s'il n'y a pas de jeton d'accès, puis une fois sur un
   * 401.
   */
  async function request(method: string, path: string, body?: object): Promise<Response> {
    if (!accessToken) {
      await renewOnce();
    }
    const used = accessToken;
    let response = await send(method, path, body);
    if (response.status === 401) {
      if (accessToken === used) {
        await renewOnce();
      }
      response = await send(method, path, body);
    }
    if (!response.ok) {
      throw new ApiError(await readErrorCode(response));
    }
    return response;
  }

  return {
    hasSession: async () => (await store.read()) !== null,

    async logIn(email: string, password: string): Promise<void> {
      accessToken = null;
      const response = await send('POST', '/auth/login', { email, password, client_app: 'mobile' });
      if (!response.ok) {
        throw new ApiError(await readErrorCode(response));
      }
      await keep(await response.json());
    },

    async account(): Promise<Account> {
      return (await request('GET', '/auth/me')).json();
    },

    async verifyCode(code: string): Promise<void> {
      await request('POST', '/auth/mfa/verify', { code });
    },

    async upcomingAppointments(): Promise<AppointmentPage> {
      return (await request('GET', `/me/appointments?period=upcoming&limit=${PAGE_SIZE}`)).json();
    },

    async logOut(): Promise<void> {
      // Un renouvellement en cours réécrirait un jeton après l'effacement.
      await renewal?.catch(() => {});
      const refreshToken = await store.read();
      await forget();
      if (refreshToken) {
        // Même sans réseau, ce téléphone n'a déjà plus accès au compte.
        await send('POST', '/auth/logout', { refresh_token: refreshToken }).catch(() => {});
      }
    },
  };
}

export type Session = ReturnType<typeof createSession>;
