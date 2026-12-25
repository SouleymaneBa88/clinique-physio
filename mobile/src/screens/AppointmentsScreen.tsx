/**
 * Prochains rendez-vous du patient (B-BKG-05). Route : GET /me/appointments?period=upcoming
 * (api/app/routers/me.py). Tirer vers le bas recharge la liste.
 */

import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { FlatList, RefreshControl, StyleSheet, Text, View } from 'react-native';

import { session } from '../api';
import type { Appointment, AppointmentPage } from '../api/session';
import { Button, ErrorMessage, Loading, Title } from '../components/ui';
import { formatDay, formatPrice, formatTime } from '../format';
import { colors } from '../theme';
import { errorCode } from '../useSubmit';

type Props = { onLogOut: () => void; onSessionEnded: () => void };

/** Charge la liste ; une session finie renvoie à la connexion (onSessionEnded). */
export function AppointmentsScreen({ onLogOut, onSessionEnded }: Props) {
  const { t } = useTranslation();
  const [page, setPage] = useState<AppointmentPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(
    () =>
      session.upcomingAppointments().then(
        (received) => {
          setPage(received);
          setError(null);
        },
        (problem) => {
          const code = errorCode(problem);
          if (code === 'not_authenticated') {
            onSessionEnded();
          } else {
            setError(code);
          }
        },
      ),
    [onSessionEnded],
  );

  useEffect(() => {
    load();
  }, [load]);

  async function refresh() {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  }

  if (!page && !error) {
    return <Loading />;
  }

  const hidden = page !== null && page.total > page.items.length;
  return (
    <FlatList
      data={page?.items ?? []}
      keyExtractor={(item) => item.id}
      renderItem={({ item }) => <AppointmentCard appointment={item} />}
      contentContainerStyle={styles.content}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} />}
      ListHeaderComponent={
        <View style={styles.header}>
          <Title>{t('appointments.title')}</Title>
          <Text style={styles.muted}>{t('appointments.timezone')}</Text>
          <ErrorMessage code={error} />
          {error && <Button label={t('common.retry')} onPress={refresh} busy={refreshing} />}
        </View>
      }
      ListEmptyComponent={page ? <Text style={styles.text}>{t('appointments.empty')}</Text> : undefined}
      ListFooterComponent={
        <View style={styles.header}>
          {hidden && (
            <Text style={styles.muted}>{t('appointments.more', { count: page.items.length })}</Text>
          )}
          <Button secondary label={t('common.logout')} onPress={onLogOut} />
        </View>
      }
    />
  );
}

/** Un rendez-vous : jour, heures, service, thérapeute, prix et état. */
function AppointmentCard({ appointment }: { appointment: Appointment }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const service = language === 'en' ? appointment.service_name_en : appointment.service_name_fr;
  return (
    <View accessible style={styles.card}>
      <Text style={styles.day}>{formatDay(appointment.start, language)}</Text>
      <Text style={styles.text}>
        {formatTime(appointment.start, language)} - {formatTime(appointment.end, language)}
      </Text>
      <Text style={styles.text}>{service}</Text>
      <Text style={styles.text}>{t('appointments.with', { name: appointment.therapist_name })}</Text>
      <Text style={styles.text}>
        {t('appointments.price', { price: formatPrice(appointment.price_cents, language) })}
      </Text>
      <Text style={styles.status}>{t(`appointments.status.${appointment.status}`)}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  content: { padding: 24, gap: 16 },
  header: { gap: 12 },
  card: { gap: 4, padding: 16, borderWidth: 1, borderColor: colors.line, borderRadius: 4 },
  day: { fontSize: 18, fontWeight: '600', color: colors.ink },
  text: { fontSize: 16, color: colors.ink },
  status: { fontSize: 16, fontWeight: '600', color: colors.brand },
  muted: { fontSize: 14, color: colors.muted },
});
