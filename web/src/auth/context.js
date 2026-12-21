import { createContext, useContext } from 'react';

export const AuthContext = createContext(null);

/** { status: 'loading' | 'anonymous' | 'mfa' | 'ready', account, logIn, logOut, reload } */
export function useAuth() {
  return useContext(AuthContext);
}

export const THERAPIST_HOME = '/espace-therapeute';

/** Page d'arrivée d'un compte : l'espace thérapeute, sinon « Mon espace ». */
export function accountHome(account) {
  return account?.role === 'therapist' ? THERAPIST_HOME : '/compte';
}
