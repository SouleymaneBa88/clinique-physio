/**
 * Rapports et journal d'audit de l'administration (B-ADM-02, B-ADM-03). Routes :
 * /admin/reports/activity et /admin/audit* (api/app/routers/admin.py, services/reports.py). Utilisé
 * par pages/admin/DashboardPage.jsx, ReportsPage.jsx et AuditPage.jsx.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { api } from './client.js';

/**
 * Tableau de bord de l'administrateur : rapports agrégés (B-ADM-02) et journal d'audit
 * (B-ADM-03). Chaque lecture est journalisée par l'API ; rien n'est gardé après la session.
 */
function withQuery(path, params) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') query.set(key, value);
  }
  const text = query.toString();
  return text ? `${path}?${text}` : path;
}

/**
 * Rapport d'activité d'une période (au plus un an), comparée à la précédente. Sans dates : les 8
 * dernières semaines.
 */
export function useActivityReport({ from, to } = {}) {
  return useQuery({
    queryKey: ['admin', 'report', from ?? null, to ?? null],
    queryFn: ({ signal }) => api(withQuery('/admin/reports/activity', { from, to }), { signal }),
    placeholderData: keepPreviousData,
  });
}

/** Lignes du journal d'audit selon les filtres (période, personne, patient, action), paginées. */
export function useAuditLog(filters) {
  return useQuery({
    queryKey: ['admin', 'audit', filters],
    queryFn: ({ signal }) => api(withQuery('/admin/audit', filters), { signal }),
    placeholderData: keepPreviousData,
  });
}

/**
 * Accès inhabituels de la période : 20 dossiers ou plus ouverts en 15 minutes par une même
 * personne.
 */
export function useAuditAlerts({ from, to } = {}, options = {}) {
  return useQuery({
    queryKey: ['admin', 'alerts', from ?? null, to ?? null],
    queryFn: ({ signal }) => api(withQuery('/admin/audit/alerts', { from, to }), { signal }),
    ...options,
  });
}

/** Noms d'actions présents dans le journal, pour la liste du filtre. */
export function useAuditActions() {
  return useQuery({
    queryKey: ['admin', 'audit-actions'],
    queryFn: ({ signal }) => api('/admin/audit/actions', { signal }),
    staleTime: 60_000,
  });
}
