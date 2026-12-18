import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from './client.js';

/** Rendez-vous du patient connecté, à venir ou passés. */
export function useMyAppointments(period = 'upcoming') {
  return useQuery({
    queryKey: ['me', 'appointments', period],
    queryFn: ({ signal }) => api(`/me/appointments?period=${period}&limit=10`, { signal }),
    select: (page) => page.items,
  });
}

/** Le programme en cours, ou null s'il n'y en a pas encore. */
export function useProgram() {
  return useQuery({
    queryKey: ['me', 'program'],
    queryFn: async ({ signal }) => {
      try {
        return await api('/me/program', { signal });
      } catch (error) {
        if (error.code === 'no_program') return null;
        throw error;
      }
    },
  });
}

/** Coche une séance. L'identifiant vient du navigateur : un second envoi ne crée rien. */
export function useLogSession() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (itemId) =>
      api('/me/program/logs', {
        method: 'POST',
        body: { id: crypto.randomUUID(), program_item_id: itemId },
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['me', 'program'] }),
  });
}
