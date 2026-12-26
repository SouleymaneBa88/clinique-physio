/**
 * Écran du code à 6 chiffres de la vérification en deux étapes. Route : POST /auth/mfa/verify
 * (api/app/routers/mfa.py).
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, Text } from 'react-native';

import { session } from '../api';
import { FormScreen } from '../components/FormScreen';
import { Button, ErrorMessage, Field, Title } from '../components/ui';
import { colors } from '../theme';
import { useSubmit } from '../useSubmit';

type Props = { onVerified: () => Promise<void>; onLogOut: () => void };

/** Affiché seulement aux patients qui ont activé la vérification en deux étapes sur le site. */
export function MfaScreen({ onVerified, onLogOut }: Props) {
  const { t } = useTranslation();
  const [code, setCode] = useState('');
  const { sending, error, submit } = useSubmit(async () => {
    await session.verifyCode(code);
    await onVerified();
  });

  return (
    <FormScreen>
      <Title>{t('mfa.title')}</Title>
      <Text style={styles.text}>{t('mfa.hint')}</Text>
      <ErrorMessage code={error} />
      <Field
        label={t('mfa.code')}
        value={code}
        onChangeText={(text) => setCode(text.replace(/\D/g, ''))}
        keyboardType="number-pad"
        autoComplete="one-time-code"
        maxLength={6}
      />
      <Button label={t('mfa.submit')} onPress={submit} busy={sending} disabled={code.length !== 6} />
      <Button secondary label={t('common.logout')} onPress={onLogOut} />
    </FormScreen>
  );
}

const styles = StyleSheet.create({ text: { fontSize: 16, color: colors.ink } });
