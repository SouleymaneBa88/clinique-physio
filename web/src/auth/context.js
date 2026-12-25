/** Contexte de la session (rempli par AuthProvider.jsx) et pages d'arrivée de chaque rôle. */

import { createContext, useContext } from 'react';

export const AuthContext = createContext(null);

/**
 * { status: 'loading' | 'anonymous' | 'mfa' | 'ready', account, logIn, logOut, reload,
 *   idleDeadline (heure de la déconnexion pour inactivité, pendant l'avertissement), stayActive }
 */
export function useAuth() {
  return useContext(AuthContext);
}

export const THERAPIST_HOME = '/espace-therapeute';
export const ADMIN_HOME = '/administration';

/** Page d'arrivée d'un compte : son espace du personnel, sinon « Mon espace ». */
export function accountHome(account) {
  if (account?.role === 'therapist') return THERAPIST_HOME;
  if (account?.role === 'admin') return ADMIN_HOME;
  return '/compte';
}
