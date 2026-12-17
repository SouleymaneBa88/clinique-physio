import { afterEach, describe, expect, it, vi } from 'vitest';

import { createSession, type TokenStore } from '../src/api/session';
import { formatDay, formatPrice, formatTime } from '../src/format';
import en from '../src/i18n/en.json';
import fr from '../src/i18n/fr.json';

type Call = { path: string; token: string | null; body: Record<string, string> | null };

function setUp(respond: (call: Call) => Response | Promise<Response>, stored: string | null = null) {
  const saved = { token: stored };
  const store: TokenStore = {
    read: async () => saved.token,
    write: async (token) => void (saved.token = token),
    clear: async () => void (saved.token = null),
  };
  const calls: Call[] = [];
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    const headers = init.headers as Record<string, string>;
    const call = {
      path: url.replace('http://api.test/api/v1', ''),
      token: headers.Authorization?.replace('Bearer ', '') ?? null,
      body: init.body ? JSON.parse(init.body as string) : null,
    };
    calls.push(call);
    return respond(call);
  });
  return { session: createSession('http://api.test', store), calls, saved };
}

const tokens = (name: string) =>
  Response.json({ access_token: name, refresh_token: `r-${name}`, mfa_required: false });
const refused = (code: string, status = 401) => Response.json({ detail: { code } }, { status });

afterEach(() => vi.unstubAllGlobals());

describe('session', () => {
  it('garde seulement le jeton de renouvellement dans le coffre', async () => {
    const { session, calls, saved } = setUp(() => tokens('a'));
    await session.logIn('patient01@example.com', 'secret');
    expect(saved.token).toBe('r-a');
    expect(calls[0].body).toMatchObject({ client_app: 'mobile' });
  });

  it('reprend la session au lancement', async () => {
    const { session, calls, saved } = setUp(
      ({ path }) => (path === '/auth/refresh' ? tokens('b') : Response.json({ role: 'patient' })),
      'r-a',
    );
    expect(await session.hasSession()).toBe(true);
    await session.account();
    expect(calls.map((call) => call.path)).toEqual(['/auth/refresh', '/auth/me']);
    expect(saved.token).toBe('r-b');
  });

  it('renouvelle une seule fois pour des demandes simultanées', async () => {
    const { session, calls } = setUp(({ path, token }) => {
      if (path === '/auth/login') return tokens('a');
      if (path === '/auth/refresh') return tokens('b');
      return token === 'b' ? Response.json({ items: [], total: 0 }) : refused('not_authenticated');
    });
    await session.logIn('a', 'b');
    await Promise.all([1, 2, 3].map(() => session.upcomingAppointments()));
    expect(calls.filter((call) => call.path === '/auth/refresh')).toHaveLength(1);
  });

  it('efface le jeton quand le renouvellement est refusé', async () => {
    const { session, saved } = setUp(() => refused('not_authenticated'), 'r-a');
    await expect(session.account()).rejects.toMatchObject({ code: 'not_authenticated' });
    expect(saved.token).toBeNull();
  });

  it('garde la session quand le réseau manque', async () => {
    const { session, saved } = setUp(() => Promise.reject(new TypeError()), 'r-a');
    await expect(session.account()).rejects.toMatchObject({ code: 'network' });
    expect(saved.token).toBe('r-a');
  });

  it('efface le jeton à la déconnexion, même sans réseau', async () => {
    const { session, saved } = setUp(() => Promise.reject(new TypeError()), 'r-a');
    await session.logOut();
    expect(saved.token).toBeNull();
  });

  it.each([
    [refused('invalid_credentials'), 'invalid_credentials'],
    [Response.json({ detail: [{ msg: 'champ' }] }, { status: 422 }), 'invalid_input'],
    [new Response('<html>', { status: 502 }), 'unknown'],
  ])("lit le code d'erreur", async (response, code) => {
    const { session } = setUp(() => response);
    await expect(session.logIn('a', 'b')).rejects.toMatchObject({ code });
  });
});

describe('affichage', () => {
  it("donne l'heure de Montréal", () => {
    const instant = '2026-03-02T02:00:00Z';
    expect(formatDay(instant, 'fr')).toBe('dimanche 1 mars 2026');
    expect(formatTime(instant, 'fr')).toMatch(/^21\s*h\s*00$/);
    expect(formatPrice(9500, 'fr')).toMatch(/^95,00\s*\$$/);
  });

  it('a les mêmes textes en français et en anglais', () => {
    const keys = (value: object, prefix = ''): string[] =>
      Object.entries(value).flatMap(([key, child]) =>
        typeof child === 'object' ? keys(child, `${prefix}${key}.`) : `${prefix}${key}`,
      );
    expect(keys(en)).toEqual(keys(fr));
  });
});
