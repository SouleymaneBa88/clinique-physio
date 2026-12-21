import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { api } from './client.js';
import { isId } from './me.js';

// Plafond de l'API pour une page.
export const PAGE_SIZE = 50;

/** Ses rendez-vous d'une journée à la clinique (AAAA-MM-JJ). */
export function useTherapistSchedule(day) {
  return useQuery({
    queryKey: ['therapist', 'schedule', day],
    queryFn: ({ signal }) => api(`/therapist/schedule?date=${day}`, { signal }),
    select: (data) => data.appointments,
    // Une arrivée ou une annulation peut survenir à tout moment.
    staleTime: 0,
  });
}

/** Ses patients, triés par nom, une page à la fois. */
export function useCarePatients(page) {
  return useQuery({
    queryKey: ['therapist', 'patients', page],
    queryFn: ({ signal }) =>
      api(`/therapist/patients?limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}`, { signal }),
    placeholderData: keepPreviousData,
  });
}

/** Dossier d'un patient suivi ; 404 sans relation de soins. Chaque ouverture est journalisée. */
export function usePatientRecord(id) {
  return useQuery({
    queryKey: ['therapist', 'patient', id],
    queryFn: ({ signal }) => api(`/therapist/patients/${id}`, { signal }),
    enabled: isId(id),
  });
}

/** Ses rendez-vous avec tous les thérapeutes, le plus récent d'abord. */
export function usePatientHistory(id) {
  return useQuery({
    queryKey: ['therapist', 'patient', id, 'appointments'],
    queryFn: ({ signal }) =>
      api(`/therapist/patients/${id}/appointments?limit=${PAGE_SIZE}`, { signal }),
    enabled: isId(id),
  });
}

/** Ses programmes d'exercices, le plus récent d'abord. */
export function usePatientPrograms(id) {
  return useQuery({
    queryKey: ['therapist', 'patient', id, 'programs'],
    queryFn: ({ signal }) => api(`/therapist/patients/${id}/programs`, { signal }),
    enabled: isId(id),
  });
}
