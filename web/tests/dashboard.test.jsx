import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';

import fr from '../src/i18n/fr.json';
import { addDays } from '../src/dates.js';
import i18n from '../src/i18n/index.js';
import { chartBars } from '../src/pages/admin/dashboard.jsx';
import { failure, renderApp, stubApi } from './render.jsx';

const ADMIN = {
  email: 'admin@example.com',
  role: 'admin',
  language: 'fr',
  mfa_required: false,
  mfa_configured: true,
};
const AUTH = {
  'POST /auth/refresh': [200, { access_token: 'acces-1', expires_in: 600 }],
  'GET /auth/me': [200, ADMIN],
};
const id = (n) => `00000000-0000-4000-8000-00000000000${n}`;
const REPORT = {
  start: '2026-12-21',
  end: '2026-12-27',
  appointments: 248,
  previous_appointments: 242,
  cancellations: 12,
  late_cancellations: 8,
  no_shows: 4,
  cancellation_rate: 0.0462,
  no_show_rate: 0.016,
  occupation_rate: 0.81,
  weeks: [
    { week_start: '2026-12-14', appointments: 242 },
    { week_start: '2026-12-21', appointments: 248 },
  ],
  therapists: [
    {
      therapist_id: id(1),
      first_name: 'Claire',
      last_name: 'Bérubé',
      booked_minutes: 1656,
      offered_minutes: 1800,
      rate: 0.92,
    },
    {
      therapist_id: id(2),
      first_name: 'Léa',
      last_name: 'Fortin',
      booked_minutes: 0,
      offered_minutes: 0,
      rate: null,
    },
  ],
  revenue: {
    deposits_cents: 50000,
    clinic_payments_cents: 120000,
    refunds_cents: 2500,
    net_cents: 167500,
  },
};
const entry = (n, fields) => ({
  id: n,
  created_at: '2026-12-22T15:53:00Z',
  actor_id: id(3),
  actor_email: 'accueil-02@example.com',
  actor_role: 'receptionist',
  action: 'note.read',
  patient_id: 'a1b2c3d4-0000-4000-8000-000000000412',
  resource_type: 'clinical_note',
  client_app: 'desktop',
  ip: '10.0.4.12',
  unusual: false,
  ...fields,
});
const ALERT = {
  actor_id: id(3),
  actor_email: 'accueil-02@example.com',
  actor_role: 'receptionist',
  records: 38,
  started_at: '2026-12-22T15:41:00Z',
  ended_at: '2026-12-22T15:53:00Z',
};
const page = (items, fields) => ({ items, total: items.length, limit: 25, offset: 0, ...fields });

beforeEach(() => {
  i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
});
afterEach(() => vi.unstubAllGlobals());

const user = () => userEvent.setup();
const STAFF = [{ id: id(3), email: 'accueil-02@example.com' }];
const ACTIONS = { actions: ['note.read', 'patient.mystere'] };
const DASHBOARD = {
  ...AUTH,
  'GET /admin/reports/activity': [200, REPORT],
  'GET /admin/audit/alerts': [200, [ALERT]],
  'GET /admin/audit': [200, page([entry(1, { unusual: true }), entry(2)])],
  'GET /admin/staff': [200, STAFF],
  'GET /admin/audit/actions': [200, ACTIONS],
  'GET /admin/privacy-requests': [200, []],
  'GET /admin/incidents': [200, []],
};

describe("tableau de bord de l'administration", () => {
  test('la maquette : chiffres clés, semaines, occupation, journal et alerte', async () => {
    const calls = stubApi(DASHBOARD);

    renderApp('/administration');

    expect(await screen.findByRole('heading', { name: fr.admin.dashboard.title })).toBeVisible();
    expect(await screen.findByText('248', { selector: '.admin-kpi-value' })).toBeInTheDocument();
    expect(screen.getByText('+6 par rapport à la semaine passée')).toBeInTheDocument();
    expect(screen.getByText(/81\s?%/)).toBeInTheDocument();
    expect(await screen.findByRole('img', { name: /de 242 à 248/ })).toBeInTheDocument();
    expect(screen.getByText('C. Bérubé')).toBeInTheDocument();

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('« accueil-02 »');
    expect(alert).toHaveTextContent('38 fiches patients en 12 minutes');
    expect(within(alert).getByRole('link', { name: fr.admin.audit.examine })).toHaveAttribute(
      'href',
      `/administration/journal?actor_id=${id(3)}&from=2026-12-22&to=2026-12-22`,
    );

    const rows = (await screen.findAllByRole('row')).filter((row) => row.closest('tbody'));
    expect(rows[0]).toHaveClass('admin-unusual');
    expect(rows[0]).toHaveTextContent(fr.admin.audit.actionNames.note.read);
    expect(rows[0]).toHaveTextContent('Bureau · 10.0.4.12');
    expect(rows[1]).not.toHaveClass('admin-unusual');

    const menu = screen.getByRole('navigation', { name: fr.staff.nav });
    expect(within(menu).getByText(fr.admin.audit.badge_one)).toBeInTheDocument();
    expect(calls.some((call) => call.route === 'GET /admin/audit?limit=5')).toBe(true);
  });

  test('un filtre choisi sur le tableau de bord ouvre le journal filtré', async () => {
    const calls = stubApi(DASHBOARD);

    renderApp('/administration');
    await screen.findByRole('alert');
    await user().selectOptions(await screen.findByLabelText(fr.admin.audit.user), id(3));

    expect(
      await screen.findByRole('heading', { name: fr.admin.audit.title, level: 1 }),
    ).toBeVisible();
    await vi.waitFor(() =>
      expect(calls.some((call) => call.route.includes(`actor_id=${id(3)}`))).toBe(true),
    );
  });

  test('sans alerte ni ligne, le tableau de bord le dit', async () => {
    stubApi({
      ...DASHBOARD,
      'GET /admin/audit/alerts': [200, []],
      'GET /admin/audit': [200, page([])],
    });

    renderApp('/administration');

    expect(await screen.findByText(fr.admin.audit.empty)).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });
});

describe('rapports', () => {
  test('revenus, occupation et heures de chaque thérapeute', async () => {
    stubApi({ ...DASHBOARD, 'GET /admin/audit/alerts': [200, []] });

    renderApp('/administration/rapports');

    expect(await screen.findByText('1 675,00 $')).toBeInTheDocument();
    expect(screen.getByText('+6 par rapport à la période précédente')).toBeInTheDocument();
    expect(screen.getByText('27,6 h sur 30 h')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: fr.admin.reports.presets.weeks8 })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
  });

  test('une période en un clic, puis des dates précises', async () => {
    const calls = stubApi({ ...DASHBOARD, 'GET /admin/audit/alerts': [200, []] });

    renderApp('/administration/rapports');
    await screen.findByText('1 675,00 $');
    await user().click(screen.getByRole('button', { name: fr.admin.reports.presets.week }));
    await vi.waitFor(() => {
      const [, query] = calls.at(-1).route.split('?');
      const params = new URLSearchParams(query);
      const days = (new Date(params.get('to')) - new Date(params.get('from'))) / 86_400_000;
      expect(days).toBe(6);
    });

    await vi.waitFor(() =>
      expect(screen.getByRole('button', { name: fr.admin.reports.presets.week })).toHaveAttribute(
        'aria-pressed',
        'true',
      ),
    );
    await user().click(screen.getByRole('button', { name: fr.admin.reports.presets.custom }));
    const start = screen.getByLabelText(fr.admin.reports.from);
    const end = screen.getByLabelText(fr.admin.reports.to);
    await user().clear(start);
    await user().type(start, '2026-11-01');
    await user().clear(end);
    await user().type(end, '2026-11-30');

    await vi.waitFor(() =>
      expect(calls.at(-1).route).toBe('GET /admin/reports/activity?from=2026-11-01&to=2026-11-30'),
    );
  });

  test('une période refusée par l’API est expliquée', async () => {
    stubApi({
      ...DASHBOARD,
      'GET /admin/audit/alerts': [200, []],
      'GET /admin/reports/activity': [422, failure('invalid_period')],
    });

    renderApp('/administration/rapports?from=2025-01-01&to=2026-12-01');

    expect(await screen.findByText(fr.errors.invalid_period)).toBeInTheDocument();
  });

  test('une fin avant le début est refusée avant l’envoi', async () => {
    const calls = stubApi({ ...DASHBOARD, 'GET /admin/audit/alerts': [200, []] });

    renderApp('/administration/rapports');
    await screen.findByText('1 675,00 $');
    await user().click(screen.getByRole('button', { name: fr.admin.reports.presets.custom }));
    const sent = calls.length;
    const end = screen.getByLabelText(fr.admin.reports.to);
    await user().clear(end);
    await user().type(end, '2020-01-01');

    expect(await screen.findByText(fr.admin.reports.badPeriod)).toBeInTheDocument();
    expect(calls.slice(sent).some((call) => call.route.includes('to=2020-01-01'))).toBe(false);
  });
});

describe("journal d'audit", () => {
  const routes = (asked) => ({
    ...DASHBOARD,
    'GET /admin/audit': (call) => {
      asked.push(call.route);
      return [200, page([entry(1, { unusual: true })], { total: 60, limit: 25 })];
    },
  });

  test('chaque filtre s’applique aussitôt, et les pages le gardent', async () => {
    const asked = [];
    stubApi(routes(asked));

    renderApp('/administration/journal');
    expect(await screen.findByText('1 à 1 sur 60')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: '60 lignes' })).toBeInTheDocument();
    expect(await screen.findByRole('option', { name: 'patient.mystere' })).toBeInTheDocument();

    await user().selectOptions(screen.getByLabelText(fr.admin.audit.user), id(3));
    await vi.waitFor(() => expect(asked.at(-1)).toContain(`actor_id=${id(3)}`));
    await user().selectOptions(
      screen.getByLabelText(fr.admin.audit.action),
      fr.admin.audit.actionNames.note.read,
    );
    await vi.waitFor(() => expect(asked.at(-1)).toContain('action=note.read'));
    expect(asked.at(-1)).toContain(`actor_id=${id(3)}`);

    await user().click(screen.getByRole('button', { name: fr.admin.audit.next }));
    await vi.waitFor(() => expect(asked.at(-1)).toContain('offset=25'));
    expect(asked.at(-1)).toContain('action=note.read');

    await user().click(screen.getByRole('button', { name: fr.admin.audit.reset }));
    await vi.waitFor(() => expect(asked.at(-1)).not.toContain('action='));
  });

  test('« Examiner » filtre sur la personne et le jour de l’alerte', async () => {
    const asked = [];
    stubApi(routes(asked));

    renderApp('/administration/journal');
    const alert = await screen.findByRole('alert');
    await user().click(within(alert).getByRole('button', { name: fr.admin.audit.examine }));

    await vi.waitFor(() =>
      expect(asked.at(-1)).toContain(`from=2026-12-22&to=2026-12-22&actor_id=${id(3)}`),
    );
  });

  test('un identifiant de dossier incomplet est refusé, un complet est cherché', async () => {
    const asked = [];
    stubApi(routes(asked));

    renderApp('/administration/journal');
    await screen.findByText('1 à 1 sur 60');
    const field = screen.getByLabelText(fr.admin.audit.patientId);
    await user().type(field, 'a1b2c3{Enter}');

    expect(await screen.findByText(fr.admin.audit.badPatient)).toBeInTheDocument();
    expect(asked.some((route) => route.includes('patient_id'))).toBe(false);

    await user().clear(field);
    await user().type(field, `${id(4)}{Enter}`);
    await vi.waitFor(() => expect(asked.at(-1)).toContain(`patient_id=${id(4)}`));
  });
});

describe('graphique des rendez-vous sur une longue période', () => {
  const weeks = (start, count) =>
    Array.from({ length: count }, (_, n) => ({
      week_start: addDays(start, 7 * n),
      appointments: n + 1,
    }));

  test('jusqu’à 13 semaines, une barre par semaine', () => {
    const bars = chartBars(weeks('2026-10-05', 13), '2026-12-28', 'fr');
    expect(bars).toHaveLength(13);
    expect(bars.at(-1)).toMatchObject({ key: '2026-12-28', current: true });
  });

  test('sur l’année, une barre par mois ; la semaine à cheval va au mois de son jeudi', () => {
    // Du lundi 29 décembre 2025 au lundi 28 décembre 2026 : 53 semaines.
    const bars = chartBars(weeks('2025-12-29', 53), '2026-12-21', 'fr');

    expect(bars.map((bar) => bar.key)).toEqual([
      '2026-01',
      '2026-02',
      '2026-03',
      '2026-04',
      '2026-05',
      '2026-06',
      '2026-07',
      '2026-08',
      '2026-09',
      '2026-10',
      '2026-11',
      '2026-12',
    ]);
    expect(bars[0]).toMatchObject({ appointments: 1 + 2 + 3 + 4 + 5, day: 'janv.' });
    expect(bars.at(-1).current).toBe(true);
    expect(bars.reduce((sum, bar) => sum + bar.appointments, 0)).toBe((53 * 54) / 2);
  });

  test('sur deux années, l’année sous la première barre et sous janvier seulement', () => {
    const bars = chartBars(weeks('2025-09-01', 30), null, 'fr');

    expect(bars.map((bar) => bar.year)).toEqual(['2025', null, null, null, '2026', null, null]);
    expect(bars[0]).toMatchObject({ day: 'sept.', label: 'septembre 2025' });
    expect(bars.at(-1)).toMatchObject({ day: 'mars', label: 'mars 2026' });
  });

  test('graphique étroit : les libellés effacés épargnent l’année et la dernière barre', () => {
    const year = chartBars(weeks('2025-12-29', 53), null, 'fr');
    expect(year.filter((bar) => !bar.minor).map((bar) => bar.day)).toEqual([
      'févr.',
      'avr.',
      'juin',
      'août',
      'oct.',
      'déc.',
    ]);

    const across = chartBars(weeks('2025-06-30', 53), null, 'fr');
    expect(across.filter((bar) => !bar.minor).map((bar) => bar.key)).toEqual([
      '2025-07',
      '2025-09',
      '2025-11',
      '2026-01',
      '2026-03',
      '2026-05',
      '2026-07',
    ]);
  });

  test('le rapport de l’année affiche les mois', async () => {
    const year = {
      ...REPORT,
      start: '2026-01-01',
      end: '2026-12-31',
      weeks: weeks('2025-12-29', 53),
    };
    stubApi({ ...DASHBOARD, 'GET /admin/reports/activity': [200, year] });

    renderApp('/administration/rapports?from=2026-01-01&to=2026-12-31');

    expect(await screen.findByRole('heading', { name: fr.admin.dashboard.months })).toBeVisible();
    expect(screen.getByRole('img', { name: /Rendez-vous des 12 mois/ })).toBeInTheDocument();
  });
});
