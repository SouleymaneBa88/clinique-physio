/** Petits composants communs de l'application mobile : titre, bouton, champ, erreur et attente. */

import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
  type TextInputProps,
} from 'react-native';

import { colors } from '../theme';

/** Titre d'écran, annoncé comme titre aux lecteurs d'écran. */
export function Title({ children }: { children: string }) {
  return (
    <Text accessibilityRole="header" style={styles.title}>
      {children}
    </Text>
  );
}

type ButtonProps = {
  label: string;
  onPress: () => void;
  busy?: boolean;
  disabled?: boolean;
  secondary?: boolean;
};

/** Bouton principal ou secondaire ; `busy` affiche une roue et bloque le bouton. */
export function Button({ label, onPress, busy, disabled, secondary }: ButtonProps) {
  const off = Boolean(busy || disabled);
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: off, busy }}
      disabled={off}
      onPress={onPress}
      style={[styles.button, secondary && styles.secondary, off && styles.buttonOff]}
    >
      {busy ? (
        <ActivityIndicator color={secondary ? colors.brand : '#fff'} />
      ) : (
        <Text style={[styles.buttonText, secondary && styles.secondaryText]}>{label}</Text>
      )}
    </Pressable>
  );
}

/** Champ de saisie avec son étiquette. */
export function Field({ label, ...input }: { label: string } & TextInputProps) {
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <TextInput accessibilityLabel={label} style={styles.input} {...input} />
    </View>
  );
}

/** Message d'erreur traduit depuis un code de l'API ; annoncé aussitôt aux lecteurs d'écran. */
export function ErrorMessage({ code }: { code: string | null }) {
  const { t } = useTranslation();
  if (!code) {
    return null;
  }
  return (
    <Text accessibilityRole="alert" accessibilityLiveRegion="assertive" style={styles.error}>
      {t([`errors.${code}`, 'errors.unknown'])}
    </Text>
  );
}

const WAKING_AFTER_MS = 5000;

/** Indicateur d'attente ; après 5 s, explique que le serveur se réveille. */
export function Loading() {
  const { t } = useTranslation();
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), WAKING_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  return (
    <View style={styles.loading}>
      <ActivityIndicator color={colors.brand} />
      <Text accessibilityLiveRegion="polite" style={styles.text}>
        {t(slow ? 'common.waking' : 'common.loading')}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  title: { fontSize: 24, fontWeight: '600', color: colors.brand },
  button: {
    minHeight: 48,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: 16,
    borderRadius: 4,
    backgroundColor: colors.brand,
  },
  secondary: { borderWidth: 1, borderColor: colors.brand, backgroundColor: colors.background },
  secondaryText: { color: colors.brand },
  buttonOff: { opacity: 0.6 },
  buttonText: { fontSize: 16, fontWeight: '600', color: '#fff' },
  field: { gap: 4 },
  label: { fontSize: 16, color: colors.ink },
  input: {
    minHeight: 48,
    paddingHorizontal: 12,
    borderWidth: 1,
    borderColor: colors.muted,
    borderRadius: 4,
    fontSize: 16,
    color: colors.ink,
  },
  error: { fontSize: 16, color: colors.error },
  loading: { flex: 1, justifyContent: 'center', alignItems: 'center', gap: 16, padding: 24 },
  text: { fontSize: 16, color: colors.ink, textAlign: 'center' },
});
