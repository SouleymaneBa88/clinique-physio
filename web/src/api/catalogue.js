import { useQuery } from '@tanstack/react-query';

import { api } from './client.js';

// La clinique a peu de services et de thérapeutes : une page de 50 les contient tous.
const ALL = 'limit=50';

export function useServices() {
  return useQuery({
    queryKey: ['services'],
    queryFn: ({ signal }) => api(`/services?${ALL}`, { signal }),
    select: (page) => page.items,
  });
}

/** Tous les thérapeutes, ou seulement ceux qui offrent un service. */
export function useTherapists(serviceId) {
  return useQuery({
    queryKey: ['therapists', serviceId],
    queryFn: ({ signal }) =>
      api(`/therapists?${ALL}${serviceId ? `&service=${serviceId}` : ''}`, { signal }),
    select: (page) => page.items,
  });
}

export function useSlots({ service, therapist, from, to }) {
  const query = new URLSearchParams({ service, from, to });
  if (therapist) query.set('therapist', therapist);
  return useQuery({
    queryKey: ['slots', service, therapist, from, to],
    queryFn: ({ signal }) => api(`/availability?${query}`, { signal }),
    select: (data) => data.slots,
    // Une plage peut être prise à tout moment : elle est redemandée à chaque visite.
    staleTime: 0,
  });
}
