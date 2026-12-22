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

export const useAdminServices = () => useList('services', '/admin/services');
export const useServiceChanges = () =>
  useChanges('services', '/admin/services', [['services'], ['admin', 'staff']]);

export const useAdminRooms = () => useList('rooms', '/admin/rooms');
export const useRoomChanges = () => useChanges('rooms', '/admin/rooms');

export const useStaff = () => useList('staff', '/admin/staff');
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
