import { router } from 'expo-router';
import { Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { Card, SectionTitle, useColors } from '@/components/ui';
import { ageInMonths, breedSummary, DEFAULT_DOG, formatAge, type DogProfile } from '@/lib/dog';
import { DEFAULT_ROUTINE, slotsFor, type DayLog, type Routine, type TaskKind } from '@/lib/routine';
import { KEYS, todayIso, usePersistentState } from '@/lib/storage';

const EMOJI: Record<TaskKind, string> = { meal: '🍖', walk: '🦮', play: '🎾' };

export default function TodayScreen() {
  const c = useColors();
  const today = todayIso();
  const [dog] = usePersistentState<DogProfile>(KEYS.dog, DEFAULT_DOG);
  const [routine, setRoutine] = usePersistentState<Routine>(KEYS.routine, DEFAULT_ROUTINE);
  const [log, setLog] = usePersistentState<DayLog>(KEYS.day(today), {});

  const slots = slotsFor(routine);
  const done = slots.filter((s) => log[s.id]).length;

  const toggle = (id: string) =>
    setLog((prev) => {
      const next = { ...prev };
      if (next[id]) delete next[id];
      else next[id] = new Date().toISOString();
      return next;
    });

  const adjust = (key: keyof Routine, delta: number) =>
    setRoutine((r) => ({ ...r, [key]: Math.max(0, Math.min(5, r[key] + delta)) }));

  return (
    <ScrollView style={{ backgroundColor: c.background }} contentContainerStyle={styles.container}>
      <Card>
        <Pressable
          onPress={() => router.push('/dog')}
          accessibilityRole="button"
          accessibilityLabel={dog.name ? `Open ${dog.name}'s profile` : 'Add your dog'}
          style={styles.dogRow}>
          {dog.photoUri ? (
            <Image source={{ uri: dog.photoUri }} style={styles.avatar} />
          ) : (
            <View style={[styles.avatar, styles.avatarEmpty, { borderColor: c.border }]}>
              <Text style={{ fontSize: 28 }}>🐶</Text>
            </View>
          )}
          <View style={{ flex: 1 }}>
            <Text style={[styles.dogName, { color: c.text }]} numberOfLines={1}>
              {dog.name || 'Add your dog'}
            </Text>
            <Text style={{ color: c.muted, marginTop: 2 }} numberOfLines={2}>
              {[breedSummary(dog.breed), formatAge(ageInMonths(dog.birthDate))].filter(Boolean).join(' · ') ||
                'Name, photo, breed and age'}
            </Text>
          </View>
          <Text style={{ color: c.muted, fontSize: 22 }}>›</Text>
        </Pressable>
        <Text style={[styles.progress, { color: c.text }]}>
          {done === slots.length && slots.length > 0
            ? `All done for today. Good job${dog.name ? `, ${dog.name}` : ''}! 🐾`
            : `${done} of ${slots.length} done today`}
        </Text>
        <View style={[styles.bar, { backgroundColor: c.border }]}>
          <View
            style={[styles.barFill, { backgroundColor: c.tint, width: `${slots.length ? (done / slots.length) * 100 : 0}%` }]}
          />
        </View>
      </Card>

      <SectionTitle>Today's checklist</SectionTitle>
      <Card style={{ paddingVertical: 4 }}>
        {slots.length === 0 && <Text style={{ color: c.muted, paddingVertical: 12 }}>Add tasks below.</Text>}
        {slots.map((s, i) => {
          const checked = !!log[s.id];
          const time = checked
            ? new Date(log[s.id]).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
            : null;
          return (
            <Pressable
              key={s.id}
              onPress={() => toggle(s.id)}
              accessibilityRole="checkbox"
              accessibilityState={{ checked }}
              style={[styles.row, i > 0 && { borderTopColor: c.border, borderTopWidth: StyleSheet.hairlineWidth }]}>
              <Text style={styles.emoji}>{EMOJI[s.kind]}</Text>
              <Text style={[styles.rowLabel, { color: checked ? c.muted : c.text }, checked && styles.strike]}>
                {s.label}
              </Text>
              {time && <Text style={{ color: c.muted, marginRight: 10 }}>{time}</Text>}
              <View style={[styles.check, { borderColor: checked ? c.tint : c.border, backgroundColor: checked ? c.tint : 'transparent' }]}>
                {checked && <Text style={styles.checkMark}>✓</Text>}
              </View>
            </Pressable>
          );
        })}
      </Card>

      <SectionTitle>Daily routine</SectionTitle>
      <Card style={{ gap: 12 }}>
        {(
          [
            ['meals', 'Meals per day'],
            ['walks', 'Walks per day'],
            ['play', 'Play sessions per day'],
          ] as const
        ).map(([key, label]) => (
          <View key={key} style={styles.stepperRow}>
            <Text style={[styles.rowLabel, { color: c.text }]}>{label}</Text>
            <Pressable onPress={() => adjust(key, -1)} style={[styles.stepBtn, { borderColor: c.border }]} accessibilityLabel={`Fewer ${label}`}>
              <Text style={{ color: c.text, fontSize: 18 }}>−</Text>
            </Pressable>
            <Text style={[styles.stepValue, { color: c.text }]}>{routine[key]}</Text>
            <Pressable onPress={() => adjust(key, 1)} style={[styles.stepBtn, { borderColor: c.border }]} accessibilityLabel={`More ${label}`}>
              <Text style={{ color: c.text, fontSize: 18 }}>+</Text>
            </Pressable>
          </View>
        ))}
      </Card>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, paddingBottom: 40 },
  dogRow: { flexDirection: 'row', alignItems: 'center', gap: 12, marginBottom: 4 },
  avatar: { width: 56, height: 56, borderRadius: 28 },
  avatarEmpty: { alignItems: 'center', justifyContent: 'center', borderWidth: StyleSheet.hairlineWidth },
  dogName: { fontSize: 22, fontWeight: '700' },
  progress: { fontSize: 15, marginTop: 8, marginBottom: 8 },
  bar: { height: 8, borderRadius: 4, overflow: 'hidden' },
  barFill: { height: 8, borderRadius: 4 },
  row: { flexDirection: 'row', alignItems: 'center', paddingVertical: 14 },
  emoji: { fontSize: 22, width: 36 },
  rowLabel: { flex: 1, fontSize: 16 },
  strike: { textDecorationLine: 'line-through' },
  check: { width: 26, height: 26, borderRadius: 13, borderWidth: 2, alignItems: 'center', justifyContent: 'center' },
  checkMark: { color: '#fff', fontWeight: '800' },
  stepperRow: { flexDirection: 'row', alignItems: 'center' },
  stepBtn: { width: 36, height: 36, borderRadius: 18, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  stepValue: { width: 32, textAlign: 'center', fontSize: 16, fontWeight: '600' },
});
