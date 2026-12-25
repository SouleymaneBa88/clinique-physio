/**
 * Services (B-ADM-01), adresse /administration/services. Routes : /admin/services
 * (api/app/routers/admin.py, services/admin.py), via api/admin.js.
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { useAdminServices, useServiceChanges } from '../../api/admin.js';
import QueryState from '../../components/QueryState.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { formatAmount } from '../../dates.js';
import {
  ActiveBadge,
  FormButtons,
  Notice,
  Problem,
  TextField,
  toCents,
  toDollars,
} from './shared.jsx';

const DURATIONS = [30, 45, 60];
const EMPTY = {
  name_fr: '',
  name_en: '',
  description_fr: '',
  description_en: '',
  duration_min: 60,
  price_cents: 0,
  deposit_cents: 0,
  is_initial_evaluation: false,
  is_active: true,
};

/** Services de la clinique (B-ADM-01) : un service déjà réservé est désactivé, jamais supprimé. */
export default function ServicesPage() {
  const { t, i18n } = useTranslation();
  const services = useAdminServices();
  const changes = useServiceChanges();
  // null : aucun formulaire ; EMPTY : nouveau service ; sinon le service modifié.
  const [editing, setEditing] = useState(null);
  const [notice, setNotice] = useState(null);
  const [problem, setProblem] = useState(null);
  const name = (service) => service[`name_${i18n.language}`];

  async function remove(service) {
    const question = t(
      service.in_use ? 'admin.services.confirmDeactivate' : 'admin.services.confirmDelete',
      { name: name(service) },
    );
    if (!window.confirm(question)) return;
    setProblem(null);
    try {
      const { outcome } = await changes.remove.mutateAsync(service.id);
      setNotice(t(`admin.services.${outcome}`, { name: name(service) }));
    } catch (error) {
      setProblem(error);
    }
  }

  function done(saved) {
    setEditing(null);
    setNotice(t('admin.saved', { name: name(saved) }));
  }

  return (
    <StaffPage
      title={t('admin.services.title')}
      intro={t('admin.services.intro')}
      aside={
        editing === null && (
          <button type="button" className="button button-lime" onClick={() => setEditing(EMPTY)}>
            {t('admin.services.new')}
          </button>
        )
      }
    >
      <Notice text={notice} onClose={() => setNotice(null)} />
      <Problem problem={problem} />
      {editing !== null && (
        <ServiceForm
          key={editing.id ?? 'nouveau'}
          service={editing}
          onCancel={() => setEditing(null)}
          onSaved={done}
        />
      )}
      <QueryState query={services}>
        {(list) =>
          list.length === 0 ? (
            <p className="area-card">{t('admin.services.empty')}</p>
          ) : (
            <div className="staff-table-wrap">
              <table className="staff-table">
                <caption className="visually-hidden">{t('admin.services.title')}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t('admin.services.name')}</th>
                    <th scope="col">{t('admin.services.duration')}</th>
                    <th scope="col">{t('admin.services.price')}</th>
                    <th scope="col">{t('admin.services.deposit')}</th>
                    <th scope="col">{t('admin.state')}</th>
                    <th scope="col">
                      <span className="visually-hidden">{t('admin.actions')}</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {list.map((service) => (
                    <tr key={service.id}>
                      <th scope="row">
                        {name(service)}
                        {service.is_initial_evaluation && (
                          <small className="admin-sub">{t('admin.services.initial')}</small>
                        )}
                      </th>
                      <td>{t('services.duration', { minutes: service.duration_min })}</td>
                      <td>{formatAmount(service.price_cents, i18n.language)}</td>
                      <td>{formatAmount(service.deposit_cents, i18n.language)}</td>
                      <td>
                        <ActiveBadge active={service.is_active} />
                      </td>
                      <td className="admin-row-actions">
                        <button
                          type="button"
                          className="link-button"
                          onClick={() => setEditing(service)}
                          aria-label={t('admin.editNamed', { name: name(service) })}
                        >
                          {t('admin.edit')}
                        </button>
                        {(service.is_active || !service.in_use) && (
                          <button
                            type="button"
                            className="link-button admin-danger"
                            onClick={() => remove(service)}
                            aria-label={t(
                              service.in_use ? 'admin.deactivateNamed' : 'admin.deleteNamed',
                              { name: name(service) },
                            )}
                          >
                            {t(service.in_use ? 'admin.deactivate' : 'admin.delete')}
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        }
      </QueryState>
    </StaffPage>
  );
}

/**
 * Créer ou modifier un service : noms et descriptions FR / EN, durée, prix et dépôt saisis en
 * dollars (envoyés en cents), évaluation initiale, actif.
 */
function ServiceForm({ service, onCancel, onSaved }) {
  const { t } = useTranslation();
  const changes = useServiceChanges();
  const [values, setValues] = useState({
    ...service,
    price: toDollars(service.price_cents),
    deposit: toDollars(service.deposit_cents),
  });
  const [problem, setProblem] = useState(null);
  const pending = changes.create.isPending || changes.update.isPending;
  const set = (field) => (event) =>
    setValues((current) => ({
      ...current,
      [field]: event.target.type === 'checkbox' ? event.target.checked : event.target.value,
    }));

  async function submit(event) {
    event.preventDefault();
    const price = toCents(values.price);
    const deposit = toCents(values.deposit);
    const texts = ['name_fr', 'name_en', 'description_fr', 'description_en'];
    if (texts.some((field) => !values[field].trim())) return setProblem('admin.services.required');
    if (price === null || deposit === null) return setProblem('admin.services.badAmount');
    if (deposit > price) return setProblem('admin.services.depositTooHigh');
    const body = {
      ...Object.fromEntries(texts.map((field) => [field, values[field].trim()])),
      duration_min: Number(values.duration_min),
      price_cents: price,
      deposit_cents: deposit,
      is_initial_evaluation: values.is_initial_evaluation,
      is_active: values.is_active,
    };
    setProblem(null);
    try {
      const saved = service.id
        ? await changes.update.mutateAsync({ id: service.id, body })
        : await changes.create.mutateAsync(body);
      onSaved(saved);
    } catch (error) {
      setProblem(error);
    }
  }

  const title = service.id ? t('admin.services.edit') : t('admin.services.new');
  return (
    <form className="area-card admin-form" onSubmit={submit} noValidate aria-label={title}>
      <h2>{title}</h2>
      <Problem problem={problem} />
      <div className="field-row">
        <TextField
          id="service-nom-fr"
          label={t('admin.services.nameFr')}
          value={values.name_fr}
          onChange={set('name_fr')}
        />
        <TextField
          id="service-nom-en"
          label={t('admin.services.nameEn')}
          value={values.name_en}
          onChange={set('name_en')}
          lang="en"
        />
      </div>
      <div className="field-row">
        <TextField
          id="service-description-fr"
          label={t('admin.services.descriptionFr')}
          value={values.description_fr}
          onChange={set('description_fr')}
          multiline
        />
        <TextField
          id="service-description-en"
          label={t('admin.services.descriptionEn')}
          value={values.description_en}
          onChange={set('description_en')}
          multiline
          lang="en"
        />
      </div>
      <div className="admin-three">
        <div className="field">
          <label htmlFor="service-duree">{t('admin.services.duration')}</label>
          <select id="service-duree" value={values.duration_min} onChange={set('duration_min')}>
            {DURATIONS.map((minutes) => (
              <option key={minutes} value={minutes}>
                {t('services.duration', { minutes })}
              </option>
            ))}
          </select>
        </div>
        <TextField
          id="service-prix"
          label={t('admin.services.priceDollars')}
          value={values.price}
          onChange={set('price')}
          inputMode="decimal"
        />
        <TextField
          id="service-depot"
          label={t('admin.services.depositDollars')}
          value={values.deposit}
          onChange={set('deposit')}
          inputMode="decimal"
        />
      </div>
      <label className="check">
        <input
          type="checkbox"
          checked={values.is_initial_evaluation}
          onChange={set('is_initial_evaluation')}
        />
        {t('admin.services.initial')}
      </label>
      <label className="check">
        <input type="checkbox" checked={values.is_active} onChange={set('is_active')} />
        {t('admin.services.offered')}
      </label>
      {service.in_use && <p className="muted">{t('admin.services.priceKept')}</p>}
      <FormButtons pending={pending} onCancel={onCancel} />
    </form>
  );
}
