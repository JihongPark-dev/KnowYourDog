/**
 * Reviewed breed facts (D-011) for the scan result and the dog profile.
 * Renders nothing when a breed has no verified facts yet, so callers can always include it.
 */
import { Linking, StyleSheet, Text, View } from 'react-native';

import { Card, useColors } from '@/components/ui';
import {
  citedSources,
  formatRange,
  LEVEL_TRAIT_LABEL,
  LEVEL_TRAITS,
  lookupFacts,
  MIX_MIN_COVERAGE,
  mixTraits,
  sourceName,
  type BreedFacts,
  type Level,
} from '@/lib/breed/facts';
import { BREED_FACTS } from '@/lib/breed/factsData';
import { breedInfo } from '@/lib/breed/catalog';

const LEVEL_WORD: Record<Level, string> = { low: 'Low', moderate: 'Moderate', high: 'High' };

/** Facts for one breed (or a designer cross via its parents). `compact` = scan card: key facts + one fun fact. */
export function BreedFactsSection({ breedId, compact = false }: { breedId: string; compact?: boolean }) {
  const c = useColors();
  const hit = lookupFacts(BREED_FACTS, breedId);
  if (!hit) return null;

  if (hit.via === 'parents') {
    return (
      <View style={styles.block}>
        <Text style={[styles.note, { color: c.muted }]}>
          Mixes like this have no official breed standard, so here is what's known about the parent breeds.
        </Text>
        {hit.parents.map((p) => (
          <View key={p.id} style={styles.parent}>
            <Text style={[styles.label, { color: c.text }]}>{breedInfo(p.id)?.name ?? p.id}</Text>
            <FactsBody facts={p.facts} compact />
          </View>
        ))}
      </View>
    );
  }
  return (
    <View style={styles.block}>
      <FactsBody facts={hit.facts} compact={compact} />
    </View>
  );
}

function FactsBody({ facts: b, compact }: { facts: BreedFacts; compact: boolean }) {
  const c = useColors();
  const f = b.facts ?? {};
  const rows: [string, string][] = [];
  if (f.temperament) rows.push(['Temperament', f.temperament.value]);
  if (f.height_cm) rows.push(['Height', formatRange(f.height_cm.value, 'cm')]);
  if (f.weight_kg) rows.push(['Weight', formatRange(f.weight_kg.value, 'kg')]);
  if (!compact) {
    if (f.origin) rows.push(['Origin', f.origin.value]);
    if (f.bred_for) rows.push(['Bred for', f.bred_for.value]);
    if (f.coat) rows.push(['Coat', f.coat.value]);
    if (f.lifespan_years) rows.push(['Lifespan', formatRange(f.lifespan_years.value, 'years')]);
  }
  const levels = LEVEL_TRAITS.filter((t) => f[t]).map((t) => [LEVEL_TRAIT_LABEL[t], LEVEL_WORD[f[t]!.value]] as const);
  const funFacts = (b.fun_facts ?? []).slice(0, compact ? 1 : undefined);
  const health = compact ? [] : (b.health ?? []);
  const sources = citedSources(b);

  return (
    <>
      {rows.map(([k, v]) => (
        <View key={k} style={styles.row}>
          <Text style={[styles.key, { color: c.muted }]}>{k}</Text>
          <Text style={[styles.value, { color: c.text }]}>{v}</Text>
        </View>
      ))}
      {!compact && levels.length > 0 && <LevelChips levels={levels} />}
      {funFacts.map((ff, i) => (
        <View key={i} style={[styles.funFact, { backgroundColor: c.background }]}>
          <Text style={[styles.funTitle, { color: c.tint }]}>{i === 0 ? 'Did you know?' : 'And…'}</Text>
          <Text style={{ color: c.text, lineHeight: 20 }}>{ff.text}</Text>
        </View>
      ))}
      {health.length > 0 && (
        <View style={{ marginTop: 10 }}>
          <Text style={[styles.label, { color: c.text }]}>Health</Text>
          {health.map((h, i) => (
            <Text key={i} style={{ color: c.text, lineHeight: 20, marginTop: 4 }}>
              <Text style={{ fontWeight: '600' }}>{h.condition}: </Text>
              {h.note}
            </Text>
          ))}
          <Text style={[styles.note, { color: c.muted }]}>General information, not a diagnosis. Ask your vet about your dog.</Text>
        </View>
      )}
      {sources.length > 0 && (
        <Text style={[styles.sources, { color: c.muted }]}>
          Sources:{' '}
          {sources.map((s, i) => (
            <Text key={s.key}>
              {i > 0 ? ', ' : ''}
              <Text style={{ textDecorationLine: 'underline' }} onPress={() => Linking.openURL(s.url)} accessibilityRole="link">
                {sourceName(s)}
              </Text>
            </Text>
          ))}
        </Text>
      )}
    </>
  );
}

function LevelChips({ levels }: { levels: readonly (readonly [string, string])[] }) {
  const c = useColors();
  return (
    <View style={styles.chips}>
      {levels.map(([k, v]) => (
        <View key={k} style={[styles.chip, { borderColor: c.border }]}>
          <Text style={{ color: c.muted, fontSize: 12 }}>{k}</Text>
          <Text style={{ color: c.text, fontWeight: '600' }}>{v}</Text>
        </View>
      ))}
    </View>
  );
}

/**
 * "Likely traits" for a mixed look, weighted by scan share. Hidden until reviewed facts cover enough of the look.
 * Wording stays "likely": looks don't guarantee temperament or size.
 */
export function MixTraitsCard({ shares }: { shares: { id: string; share: number }[] }) {
  const c = useColors();
  if (shares.filter((s) => s.share > 0).length < 2) return null;
  const m = mixTraits(BREED_FACTS, shares);
  const levels = LEVEL_TRAITS.filter((t) => m.levels[t]).map((t) => [LEVEL_TRAIT_LABEL[t], LEVEL_WORD[m.levels[t]!]] as const);
  const { weight_kg, height_cm } = m.ranges;
  if (m.coverage < MIX_MIN_COVERAGE || (!levels.length && !weight_kg && !height_cm)) return null;
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={[styles.h2, { color: c.text }]}>Likely traits for this mix</Text>
      {height_cm && (
        <View style={styles.row}>
          <Text style={[styles.key, { color: c.muted }]}>Height</Text>
          <Text style={[styles.value, { color: c.text }]}>{formatRange(height_cm, 'cm')}</Text>
        </View>
      )}
      {weight_kg && (
        <View style={styles.row}>
          <Text style={[styles.key, { color: c.muted }]}>Weight</Text>
          <Text style={[styles.value, { color: c.text }]}>{formatRange(weight_kg, 'kg')}</Text>
        </View>
      )}
      {levels.length > 0 && <LevelChips levels={levels} />}
      <Text style={[styles.note, { color: c.muted }]}>
        A blend of the breeds your dog resembles, weighted by the scan. Every dog is an individual: looks don't
        guarantee size or temperament.
      </Text>
    </Card>
  );
}

const styles = StyleSheet.create({
  block: { marginTop: 10 },
  parent: { marginTop: 10 },
  h2: { fontSize: 17, fontWeight: '600', marginBottom: 4 },
  label: { fontSize: 15, fontWeight: '600' },
  row: { flexDirection: 'row', marginTop: 6, gap: 10 },
  key: { width: 96, fontSize: 14 },
  value: { flex: 1, fontSize: 14, lineHeight: 20 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 },
  chip: { borderWidth: 1, borderRadius: 10, paddingVertical: 6, paddingHorizontal: 10, alignItems: 'center' },
  funFact: { borderRadius: 12, padding: 12, marginTop: 10 },
  funTitle: { fontSize: 13, fontWeight: '700', marginBottom: 4 },
  note: { fontSize: 12, lineHeight: 17, marginTop: 6 },
  sources: { fontSize: 12, marginTop: 10 },
});
