import { createContext, useContext } from 'react';

export const AuthContext = createContext(null);

/** { status: 'loading' | 'anonymous' | 'mfa' | 'ready', account, logIn, logOut, reload } */
export function useAuth() {
  return useContext(AuthContext);
}
