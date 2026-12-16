import './src/i18n';

import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { isServiceAvailable } from './src/api/client';

type ServiceState = 'loading' | 'ok' | 'error';

export default function App() {
  const { t } = useTranslation();
  const [state, setState] = useState<ServiceState>('loading');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    isServiceAvailable().then((available) => {
      if (active) {
        setState(available ? 'ok' : 'error');
      }
    });
    return () => {
      active = false;
    };
  }, [attempt]);

  function retry() {
    setState('loading');
    setAttempt((current) => current + 1);
  }

  return (
    <View style={styles.container}>
      <Text accessibilityRole="header" style={styles.title}>
        {t('clinic')}
      </Text>
      <Text accessibilityLiveRegion="polite" style={styles.text}>
        {t('status.label')} : {t(`status.${state}`)}
      </Text>
      {state === 'error' && (
        <Pressable accessibilityRole="button" onPress={retry} style={styles.button}>
          <Text style={styles.buttonText}>{t('retry')}</Text>
        </Pressable>
      )}
      <StatusBar style="dark" />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, justifyContent: 'center', padding: 24, gap: 16, backgroundColor: '#fff' },
  title: { fontSize: 24, fontWeight: '600', color: '#1f4e5f' },
  text: { fontSize: 16, color: '#1b2a30' },
  button: {
    minHeight: 48,
    justifyContent: 'center',
    alignItems: 'center',
    borderRadius: 4,
    backgroundColor: '#1f4e5f',
  },
  buttonText: { fontSize: 16, fontWeight: '600', color: '#fff' },
});
