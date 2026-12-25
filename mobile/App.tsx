/**
 * Application mobile du patient (Expo / React Native) : connexion, vérification en deux étapes si
 * le compte l'a activée, puis la liste de ses prochains rendez-vous. Réservé au rôle patient ; la
 * réservation et le paiement se font sur le site web.
 */

import './src/i18n';

import { StatusBar } from 'expo-status-bar';
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import { session } from './src/api';
import { FormScreen } from './src/components/FormScreen';
import { Button, ErrorMessage, Loading } from './src/components/ui';
import { AppointmentsScreen } from './src/screens/AppointmentsScreen';
import { LoginScreen } from './src/screens/LoginScreen';
import { MfaScreen } from './src/screens/MfaScreen';
import { colors } from './src/theme';
import { errorCode } from './src/useSubmit';

type Screen =
  | { name: 'loading' }
  | { name: 'error'; code: string }
  | { name: 'login'; notice: string | null }
  | { name: 'mfa' }
  | { name: 'appointments' };

/**
 * Petite machine à états des écrans (chargement, erreur, connexion, code, rendez-vous), sans
 * bibliothèque de navigation. Au lancement, reprend la session gardée dans le coffre du téléphone.
 */
export default function App() {
  const { t } = useTranslation();
  const [screen, setScreen] = useState<Screen>({ name: 'loading' });

  const logOut = useCallback(async (notice: string | null = null) => {
    setScreen({ name: 'login', notice });
    await session.logOut().catch(() => {});
  }, []);

  /** Choisit l'écran selon le compte. */
  const open = useCallback(
    () =>
      session.account().then((account) => {
        if (account.role !== 'patient') {
          return logOut('wrong_role');
        }
        setScreen(account.mfa_required ? { name: 'mfa' } : { name: 'appointments' });
      }),
    [logOut],
  );

  /** Au lancement : reprend la session gardée dans le coffre du téléphone. */
  const resume = useCallback(
    () =>
      session
        .hasSession()
        .then((found) => (found ? open() : setScreen({ name: 'login', notice: null })))
        .catch((problem) => {
          const code = errorCode(problem);
          setScreen(
            code === 'not_authenticated' ? { name: 'login', notice: code } : { name: 'error', code },
          );
        }),
    [open],
  );

  useEffect(() => {
    resume();
  }, [resume]);

  const endSession = useCallback(() => {
    setScreen({ name: 'login', notice: 'not_authenticated' });
  }, []);

  function retry() {
    setScreen({ name: 'loading' });
    resume();
  }

  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.container}>
        {screen.name === 'loading' && <Loading />}
        {screen.name === 'error' && (
          <FormScreen>
            <ErrorMessage code={screen.code} />
            <Button label={t('common.retry')} onPress={retry} />
            <Button secondary label={t('common.logout')} onPress={() => logOut()} />
          </FormScreen>
        )}
        {screen.name === 'login' && <LoginScreen notice={screen.notice} onLoggedIn={open} />}
        {screen.name === 'mfa' && <MfaScreen onVerified={open} onLogOut={() => logOut()} />}
        {screen.name === 'appointments' && (
          <AppointmentsScreen onLogOut={() => logOut()} onSessionEnded={endSession} />
        )}
        <StatusBar style="dark" />
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.background },
});
