/**
 * Personnel (B-ADM-01), adresse /administration/personnel. Routes : /admin/staff et
 * /admin/staff/{id}/invitation (api/app/routers/admin.py, services/admin.py), via api/admin.js.
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { useAdminServices, useStaff, useStaffChanges } from '../../api/admin.js';
import { useAuth } from '../../auth/context.js';
import QueryState from '../../components/QueryState.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { clinicDay, formatDate } from '../../dates.js';
import { ActiveBadge, FormButtons, Notice, Problem, TextField } from './shared.jsx';

const ROLES = ['therapist', 'receptionist', 'admin'];
const PROFESSIONS = ['physiotherapist', 'rehabilitation_therapist'];
const LANGUAGES = ['fr', 'en'];
const NEW_MEMBER = { email: '', role: 'receptionist', language: 'fr', is_active: true };
const NEW_PROFILE = {
  first_name: '',
  last_name: '',
  profession: 'physiotherapist',
  licence_number: '',
  specialties: [],
  languages: ['fr'],
  bio_fr: '',
  bio_en: '',
  service_ids: [],
};

/**
 * Comptes du personnel et rôles (B-ADM-01). Un nouveau membre reçoit un lien pour choisir son
 * mot de passe, puis configure sa MFA. Un compte désactivé perd toutes ses sessions.
 */
export default function StaffListPage() {
  const { t } = useTranslation();
  const staff = useStaff();
  const changes = useStaffChanges();
  const [editing, setEditing] = useState(null);
  const [notice, setNotice] = useState(null);
  const [problem, setProblem] = useState(null);

  async function invite(member) {
    setProblem(null);
    try {
      await changes.invite.mutateAsync(member.id);
      setNotice(t('admin.staff.invited', { email: member.email }));
    } catch (error) {
      setProblem(error);
    }
  }

  return (
    <StaffPage
      title={t('admin.staff.title')}
      intro={t('admin.staff.intro')}
      aside={
        editing === null && (
          <button
            type="button"
            className="button button-lime"
            onClick={() => setEditing(NEW_MEMBER)}
          >
            {t('admin.staff.new')}
          </button>
        )
      }
    >
      <Notice text={notice} onClose={() => setNotice(null)} />
      <Problem problem={problem} />
      {editing !== null && (
        <MemberForm
          key={editing.id ?? 'nouveau'}
          member={editing}
          onCancel={() => setEditing(null)}
          onSaved={(saved, created) => {
            setEditing(null);
            setNotice(
              t(created ? 'admin.staff.created' : 'admin.saved', {
                email: saved.email,
                name: saved.email,
              }),
            );
          }}
        />
      )}
      <QueryState query={staff}>
        {(list) => <StaffTable list={list} onEdit={setEditing} onInvite={invite} />}
      </QueryState>
    </StaffPage>
  );
}

/**
 * Tableau des comptes : nom, rôle, état, MFA, dernière connexion ; « Modifier » et « Renvoyer
 * l'invitation ».
 */
function StaffTable({ list, onEdit, onInvite }) {
  const { t, i18n } = useTranslation();
  const day = (instant) => (instant ? formatDate(clinicDay(instant), i18n.language) : '—');

  return (
    <div className="staff-table-wrap">
      <table className="staff-table">
        <caption className="visually-hidden">{t('admin.staff.title')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('admin.staff.person')}</th>
            <th scope="col">{t('admin.staff.role')}</th>
            <th scope="col">{t('admin.state')}</th>
            <th scope="col">{t('admin.staff.mfa')}</th>
            <th scope="col">{t('admin.staff.lastLogin')}</th>
            <th scope="col">
              <span className="visually-hidden">{t('admin.actions')}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {list.map((member) => (
            <tr key={member.id}>
              <th scope="row">
                {member.therapist
                  ? `${member.therapist.first_name} ${member.therapist.last_name}`
                  : member.email}
                {member.therapist && <small className="admin-sub">{member.email}</small>}
              </th>
              <td>{t(`roles.${member.role}`)}</td>
              <td>
                {member.is_active && !member.activated ? (
                  <span className="status-badge status-checked_in">
                    {t('admin.staff.invitationPending')}
                  </span>
                ) : (
                  <ActiveBadge active={member.is_active} />
                )}
              </td>
              <td>{t(member.mfa_enabled ? 'admin.staff.mfaOn' : 'admin.staff.mfaOff')}</td>
              <td>{day(member.last_login_at)}</td>
              <td className="admin-row-actions">
                <button
                  type="button"
                  className="link-button"
                  onClick={() => onEdit(member)}
                  aria-label={t('admin.editNamed', { name: member.email })}
                >
                  {t('admin.edit')}
                </button>
                {member.is_active && !member.activated && (
                  <button
                    type="button"
                    className="link-button"
                    onClick={() => onInvite(member)}
                    aria-label={t('admin.staff.reinviteNamed', { email: member.email })}
                  >
                    {t('admin.staff.reinvite')}
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Créer ou modifier un compte : identité, rôle, langue et état. Le rôle d'un thérapeute, et son
 * propre rôle, sont verrouillés ; on ne peut pas désactiver son propre compte.
 */
function MemberForm({ member, onCancel, onSaved }) {
  const { t } = useTranslation();
  const { account } = useAuth();
  const changes = useStaffChanges();
  const isNew = !member.id;
  const self = !isNew && member.email === account.email;
  const [values, setValues] = useState({
    email: member.email,
    role: member.role,
    language: member.language,
    is_active: member.is_active,
  });
  const [profile, setProfile] = useState(() =>
    member.therapist
      ? {
          ...NEW_PROFILE,
          ...member.therapist,
          bio_fr: member.therapist.bio_fr ?? '',
          bio_en: member.therapist.bio_en ?? '',
        }
      : NEW_PROFILE,
  );
  const [specialties, setSpecialties] = useState(profile.specialties.join(', '));
  const [problem, setProblem] = useState(null);
  const pending = changes.create.isPending || changes.update.isPending;
  const therapist = values.role === 'therapist';
  // Le rôle de thérapeute ne se change pas, ni son propre rôle.
  const roleLocked = !isNew && (member.role === 'therapist' || self);
  const roles = isNew ? ROLES : ROLES.filter((role) => role !== 'therapist');

  const set = (field) => (event) =>
    setValues((current) => ({
      ...current,
      [field]: event.target.type === 'checkbox' ? event.target.checked : event.target.value,
    }));
  const setText = (field) => (event) =>
    setProfile((current) => ({ ...current, [field]: event.target.value }));
  const toggle = (field, value) =>
    setProfile((current) => ({
      ...current,
      [field]: current[field].includes(value)
        ? current[field].filter((item) => item !== value)
        : [...current[field], value],
    }));

  function profileBody() {
    return {
      first_name: profile.first_name.trim(),
      last_name: profile.last_name.trim(),
      profession: profile.profession,
      licence_number: profile.licence_number.trim(),
      specialties: specialties
        .split(',')
        .map((item) => item.trim())
        .filter(Boolean),
      languages: profile.languages,
      bio_fr: profile.bio_fr.trim() || null,
      bio_en: profile.bio_en.trim() || null,
      service_ids: profile.service_ids,
    };
  }

  async function submit(event) {
    event.preventDefault();
    if (isNew && !values.email.includes('@')) return setProblem('admin.staff.badEmail');
    if (therapist) {
      const body = profileBody();
      if (!body.first_name || !body.last_name || !body.licence_number)
        return setProblem('admin.staff.profileRequired');
      if (body.languages.length === 0) return setProblem('admin.staff.languageRequired');
    }
    setProblem(null);
    const therapistBody = therapist ? profileBody() : null;
    try {
      const saved = isNew
        ? await changes.create.mutateAsync({
            email: values.email.trim(),
            role: values.role,
            language: values.language,
            therapist: therapistBody,
          })
        : await changes.update.mutateAsync({
            id: member.id,
            body: {
              role: values.role,
              language: values.language,
              is_active: values.is_active,
              therapist: therapistBody,
            },
          });
      onSaved(saved, isNew);
    } catch (error) {
      setProblem(error);
    }
  }

  const title = isNew ? t('admin.staff.new') : t('admin.staff.edit', { email: member.email });
  return (
    <form className="area-card admin-form" onSubmit={submit} noValidate aria-label={title}>
      <h2>{title}</h2>
      <Problem problem={problem} />
      {isNew && (
        <>
          <TextField
            id="membre-courriel"
            label={t('fields.email')}
            type="email"
            autoComplete="off"
            value={values.email}
            onChange={set('email')}
          />
          <p className="muted">{t('admin.staff.invitationHint')}</p>
        </>
      )}
      <div className="field-row">
        <div className="field">
          <label htmlFor="membre-role">{t('admin.staff.role')}</label>
          {roleLocked ? (
            <>
              <input id="membre-role" type="text" value={t(`roles.${member.role}`)} readOnly />
              <p className="muted">
                {t(self ? 'admin.staff.selfLocked' : 'admin.staff.therapistLocked')}
              </p>
            </>
          ) : (
            <select id="membre-role" value={values.role} onChange={set('role')}>
              {roles.map((role) => (
                <option key={role} value={role}>
                  {t(`roles.${role}`)}
                </option>
              ))}
            </select>
          )}
        </div>
        <div className="field">
          <label htmlFor="membre-langue">{t('admin.staff.language')}</label>
          <select id="membre-langue" value={values.language} onChange={set('language')}>
            {LANGUAGES.map((language) => (
              <option key={language} value={language}>
                {t(`admin.languages.${language}`)}
              </option>
            ))}
          </select>
        </div>
      </div>
      {!isNew && !self && (
        <>
          <label className="check">
            <input type="checkbox" checked={values.is_active} onChange={set('is_active')} />
            {t('admin.staff.activeAccount')}
          </label>
          {member.is_active && !values.is_active && (
            <p className="alert" role="alert">
              {t('admin.staff.deactivateWarning')}
              {member.upcoming_appointments > 0 &&
                ` ${t('admin.staff.upcoming', { count: member.upcoming_appointments })}`}
            </p>
          )}
        </>
      )}
      {therapist && (
        <TherapistFields
          profile={profile}
          setText={setText}
          toggle={toggle}
          specialties={specialties}
          setSpecialties={setSpecialties}
        />
      )}
      <FormButtons pending={pending} onCancel={onCancel} />
    </form>
  );
}

/**
 * Profil d'un thérapeute : profession, numéro de permis, langues, présentation FR / EN, spécialités
 * et services offerts.
 */
function TherapistFields({ profile, setText, toggle, specialties, setSpecialties }) {
  const { t, i18n } = useTranslation();
  const services = useAdminServices();

  return (
    <fieldset className="admin-fieldset">
      <legend>{t('admin.staff.profile')}</legend>
      <div className="field-row">
        <TextField
          id="therapeute-prenom"
          label={t('admin.staff.firstName')}
          value={profile.first_name}
          onChange={setText('first_name')}
        />
        <TextField
          id="therapeute-nom"
          label={t('admin.staff.lastName')}
          value={profile.last_name}
          onChange={setText('last_name')}
        />
      </div>
      <div className="field-row">
        <div className="field">
          <label htmlFor="therapeute-profession">{t('admin.staff.profession')}</label>
          <select
            id="therapeute-profession"
            value={profile.profession}
            onChange={setText('profession')}
          >
            {PROFESSIONS.map((profession) => (
              <option key={profession} value={profession}>
                {t(`professions.${profession}`)}
              </option>
            ))}
          </select>
        </div>
        <TextField
          id="therapeute-permis"
          label={t('admin.staff.licence')}
          value={profile.licence_number}
          onChange={setText('licence_number')}
          placeholder="12-345"
        />
      </div>
      <TextField
        id="therapeute-specialites"
        label={t('admin.staff.specialties')}
        value={specialties}
        onChange={(event) => setSpecialties(event.target.value)}
      />
      <fieldset className="admin-choices">
        <legend>{t('admin.staff.languages')}</legend>
        {LANGUAGES.map((language) => (
          <label key={language} className="check">
            <input
              type="checkbox"
              checked={profile.languages.includes(language)}
              onChange={() => toggle('languages', language)}
            />
            {t(`admin.languages.${language}`)}
          </label>
        ))}
      </fieldset>
      <fieldset className="admin-choices">
        <legend>{t('admin.staff.services')}</legend>
        <QueryState query={services}>
          {(list) =>
            list
              .filter((service) => service.is_active || profile.service_ids.includes(service.id))
              .map((service) => (
                <label key={service.id} className="check">
                  <input
                    type="checkbox"
                    checked={profile.service_ids.includes(service.id)}
                    onChange={() => toggle('service_ids', service.id)}
                  />
                  {service[`name_${i18n.language}`]}
                </label>
              ))
          }
        </QueryState>
      </fieldset>
      <div className="field-row">
        <TextField
          id="therapeute-bio-fr"
          label={t('admin.staff.bioFr')}
          value={profile.bio_fr}
          onChange={setText('bio_fr')}
          multiline
        />
        <TextField
          id="therapeute-bio-en"
          label={t('admin.staff.bioEn')}
          value={profile.bio_en}
          onChange={setText('bio_en')}
          multiline
          lang="en"
        />
      </div>
    </fieldset>
  );
}
