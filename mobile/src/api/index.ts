import * as SecureStore from 'expo-secure-store';

import { createSession } from './session';

const KEY = 'refresh_token';

// Trousseau d'iOS ou Keystore d'Android. Le jeton ne part ni en sauvegarde ni sur un autre appareil.
const options = { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY };

export const session = createSession(process.env.EXPO_PUBLIC_API_URL, {
  read: () => SecureStore.getItemAsync(KEY, options),
  write: (token) => SecureStore.setItemAsync(KEY, token, options),
  clear: () => SecureStore.deleteItemAsync(KEY, options),
});
