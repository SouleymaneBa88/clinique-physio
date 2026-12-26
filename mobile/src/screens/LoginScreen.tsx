/**
 * Écran de connexion du patient (B-AUTH-02). Route : POST /auth/login avec client_app « mobile ».
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, Text } from 'react-native';

import { session } from '../api';
import { FormScreen } from '../components/FormScreen';
import { Button, ErrorMessage, Field, Title } from '../components/ui';
import { colors } from '../theme';
import { useSubmit } from '../useSubmit';

type Props = { notice: string | null; onLoggedIn: () => Promise<void> };

/**
 * Courriel et mot de passe ; `notice` explique pourquoi on revient ici (session finie, compte du
 * personnel).
 */
export function LoginScreen({ notice, onLoggedIn }: Props) {
  const { t } = useTranslation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const { sending, error, submit } = useSubmit(async () => {
    await session.logIn(email.trim(), password);
    await onLoggedIn();
  });

  return (
    <FormScreen>
      <Text style={styles.clinic}>{t('clinic')}</Text>
      <Title>{t('login.title')}</Title>
      <ErrorMessage code={sending ? null : (error ?? notice)} />
      <Field
        label={t('fields.email')}
        value={email}
        onChangeText={setEmail}
        autoCapitalize="none"
        autoCorrect={false}
        autoComplete="email"
        keyboardType="email-address"
      />
      <Field
        label={t('fields.password')}
        value={password}
        onChangeText={setPassword}
        autoComplete="current-password"
        secureTextEntry
        onSubmitEditing={email && password ? submit : undefined}
      />
      <Button label={t('login.submit')} onPress={submit} busy={sending} disabled={!email || !password} />
      <Text style={styles.help}>{t('login.help')}</Text>
    </FormScreen>
  );
}

const styles = StyleSheet.create({
  clinic: { fontSize: 16, color: colors.ink },
  help: { fontSize: 14, color: colors.muted },
});
