import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useState } from 'react';

import { api, onSessionEnd, refresh, setAccessToken } from '../api/client.js';
import { AuthContext } from './context.js';

// Simple indice, sans donnée personnelle : évite un appel inutile aux visiteurs.
const HINT = 'session';
// Des données de santé sur un ordinateur partagé : la session se ferme après 30 min sans geste.
export const IDLE_LIMIT = 30 * 60 * 1000;
// Le personnel voit des dossiers : l'API ferme sa session après 15 min, la page aussi.
export const STAFF_IDLE_LIMIT = 15 * 60 * 1000;
const ACTIVITY = ['pointerdown', 'keydown', 'scroll', 'touchstart'];

export default function AuthProvider({ children }) {
  const queryClient = useQueryClient();
  const [account, setAccount] = useState(null);
  const [restoring, setRestoring] = useState(() => localStorage.getItem(HINT) !== null);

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

  useEffect(() => {
    if (!account) return undefined;
    let last = Date.now();
    const touch = () => {
      last = Date.now();
    };
    ACTIVITY.forEach((name) => window.addEventListener(name, touch, { passive: true }));
    const limit = account.role === 'patient' ? IDLE_LIMIT : STAFF_IDLE_LIMIT;
    const timer = setInterval(() => {
      if (Date.now() - last > limit) logOut();
    }, 30 * 1000);
    return () => {
      clearInterval(timer);
      ACTIVITY.forEach((name) => window.removeEventListener(name, touch));
    };
  }, [account, logOut]);

  const value = useMemo(() => {
    let status = 'anonymous';
    if (restoring) status = 'loading';
    else if (account) status = account.mfa_required ? 'mfa' : 'ready';
    return { status, account, logIn, logOut, reload };
  }, [restoring, account, logIn, logOut, reload]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
