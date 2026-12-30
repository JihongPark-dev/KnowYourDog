import { useMemo, useState } from 'react';
import { Image, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';

import { Card, SectionTitle, useColors } from '@/components/ui';
import { CONTENT_BASE_URL } from '@/lib/config';
import { foodImageUri } from '@/lib/data/foodImages';
import { FOODS, type FoodStatus } from '@/lib/data/foods';
import { dailyCalories, LB_PER_KG, LIFE_STAGES, type LifeStage } from '@/lib/data/nutrition';
import { suggestedLifeStage } from '@/lib/dog';
import { useDog } from '@/lib/db/hooks';

const STATUS_LABEL: Record<FoodStatus, string> = { safe: 'Okay', caution: 'Caution', toxic: "Don't feed" };
const FILTERS: (FoodStatus | 'all')[] = ['all', 'toxic', 'caution', 'safe'];

export default function FoodScreen() {
  const c = useColors();
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState<FoodStatus | 'all'>('all');
  const [dog, setDog] = useDog();
  // Defaults from the dog's profile (age, spayed/neutered); a tap on a chip overrides it for this session.
  const [stageOverride, setStage] = useState<LifeStage | null>(null);
  const stage: LifeStage = stageOverride ?? suggestedLifeStage(dog) ?? 'adult_neutered';
  const [unit, setUnit] = useState<'kg' | 'lb'>('lb');
  const [weightText, setWeightText] = useState<string | null>(null);

  const statusColor = { safe: c.safe, caution: c.caution, toxic: c.danger };

  const foods = useMemo(() => {
    const q = query.trim().toLowerCase();
    return FOODS.filter((f) => (filter === 'all' || f.status === filter) && (!q || f.name.toLowerCase().includes(q)));
  }, [query, filter]);

  const displayWeight =
    weightText ?? (dog.weightKg != null ? String(+(unit === 'kg' ? dog.weightKg : dog.weightKg * LB_PER_KG).toFixed(1)) : '');
  const onWeight = (t: string) => {
    setWeightText(t);
    const n = parseFloat(t.replace(',', '.'));
    setDog((d) => ({ ...d, weightKg: Number.isFinite(n) && n > 0 ? (unit === 'kg' ? n : n / LB_PER_KG) : null }));
  };
  const kcal = dog.weightKg ? dailyCalories(dog.weightKg, stage) : null;

  return (
    <ScrollView style={{ backgroundColor: c.background }} contentContainerStyle={styles.container} keyboardShouldPersistTaps="handled">
      <SectionTitle>Daily calories</SectionTitle>
      <Card>
        <View style={styles.weightRow}>
          <TextInput
            value={displayWeight}
            onChangeText={onWeight}
            keyboardType="decimal-pad"
            placeholder="Weight"
            placeholderTextColor={c.muted}
            style={[styles.weightInput, { color: c.text, borderColor: c.border }]}
          />
          {(['lb', 'kg'] as const).map((u) => (
            <Pressable
              key={u}
              onPress={() => {
                setUnit(u);
                setWeightText(null);
              }}
              style={[styles.chip, { borderColor: unit === u ? c.tint : c.border, backgroundColor: unit === u ? c.tint : 'transparent' }]}>
              <Text style={{ color: unit === u ? '#fff' : c.text, fontWeight: '600' }}>{u}</Text>
            </Pressable>
          ))}
        </View>
        <View style={styles.chips}>
          {LIFE_STAGES.map((s) => (
            <Pressable
              key={s.id}
              onPress={() => setStage(s.id)}
              style={[styles.chip, { borderColor: stage === s.id ? c.tint : c.border, backgroundColor: stage === s.id ? c.tint : 'transparent' }]}>
              <Text style={{ color: stage === s.id ? '#fff' : c.text, fontSize: 13 }}>{s.label}</Text>
            </Pressable>
          ))}
        </View>
        <Text style={[styles.kcal, { color: c.text }]}>{kcal ? `≈ ${kcal} kcal / day` : 'Enter a weight to estimate'}</Text>
        <Text style={{ color: c.muted, fontSize: 12, lineHeight: 17 }}>
          Estimate from the standard RER × activity formula. Check your food's kcal per cup, and ask your vet,
          especially for puppies, seniors or weight loss.
        </Text>
      </Card>

      <SectionTitle>Can my dog eat…?</SectionTitle>
      <TextInput
        value={query}
        onChangeText={setQuery}
        placeholder="Search foods (e.g. grapes)"
        placeholderTextColor={c.muted}
        style={[styles.search, { color: c.text, borderColor: c.border, backgroundColor: c.card }]}
        clearButtonMode="while-editing"
      />
      <View style={[styles.chips, { marginBottom: 12 }]}>
        {FILTERS.map((f) => {
          const active = filter === f;
          const col = f === 'all' ? c.tint : statusColor[f];
          return (
            <Pressable
              key={f}
              onPress={() => setFilter(f)}
              style={[styles.chip, { borderColor: active ? col : c.border, backgroundColor: active ? col : 'transparent' }]}>
              <Text style={{ color: active ? '#fff' : c.text, fontWeight: '600', fontSize: 13 }}>
                {f === 'all' ? 'All' : STATUS_LABEL[f]}
              </Text>
            </Pressable>
          );
        })}
      </View>

      <Card style={{ paddingVertical: 4 }}>
        {foods.length === 0 && <Text style={{ color: c.muted, paddingVertical: 12 }}>No matches. Ask your vet if unsure.</Text>}
        {foods.map((f, i) => (
          <View key={f.name} style={[styles.foodRow, i > 0 && { borderTopColor: c.border, borderTopWidth: StyleSheet.hairlineWidth }]}>
            <View style={styles.foodHeader}>
              {foodImageUri(f.name, CONTENT_BASE_URL) && (
                <Image source={{ uri: foodImageUri(f.name, CONTENT_BASE_URL) }} style={styles.foodImage} accessibilityIgnoresInvertColors />
              )}
              <Text style={[styles.foodName, { color: c.text }]}>{f.name}</Text>
              <View style={[styles.badge, { backgroundColor: statusColor[f.status] }]}>
                <Text style={styles.badgeText}>{STATUS_LABEL[f.status]}</Text>
              </View>
            </View>
            <Text style={{ color: c.muted, marginTop: 4, lineHeight: 19 }}>{f.note}</Text>
            <Text style={[styles.source, { color: c.muted }]}>
              Source:{' '}
              {f.sources.map((s, j) => (
                <Text key={s.url}>
                  {j > 0 ? ', ' : ''}
                  <Text style={{ textDecorationLine: 'underline' }} onPress={() => Linking.openURL(s.url)} accessibilityRole="link">
                    {s.site}
                  </Text>
                </Text>
              ))}
            </Text>
          </View>
        ))}
      </Card>

      <Text style={[styles.footer, { color: c.muted }]}>
        If your dog ate something toxic, call your vet or the ASPCA Animal Poison Control Center (888-426-4435) right away.
      </Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, paddingBottom: 48 },
  weightRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  weightInput: { flex: 1, borderWidth: 1, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, fontSize: 18 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 12 },
  chip: { borderWidth: 1, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 7 },
  kcal: { fontSize: 22, fontWeight: '700', marginTop: 16, marginBottom: 6 },
  search: { borderWidth: 1, borderRadius: 12, paddingHorizontal: 14, paddingVertical: 12, fontSize: 16 },
  foodRow: { paddingVertical: 12 },
  foodHeader: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  foodName: { flex: 1, fontSize: 16, fontWeight: '600' },
  foodImage: { width: 44, height: 44, borderRadius: 8, marginRight: 10 },
  badge: { borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3 },
  badgeText: { color: '#fff', fontSize: 12, fontWeight: '700' },
  footer: { fontSize: 12, lineHeight: 17, marginTop: 16, textAlign: 'center' },
  source: { fontSize: 12, marginTop: 4 },
});
