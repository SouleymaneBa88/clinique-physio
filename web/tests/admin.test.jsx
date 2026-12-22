import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';

import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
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
const service = (n, fields) => ({
  id: id(n),
  name_fr: 'Suivi',
  name_en: 'Follow-up',
  description_fr: 'Traitement',
  description_en: 'Treatment',
  duration_min: 30,
  price_cents: 9000,
  deposit_cents: 2500,
  is_initial_evaluation: false,
  is_active: true,
  in_use: false,
  ...fields,
});
const member = (n, fields) => ({
  id: id(n),
  email: 'accueil@example.com',
  role: 'receptionist',
  language: 'fr',
  is_active: true,
  activated: true,
  mfa_enabled: true,
  last_login_at: null,
  created_at: '2026-12-01T12:00:00Z',
  upcoming_appointments: 0,
  therapist: null,
  ...fields,
});

beforeEach(() => {
  i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
});
afterEach(() => vi.unstubAllGlobals());

const user = () => userEvent.setup();
const row = (name) => screen.getByRole('rowheader', { name: new RegExp(name) }).closest('tr');

describe('espace administration', () => {
  test('la page des services s’ouvre depuis le menu de la maquette', async () => {
    stubApi({ ...AUTH, 'GET /admin/services': [200, [service(1)]] });

    renderApp('/administration/services');

    expect(await screen.findByRole('heading', { name: fr.admin.services.title })).toBeVisible();
    const menu = screen.getByRole('navigation', { name: fr.staff.nav });
    for (const title of [
      fr.admin.dashboard.title,
      fr.admin.services.title,
      fr.admin.staff.title,
      fr.admin.rooms.title,
      fr.admin.reports.title,
      fr.admin.audit.title,
    ]) {
      expect(within(menu).getByRole('link', { name: title })).toBeInTheDocument();
    }
    expect(screen.getByText(fr.roles.admin)).toBeInTheDocument();
  });

  test('un autre rôle est renvoyé vers son espace', async () => {
    stubApi({
      ...AUTH,
      'GET /auth/me': [200, { ...ADMIN, role: 'receptionist' }],
    });

    renderApp('/administration/services');

    expect(await screen.findByText(fr.roles.receptionist)).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: fr.admin.services.title })).toBeNull();
  });
});

describe('services', () => {
  test('créer un service : montants en dollars envoyés en cents', async () => {
    let list = [];
    const calls = stubApi({
      ...AUTH,
      'GET /admin/services': () => [200, list],
      'POST /admin/services': ({ body }) => {
        list = [service(2, { ...body, in_use: false })];
        return [201, list[0]];
      },
    });
    renderApp('/administration/services');
    const u = user();

    await u.click(await screen.findByRole('button', { name: fr.admin.services.new }));
    await u.type(screen.getByLabelText(fr.admin.services.nameFr), 'Massothérapie');
    await u.type(screen.getByLabelText(fr.admin.services.nameEn), 'Massage therapy');
    await u.type(screen.getByLabelText(fr.admin.services.descriptionFr), 'Détente');
    await u.type(screen.getByLabelText(fr.admin.services.descriptionEn), 'Relaxation');
    await u.selectOptions(screen.getByLabelText(fr.admin.services.duration), '45');
    await u.clear(screen.getByLabelText(fr.admin.services.priceDollars));
    await u.type(screen.getByLabelText(fr.admin.services.priceDollars), '95,50');
    await u.clear(screen.getByLabelText(fr.admin.services.depositDollars));
    await u.type(screen.getByLabelText(fr.admin.services.depositDollars), '20');
    await u.click(screen.getByRole('button', { name: fr.admin.save }));

    expect(await screen.findByText('« Massothérapie » est enregistré.')).toBeInTheDocument();
    const [sent] = calls.filter((call) => call.route === 'POST /admin/services');
    expect(sent.body).toMatchObject({
      name_fr: 'Massothérapie',
      duration_min: 45,
      price_cents: 9550,
      deposit_cents: 2000,
      is_active: true,
    });
    expect(row('Massothérapie')).toBeInTheDocument();
  });

  test('un dépôt plus grand que le prix est refusé avant l’envoi', async () => {
    const calls = stubApi({ ...AUTH, 'GET /admin/services': [200, [service(1)]] });
    renderApp('/administration/services');
    const u = user();

    await u.click(await screen.findByRole('button', { name: 'Modifier Suivi' }));
    await u.clear(screen.getByLabelText(fr.admin.services.depositDollars));
    await u.type(screen.getByLabelText(fr.admin.services.depositDollars), '100');
    await u.click(screen.getByRole('button', { name: fr.admin.save }));

    expect(screen.getByRole('alert')).toHaveTextContent(fr.admin.services.depositTooHigh);
    expect(calls.some((call) => call.route.startsWith('PUT'))).toBe(false);
  });

  test('un service déjà réservé est désactivé, et le dit', async () => {
    let list = [service(1, { in_use: true })];
    stubApi({
      ...AUTH,
      'GET /admin/services': () => [200, list],
      [`DELETE /admin/services/${id(1)}`]: () => {
        list = [service(1, { in_use: true, is_active: false })];
        return [200, { outcome: 'deactivated' }];
      },
    });
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    renderApp('/administration/services');

    await user().click(await screen.findByRole('button', { name: 'Désactiver Suivi' }));

    expect(window.confirm).toHaveBeenCalledWith(expect.stringContaining('déjà été réservé'));
    expect(
      await screen.findByText(
        '« Suivi » a déjà été réservé : il est désactivé et n’est plus proposé.'.replace('’', "'"),
      ),
    ).toBeInTheDocument();
    expect(within(row('Suivi')).getByText(fr.admin.inactive)).toBeInTheDocument();
  });
});

describe('salles', () => {
  test('un nom déjà pris est signalé', async () => {
    stubApi({
      ...AUTH,
      'GET /admin/rooms': [200, []],
      'POST /admin/rooms': [409, failure('room_name_taken')],
    });
    renderApp('/administration/salles');
    const u = user();

    await u.click(await screen.findByRole('button', { name: fr.admin.rooms.new }));
    await u.type(screen.getByLabelText(fr.admin.rooms.name), 'Salle 1');
    await u.click(screen.getByRole('button', { name: fr.admin.save }));

    expect(await screen.findByRole('alert')).toHaveTextContent(fr.errors.room_name_taken);
  });
});

describe('personnel', () => {
  test('inviter un thérapeute avec son permis et ses services', async () => {
    let list = [member(1, { email: ADMIN.email, role: 'admin' })];
    const calls = stubApi({
      ...AUTH,
      'GET /admin/staff': () => [200, list],
      'GET /admin/services': [200, [service(5)]],
      'POST /admin/staff': ({ body }) => {
        const created = member(2, { email: body.email, role: body.role, activated: false });
        list = [...list, created];
        return [201, created];
      },
    });
    renderApp('/administration/personnel');
    const u = user();

    await u.click(await screen.findByRole('button', { name: fr.admin.staff.new }));
    await u.type(screen.getByLabelText(fr.fields.email), 'rose@example.com');
    await u.selectOptions(screen.getByLabelText(fr.admin.staff.role), 'therapist');
    await u.type(screen.getByLabelText(fr.admin.staff.firstName), 'Rose');
    await u.type(screen.getByLabelText(fr.admin.staff.lastName), 'Fictive');
    await u.type(screen.getByLabelText(fr.admin.staff.licence), '12-345');
    await u.type(screen.getByLabelText(fr.admin.staff.specialties), 'Dos, Sport');
    await u.click(await screen.findByRole('checkbox', { name: 'Suivi' }));
    await u.click(screen.getByRole('button', { name: fr.admin.save }));

    expect(await screen.findByText(/rose@example.com reçoit un lien/)).toBeInTheDocument();
    const [sent] = calls.filter((call) => call.route === 'POST /admin/staff');
    expect(sent.body).toMatchObject({
      email: 'rose@example.com',
      role: 'therapist',
      therapist: {
        first_name: 'Rose',
        licence_number: '12-345',
        specialties: ['Dos', 'Sport'],
        languages: ['fr'],
        service_ids: [id(5)],
      },
    });
    expect(
      within(row('rose@example.com')).getByText(fr.admin.staff.invitationPending),
    ).toBeVisible();
  });

  test('désactiver un thérapeute prévient de ses rendez-vous à venir', async () => {
    const paul = member(3, {
      email: 'paul@example.com',
      role: 'therapist',
      upcoming_appointments: 2,
      therapist: {
        id: id(9),
        first_name: 'Paul',
        last_name: 'Fictif',
        profession: 'physiotherapist',
        licence_number: '12-999',
        specialties: [],
        languages: ['fr'],
        bio_fr: null,
        bio_en: null,
        service_ids: [],
      },
    });
    const calls = stubApi({
      ...AUTH,
      'GET /admin/staff': [200, [paul]],
      'GET /admin/services': [200, []],
      [`PUT /admin/staff/${id(3)}`]: [200, { ...paul, is_active: false }],
    });
    renderApp('/administration/personnel');
    const u = user();

    await u.click(await screen.findByRole('button', { name: 'Modifier paul@example.com' }));
    // Le rôle de thérapeute ne se change pas.
    expect(screen.getByLabelText(fr.admin.staff.role)).toHaveAttribute('readonly');
    await u.click(screen.getByRole('checkbox', { name: fr.admin.staff.activeAccount }));

    expect(screen.getByRole('alert')).toHaveTextContent('encore 2 rendez-vous à venir');
    await u.click(screen.getByRole('button', { name: fr.admin.save }));

    const [sent] = calls.filter((call) => call.route.startsWith('PUT'));
    expect(sent.body).toMatchObject({ role: 'therapist', is_active: false });
  });

  test('on ne peut ni changer son propre rôle ni désactiver son compte', async () => {
    stubApi({
      ...AUTH,
      'GET /admin/staff': [200, [member(1, { email: ADMIN.email, role: 'admin' })]],
    });
    renderApp('/administration/personnel');

    await user().click(await screen.findByRole('button', { name: `Modifier ${ADMIN.email}` }));

    expect(screen.getByLabelText(fr.admin.staff.role)).toHaveAttribute('readonly');
    expect(screen.getByText(fr.admin.staff.selfLocked)).toBeInTheDocument();
    expect(screen.queryByRole('checkbox', { name: fr.admin.staff.activeAccount })).toBeNull();
  });
});

describe('mon compte du personnel', () => {
  test('un administrateur retrouve l’administration depuis Mon compte', async () => {
    stubApi({
      ...AUTH,
      'GET /admin/reports/activity': [
        200,
        {
          appointments: 0,
          previous_appointments: 0,
          cancellations: 0,
          late_cancellations: 0,
          no_shows: 0,
          cancellation_rate: null,
          no_show_rate: null,
          occupation_rate: null,
          weeks: [],
          therapists: [],
          revenue: { deposits_cents: 0, clinic_payments_cents: 0, refunds_cents: 0, net_cents: 0 },
        },
      ],
      'GET /admin/audit/alerts': [200, []],
      'GET /admin/audit': [200, { items: [], total: 0, limit: 6, offset: 0 }],
    });
    renderApp('/compte');

    await user().click(await screen.findByRole('link', { name: fr.account.space.admin }));

    expect(await screen.findByRole('heading', { name: fr.admin.dashboard.title })).toBeVisible();
  });

  test('l’accueil, sans espace web, n’a pas ce lien', async () => {
    stubApi({ ...AUTH, 'GET /auth/me': [200, { ...ADMIN, role: 'receptionist' }] });
    renderApp('/compte');

    expect(await screen.findByText(fr.roles.receptionist)).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /Aller à/ })).toBeNull();
  });
});
