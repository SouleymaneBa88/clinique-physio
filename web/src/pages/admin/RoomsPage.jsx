/**
 * Salles (B-ADM-01, B-AVL-04), adresse /administration/salles. Routes : /admin/rooms
 * (api/app/routers/admin.py, services/admin.py), via api/admin.js.
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { useAdminRooms, useRoomChanges } from '../../api/admin.js';
import QueryState from '../../components/QueryState.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { ActiveBadge, FormButtons, Notice, Problem, TextField } from './shared.jsx';

/** Salles de la clinique (B-ADM-01) : une salle déjà réservée est désactivée, jamais supprimée. */
export default function RoomsPage() {
  const { t } = useTranslation();
  const rooms = useAdminRooms();
  const changes = useRoomChanges();
  // null : aucun formulaire ; {} : nouvelle salle ; sinon la salle modifiée.
  const [editing, setEditing] = useState(null);
  const [notice, setNotice] = useState(null);
  const [problem, setProblem] = useState(null);

  async function remove(room) {
    const key = room.in_use ? 'admin.rooms.confirmDeactivate' : 'admin.rooms.confirmDelete';
    if (!window.confirm(t(key, { name: room.name }))) return;
    setProblem(null);
    try {
      const { outcome } = await changes.remove.mutateAsync(room.id);
      setNotice(t(`admin.rooms.${outcome}`, { name: room.name }));
    } catch (error) {
      setProblem(error);
    }
  }

  async function reactivate(room) {
    setProblem(null);
    try {
      await changes.update.mutateAsync({ id: room.id, body: { name: room.name, is_active: true } });
      setNotice(t('admin.saved', { name: room.name }));
    } catch (error) {
      setProblem(error);
    }
  }

  return (
    <StaffPage
      title={t('admin.rooms.title')}
      intro={t('admin.rooms.intro')}
      aside={
        editing === null && (
          <button type="button" className="button button-lime" onClick={() => setEditing({})}>
            {t('admin.rooms.new')}
          </button>
        )
      }
    >
      <Notice text={notice} onClose={() => setNotice(null)} />
      <Problem problem={problem} />
      {editing !== null && (
        <RoomForm
          key={editing.id ?? 'nouvelle'}
          room={editing}
          onCancel={() => setEditing(null)}
          onSaved={(saved) => {
            setEditing(null);
            setNotice(t('admin.saved', { name: saved.name }));
          }}
        />
      )}
      <QueryState query={rooms}>
        {(list) =>
          list.length === 0 ? (
            <p className="area-card">{t('admin.rooms.empty')}</p>
          ) : (
            <div className="staff-table-wrap">
              <table className="staff-table">
                <caption className="visually-hidden">{t('admin.rooms.title')}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t('admin.rooms.name')}</th>
                    <th scope="col">{t('admin.state')}</th>
                    <th scope="col">
                      <span className="visually-hidden">{t('admin.actions')}</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {list.map((room) => (
                    <tr key={room.id}>
                      <th scope="row">{room.name}</th>
                      <td>
                        <ActiveBadge active={room.is_active} />
                      </td>
                      <td className="admin-row-actions">
                        <button
                          type="button"
                          className="link-button"
                          onClick={() => setEditing(room)}
                          aria-label={t('admin.editNamed', { name: room.name })}
                        >
                          {t('admin.rename')}
                        </button>
                        {room.is_active ? (
                          <button
                            type="button"
                            className="link-button admin-danger"
                            onClick={() => remove(room)}
                            aria-label={t(
                              room.in_use ? 'admin.deactivateNamed' : 'admin.deleteNamed',
                              { name: room.name },
                            )}
                          >
                            {t(room.in_use ? 'admin.deactivate' : 'admin.delete')}
                          </button>
                        ) : (
                          <button
                            type="button"
                            className="link-button"
                            onClick={() => reactivate(room)}
                            aria-label={t('admin.reactivateNamed', { name: room.name })}
                          >
                            {t('admin.reactivate')}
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

/** Créer ou renommer une salle. */
function RoomForm({ room, onCancel, onSaved }) {
  const { t } = useTranslation();
  const changes = useRoomChanges();
  const [name, setName] = useState(room.name ?? '');
  const [problem, setProblem] = useState(null);
  const pending = changes.create.isPending || changes.update.isPending;

  async function submit(event) {
    event.preventDefault();
    if (!name.trim()) return setProblem('admin.rooms.required');
    const body = { name: name.trim(), is_active: room.is_active ?? true };
    setProblem(null);
    try {
      const saved = room.id
        ? await changes.update.mutateAsync({ id: room.id, body })
        : await changes.create.mutateAsync(body);
      onSaved(saved);
    } catch (error) {
      setProblem(error);
    }
  }

  const title = room.id ? t('admin.rooms.edit') : t('admin.rooms.new');
  return (
    <form className="area-card admin-form" onSubmit={submit} noValidate aria-label={title}>
      <h2>{title}</h2>
      <Problem problem={problem} />
      <TextField
        id="salle-nom"
        label={t('admin.rooms.name')}
        value={name}
        maxLength={100}
        onChange={(event) => setName(event.target.value)}
      />
      <FormButtons pending={pending} onCancel={onCancel} />
    </form>
  );
}
