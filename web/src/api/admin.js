/**
 * Appels de l'administration pour les services, les salles et le personnel (B-ADM-01). Routes :
 * /admin/services, /admin/rooms, /admin/staff (api/app/routers/admin.py). Utilisé par
 * pages/admin/ServicesPage.jsx, RoomsPage.jsx et StaffListPage.jsx.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from './client.js';

/**
 * Administration de la clinique (B-ADM-01) : services, salles et personnel.
 * Chaque modification recharge la liste concernée, et le catalogue public pour les services.
 */
function useList(key, path) {
  return useQuery({
    queryKey: ['admin', key],
    queryFn: ({ signal }) => api(path, { signal }),
  });
}

/**
 * Créer, modifier et supprimer (ou désactiver) un élément de cette liste, puis rafraîchir la liste
 * et les listes liées (alsoRefresh).
 */
function useChanges(key, path, alsoRefresh = []) {
  const client = useQueryClient();
  const refresh = () =>
    Promise.all(
      [['admin', key], ...alsoRefresh].map((queryKey) => client.invalidateQueries({ queryKey })),
    );

  return {
    create: useMutation({
      mutationFn: (body) => api(path, { method: 'POST', body }),
      onSuccess: refresh,
    }),
    update: useMutation({
      mutationFn: ({ id, body }) => api(`${path}/${id}`, { method: 'PUT', body }),
      onSuccess: refresh,
    }),
    remove: useMutation({
      mutationFn: (id) => api(`${path}/${id}`, { method: 'DELETE' }),
      onSuccess: refresh,
    }),
  };
}

/** Tous les services, désactivés compris. */
export const useAdminServices = () => useList('services', '/admin/services');
/** Changer un service ; rafraîchit aussi le catalogue public et le personnel (services offerts). */
export const useServiceChanges = () =>
  useChanges('services', '/admin/services', [['services'], ['admin', 'staff']]);

/** Toutes les salles, désactivées comprises. */
export const useAdminRooms = () => useList('rooms', '/admin/rooms');
/** Créer, renommer, désactiver ou supprimer une salle. */
export const useRoomChanges = () => useChanges('rooms', '/admin/rooms');

/** Comptes du personnel. */
export const useStaff = () => useList('staff', '/admin/staff');
/**
 * Créer ou modifier un compte du personnel, et renvoyer son invitation ; rafraîchit aussi la liste
 * publique des thérapeutes.
 */
export function useStaffChanges() {
  const changes = useChanges('staff', '/admin/staff', [['therapists']]);
  return {
    ...changes,
    /** Nouveau lien pour choisir son mot de passe, valable 72 h. */
    invite: useMutation({
      mutationFn: (id) => api(`/admin/staff/${id}/invitation`, { method: 'POST' }),
    }),
  };
}
