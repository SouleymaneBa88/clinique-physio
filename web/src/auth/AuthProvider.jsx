/**
 * Session du site, fournie à toute l'application par AuthContext (lire avec useAuth).
 * Fonctionnalités : B-AUTH-02 (session sûre) et B-AUTH-04 (MFA du personnel). Routes : /auth/login,
 * /auth/refresh (par api/client.js), /auth/me et /auth/logout.
 */

import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { api, onSessionEnd, refresh, setAccessToken } from '../api/client.js';
import { AuthContext } from './context.js';

// Simple indice, sans donnée personnelle : évite un appel inutile aux visiteurs.
const HINT = 'session';
// Des données de santé sur un ordinateur partagé : la session se ferme après 30 min sans geste.
export const IDLE_LIMIT = 30 * 60 * 1000;
// Le personnel voit des dossiers : l'API ferme sa session après 15 min, la page aussi.
export const STAFF_IDLE_LIMIT = 15 * 60 * 1000;
const ACTIVITY = ['pointerdown', 'keydown', 'scroll', 'touchstart'];
// Prévenu 2 minutes avant : il peut rester connecté, et un brouillon en cours est enregistré.
export const IDLE_WARNING = 2 * 60 * 1000;

/**
 * Rétablit la session au chargement, connecte et déconnecte, et ferme la session après une période
 * sans activité (30 min pour un patient, 15 min pour le personnel, avertissement 2 min avant). À la
 * fin d'une session, vide le cache de TanStack Query.
 */
export default function AuthProvider({ children }) {
  const queryClient = useQueryClient();
  const [account, setAccount] = useState(null);
  const [restoring, setRestoring] = useState(() => localStorage.getItem(HINT) !== null);
  // Heure de la déconnexion pour inactivité, connue seulement pendant l'avertissement.
  const [idleDeadline, setIdleDeadline] = useState(null);
  const lastActivity = useRef(0);

  const reload = useCallback(async () => {
    const current = await api('/auth/me');
    setAccount(current);
    return current;
  }, []);

  const forget = useCallback(() => {
    setAccessToken(null);
    localStorage.removeItem(HINT);
    setAccount(null);
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    if (!restoring) return;
    refresh()
      .then((tokens) => (tokens ? reload() : forget()))
      // API injoignable : l'indice reste, la session reviendra au prochain chargement.
      .catch(() => {})
      .finally(() => setRestoring(false));
  }, [restoring, reload, forget]);

  const logIn = useCallback(
    async (email, password) => {
      const tokens = await api('/auth/login', {
        method: 'POST',
        body: { email, password, client_app: 'web' },
      });
      setAccessToken(tokens.access_token);
      localStorage.setItem(HINT, '1');
      return reload();
    },
    [reload],
  );

  const logOut = useCallback(async () => {
    // Même si l'API ne répond pas, cette page oublie la session.
    await api('/auth/logout', { method: 'POST' }).catch(() => {});
    forget();
  }, [forget]);

  // Un renouvellement refusé ailleurs (autre onglet, session révoquée) ferme celle-ci.
  useEffect(() => onSessionEnd(forget), [forget]);

  const stayActive = useCallback(() => {
    lastActivity.current = Date.now();
    setIdleDeadline(null);
  }, []);

  useEffect(() => {
    if (!account) return undefined;
    lastActivity.current = Date.now();
    const touch = () => {
      lastActivity.current = Date.now();
    };
    ACTIVITY.forEach((name) => window.addEventListener(name, touch, { passive: true }));
    const limit = account.role === 'patient' ? IDLE_LIMIT : STAFF_IDLE_LIMIT;
    const timer = setInterval(() => {
      const deadline = lastActivity.current + limit;
      if (Date.now() > deadline) {
        setIdleDeadline(null);
        logOut();
      } else {
        setIdleDeadline(Date.now() > deadline - IDLE_WARNING ? deadline : null);
      }
    }, 1000);
    return () => {
      clearInterval(timer);
      setIdleDeadline(null);
      ACTIVITY.forEach((name) => window.removeEventListener(name, touch));
    };
  }, [account, logOut]);

  const value = useMemo(() => {
    let status = 'anonymous';
    if (restoring) status = 'loading';
    else if (account) status = account.mfa_required ? 'mfa' : 'ready';
    return { status, account, logIn, logOut, reload, idleDeadline, stayActive };
  }, [restoring, account, logIn, logOut, reload, idleDeadline, stayActive]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
