/**
 * La session unique de l'application, branchée sur le coffre du téléphone (expo-secure-store).
 * L'adresse de l'API vient de EXPO_PUBLIC_API_URL.
 */

import * as SecureStore from 'expo-secure-store';

import { createSession } from './session';

const KEY = 'refresh_token';

// Trousseau d'iOS ou Keystore d'Android. Le jeton ne part ni en sauvegarde ni sur un autre appareil.
const options = { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY };

/** Session de l'application : voir createSession dans session.ts. */
export const session = createSession(process.env.EXPO_PUBLIC_API_URL, {
  read: () => SecureStore.getItemAsync(KEY, options),
  write: (token) => SecureStore.setItemAsync(KEY, token, options),
  clear: () => SecureStore.deleteItemAsync(KEY, options),
});
