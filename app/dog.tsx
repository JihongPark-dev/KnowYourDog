import * as ImagePicker from 'expo-image-picker';
import { router, Stack } from 'expo-router';
import { useMemo, useState } from 'react';
import { Alert, FlatList, Image, Modal, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';

import { BreedFactsSection, MixTraitsCard } from '@/components/BreedFacts';
import { Button, Card, SectionTitle, useColors } from '@/components/ui';
import { lookupFacts } from '@/lib/breed/facts';
import { BREED_FACTS } from '@/lib/breed/factsData';
import { searchBreeds } from '@/lib/breed/breedCatalog';
import { allBreeds, breedInfo } from '@/lib/breed/catalog';
import { roundPercents } from '@/lib/breed/share';
import type { BreedInfo } from '@/lib/breed/types';
import { LB_PER_KG } from '@/lib/data/nutrition';
import {
  ageInMonths,
  birthDateFromAge,
  breedSummary,
  DEFAULT_DOG,
  formatAge,
  manualBreed,
  MAX_MANUAL_BREEDS,
  type DogProfile,
} from '@/lib/dog';
import { deleteDogPhoto, saveDogPhoto } from '@/lib/dogPhoto';
import { KEYS, usePersistentState } from '@/lib/storage';

const ENERGY_LABEL = { low: 'Low energy', moderate: 'Moderate energy', high: 'High energy' } as const;
const SIZE_LABEL = { toy: 'Toy', small: 'Small', medium: 'Medium', large: 'Large', giant: 'Giant' } as const;

export default function DogProfileScreen() {
  const c = useColors();
  const [dog, setDog] = usePersistentState<DogProfile>(KEYS.dog, DEFAULT_DOG);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [unit, setUnit] = useState<'lb' | 'kg'>('lb');
  const [weightText, setWeightText] = useState<string | null>(null);

  const months = ageInMonths(dog.birthDate);
  const [ageY, setAgeY] = useState<string | null>(null);
  const [ageM, setAgeM] = useState<string | null>(null);
  const shownY = ageY ?? (months != null ? String(Math.floor(months / 12)) : '');
  const shownM = ageM ?? (months != null ? String(months % 12) : '');

  function setAge(yText: string, mText: string) {
    setAgeY(yText);
    setAgeM(mText);
    const y = parseInt(yText || '0', 10);
    const m = parseInt(mText || '0', 10);
    const birthDate = !yText && !mText ? null : birthDateFromAge(y, m);
    setDog((d) => ({ ...d, birthDate }));
  }

  const shownWeight =
    weightText ??
    (dog.weightKg != null ? String(+(unit === 'kg' ? dog.weightKg : dog.weightKg * LB_PER_KG).toFixed(1)) : '');
  function onWeight(t: string) {
    setWeightText(t);
    const n = parseFloat(t);
    setDog((d) => ({ ...d, weightKg: Number.isFinite(n) && n > 0 ? (unit === 'kg' ? n : n / LB_PER_KG) : null }));
  }

  async function pickPhoto(source: 'camera' | 'library') {
    const opts: ImagePicker.ImagePickerOptions = { mediaTypes: ['images'], allowsEditing: true, aspect: [1, 1], quality: 0.8 };
    if (source === 'camera') {
      const perm = await ImagePicker.requestCameraPermissionsAsync();
      if (!perm.granted) return Alert.alert('Camera access needed', 'Allow camera access in Settings to take a photo.');
    }
    const res = source === 'camera' ? await ImagePicker.launchCameraAsync(opts) : await ImagePicker.launchImageLibraryAsync(opts);
    if (res.canceled || !res.assets?.[0]) return;
    try {
      const uri = await saveDogPhoto(res.assets[0].uri, dog.photoUri);
      setDog((d) => ({ ...d, photoUri: uri }));
    } catch (e) {
      console.warn('[dog] photo save failed', e);
      Alert.alert('Could not save photo', 'Please try again.');
    }
  }

  function photoMenu() {
    Alert.alert('Profile photo', undefined, [
      { text: 'Take photo', onPress: () => pickPhoto('camera') },
      { text: 'Choose from library', onPress: () => pickPhoto('library') },
      ...(dog.photoUri ? [{ text: 'Remove photo', style: 'destructive' as const, onPress: () => setDog((d) => ({ ...d, photoUri: null })) }] : []),
      { text: 'Cancel', style: 'cancel' as const },
    ]);
  }

  const isEmpty =
    !dog.name.trim() && !dog.photoUri && !dog.breed && dog.birthDate == null && dog.weightKg == null && dog.sex == null && dog.neutered == null;

  function removeDog() {
    const who = dog.name.trim() || 'this dog';
    Alert.alert(`Remove ${who}?`, 'This deletes the profile, photo and saved breed from this phone. Your checklist stays.', [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Remove',
        style: 'destructive',
        onPress: () => {
          deleteDogPhoto(dog.photoUri);
          setDog(DEFAULT_DOG);
          if (router.canGoBack()) router.back();
        },
      },
    ]);
  }

  const breed = dog.breed;
  const pcts = breed?.source === 'scan' ? roundPercents([...breed.breeds.map((b) => ({ breed: null, share: b.share ?? 0 })), ...(breed.otherShare ? [{ breed: null, share: breed.otherShare }] : [])]) : [];

  return (
    <>
      <Stack.Screen options={{ title: dog.name ? dog.name : 'My dog' }} />
      <ScrollView style={{ backgroundColor: c.background }} contentContainerStyle={styles.container} keyboardShouldPersistTaps="handled">
        <Pressable onPress={photoMenu} style={styles.avatarWrap} accessibilityRole="button" accessibilityLabel="Change profile photo">
          {dog.photoUri ? (
            <Image source={{ uri: dog.photoUri }} style={styles.avatar} />
          ) : (
            <View style={[styles.avatar, styles.avatarEmpty, { backgroundColor: c.card, borderColor: c.border }]}>
              <Text style={{ fontSize: 44 }}>🐶</Text>
            </View>
          )}
          <Text style={{ color: c.tint, marginTop: 8, fontWeight: '600' }}>{dog.photoUri ? 'Change photo' : 'Add photo'}</Text>
        </Pressable>

        <Card style={{ marginTop: 16 }}>
          <Text style={[styles.label, { color: c.muted }]}>Name</Text>
          <TextInput
            value={dog.name}
            onChangeText={(name) => setDog((d) => ({ ...d, name }))}
            placeholder="e.g. Mochi"
            placeholderTextColor={c.muted}
            style={[styles.nameInput, { color: c.text }]}
          />
        </Card>

        <SectionTitle>Breed</SectionTitle>
        <Card>
          {breed && breed.breeds.length ? (
            <>
              <Text style={[styles.h2, { color: c.text }]}>{breedSummary(breed)}</Text>
              {breed.source === 'scan' ? (
                <View style={{ marginTop: 8, gap: 6 }}>
                  {breed.breeds.map((b, i) => (
                    <View key={b.id} style={styles.row}>
                      <Text style={{ color: c.text, flex: 1 }}>{b.name}</Text>
                      <Text style={{ color: c.text, fontWeight: '600' }}>{pcts[i]}%</Text>
                    </View>
                  ))}
                  {!!breed.otherShare && (
                    <View style={styles.row}>
                      <Text style={{ color: c.muted, flex: 1 }}>Other breeds</Text>
                      <Text style={{ color: c.muted, fontWeight: '600' }}>{pcts[breed.breeds.length]}%</Text>
                    </View>
                  )}
                  <Text style={{ color: c.muted, fontSize: 12, marginTop: 4 }}>
                    From a photo scan on {new Date(breed.updatedAt).toLocaleDateString()}. Based on looks, not DNA.
                  </Text>
                </View>
              ) : (
                <Text style={{ color: c.muted, fontSize: 12, marginTop: 4 }}>Set by you</Text>
              )}
            </>
          ) : (
            <Text style={{ color: c.muted }}>Not set yet. Scan a photo to see who your dog looks like, or pick the breed if you know it.</Text>
          )}
          <View style={styles.buttons}>
            <Button title="Scan a photo" variant="secondary" onPress={() => router.navigate('/scan')} />
            <Button title={breed?.source === 'manual' ? 'Edit breed' : 'Pick breed'} variant="secondary" onPress={() => setPickerOpen(true)} />
          </View>
        </Card>

        <SectionTitle>Details</SectionTitle>
        <Card style={{ gap: 14 }}>
          <View>
            <Text style={[styles.label, { color: c.muted }]}>Age {months != null ? `· ${formatAge(months)}` : ''}</Text>
            <View style={styles.row}>
              <TextInput value={shownY} onChangeText={(t) => setAge(t.replace(/\D/g, ''), shownM)} keyboardType="number-pad" placeholder="0" placeholderTextColor={c.muted} style={[styles.input, { color: c.text, borderColor: c.border }]} />
              <Text style={{ color: c.text, marginHorizontal: 8 }}>years</Text>
              <TextInput value={shownM} onChangeText={(t) => setAge(shownY, t.replace(/\D/g, ''))} keyboardType="number-pad" placeholder="0" placeholderTextColor={c.muted} style={[styles.input, { color: c.text, borderColor: c.border }]} />
              <Text style={{ color: c.text, marginLeft: 8 }}>months</Text>
            </View>
          </View>

          <View>
            <Text style={[styles.label, { color: c.muted }]}>Weight</Text>
            <View style={[styles.row, { gap: 10 }]}>
              <TextInput value={shownWeight} onChangeText={onWeight} keyboardType="decimal-pad" placeholder="0" placeholderTextColor={c.muted} style={[styles.input, { flex: 1, color: c.text, borderColor: c.border }]} />
              <Segmented options={[['lb', 'lb'], ['kg', 'kg']]} value={unit} onChange={(u) => { setUnit(u); setWeightText(null); }} />
            </View>
          </View>

          <View>
            <Text style={[styles.label, { color: c.muted }]}>Sex</Text>
            <Segmented options={[['female', 'Female'], ['male', 'Male']]} value={dog.sex ?? null} onChange={(sex) => setDog((d) => ({ ...d, sex: d.sex === sex ? null : sex }))} />
          </View>

          <View>
            <Text style={[styles.label, { color: c.muted }]}>Spayed / neutered</Text>
            <Segmented
              options={[['yes', 'Yes'], ['no', 'No']]}
              value={dog.neutered == null ? null : dog.neutered ? 'yes' : 'no'}
              onChange={(v) => setDog((d) => ({ ...d, neutered: (v === 'yes') === d.neutered ? null : v === 'yes' }))}
            />
          </View>
        </Card>

        {breed && breed.breeds.some((b) => breedInfo(b.id)?.blurb || breedInfo(b.id)?.parentNames || lookupFacts(BREED_FACTS, b.id)) && (
          <>
            <SectionTitle>About {breed.breeds.length > 1 ? 'these breeds' : 'the breed'}</SectionTitle>
            {breed.source === 'scan' && (
              // "Other breeds" counts as unknown, so it lowers coverage instead of being ignored.
              <MixTraitsCard shares={[...breed.breeds.map((b) => ({ id: b.id, share: b.share ?? 0 })), { id: '_other', share: breed.otherShare ?? 0 }]} />
            )}
            {breed.breeds.map((b) => {
              const info = breedInfo(b.id);
              return info ? <BreedAbout key={b.id} info={info} /> : null;
            })}
          </>
        )}

        {!isEmpty && (
          <Pressable onPress={removeDog} style={styles.remove} accessibilityRole="button">
            <Text style={{ color: c.danger, fontWeight: '600', fontSize: 16 }}>Remove this dog</Text>
          </Pressable>
        )}
      </ScrollView>

      <BreedPicker
        visible={pickerOpen}
        initial={breed?.source === 'manual' ? breed.breeds.map((b) => b.id) : []}
        onClose={() => setPickerOpen(false)}
        onSave={(ids) => {
          const entries = ids.map((id) => ({ id, name: breedInfo(id)?.name ?? id }));
          setDog((d) => ({ ...d, breed: manualBreed(entries) }));
          setPickerOpen(false);
        }}
      />
    </>
  );
}

function BreedAbout({ info }: { info: BreedInfo }) {
  const c = useColors();
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={[styles.h2, { color: c.text }]}>{info.name}</Text>
      {info.kind === 'designer' && info.parentNames && (
        <Text style={{ color: c.muted, marginTop: 2 }}>A cross of {info.parentNames.join(' × ')}</Text>
      )}
      {info.group && info.size && info.energy && (
        <Text style={{ color: c.muted, marginTop: 2 }}>
          {info.group} group · {SIZE_LABEL[info.size]} · {ENERGY_LABEL[info.energy]}
        </Text>
      )}
      {info.blurb && <Text style={{ color: c.text, marginTop: 8, lineHeight: 21 }}>{info.blurb}</Text>}
      <BreedFactsSection breedId={info.id} />
    </Card>
  );
}

function Segmented<T extends string>({
  options,
  value,
  onChange,
}: {
  options: [T, string][];
  value: T | null;
  onChange: (v: T) => void;
}) {
  const c = useColors();
  return (
    <View style={[styles.segment, { borderColor: c.border }]}>
      {options.map(([v, label]) => {
        const on = v === value;
        return (
          <Pressable
            key={v}
            onPress={() => onChange(v)}
            accessibilityRole="button"
            accessibilityState={{ selected: on }}
            style={[styles.segmentItem, on && { backgroundColor: c.tint }]}>
            <Text style={{ color: on ? '#fff' : c.text, fontWeight: '600' }}>{label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

function BreedPicker({
  visible,
  initial,
  onClose,
  onSave,
}: {
  visible: boolean;
  initial: string[];
  onClose: () => void;
  onSave: (ids: string[]) => void;
}) {
  const c = useColors();
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState<string[]>(initial);
  const breeds = useMemo(() => allBreeds(), []);
  const q = query.trim().toLowerCase();
  const list = useMemo(() => searchBreeds(breeds, q), [breeds, q]);

  function toggle(id: string) {
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : s.length >= MAX_MANUAL_BREEDS ? s : [...s, id]));
  }

  return (
    <Modal visible={visible} animationType="slide" presentationStyle="pageSheet" onRequestClose={onClose} onShow={() => { setSelected(initial); setQuery(''); }}>
      <View style={[styles.picker, { backgroundColor: c.background }]}>
        <Text style={[styles.pickerTitle, { color: c.text }]}>Pick up to {MAX_MANUAL_BREEDS} breeds</Text>
        <Text style={{ color: c.muted, textAlign: 'center', marginBottom: 12 }}>
          For a mix, pick the main breeds you know of (from papers, a shelter or a DNA test).
        </Text>
        <TextInput
          value={query}
          onChangeText={setQuery}
          placeholder="Search breeds"
          placeholderTextColor={c.muted}
          autoCorrect={false}
          style={[styles.input, { color: c.text, borderColor: c.border, marginBottom: 8 }]}
        />
        <FlatList
          data={list}
          keyExtractor={(b) => b.id}
          keyboardShouldPersistTaps="handled"
          renderItem={({ item }) => {
            const on = selected.includes(item.id);
            return (
              <Pressable
                onPress={() => toggle(item.id)}
                accessibilityRole="checkbox"
                accessibilityState={{ checked: on }}
                style={[styles.pickRow, { borderBottomColor: c.border }]}>
                <Text style={{ color: c.text, flex: 1, fontSize: 16 }}>{item.name}</Text>
                {on && <Text style={{ color: c.tint, fontWeight: '800', fontSize: 16 }}>✓</Text>}
              </Pressable>
            );
          }}
        />
        <View style={styles.buttons}>
          <Button title="Cancel" variant="secondary" onPress={onClose} />
          <Button title={selected.length ? `Save (${selected.length})` : 'Clear breed'} onPress={() => onSave(selected)} />
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, paddingBottom: 48 },
  avatarWrap: { alignItems: 'center', marginTop: 8 },
  avatar: { width: 120, height: 120, borderRadius: 60 },
  avatarEmpty: { alignItems: 'center', justifyContent: 'center', borderWidth: StyleSheet.hairlineWidth },
  label: { fontSize: 13, fontWeight: '500', marginBottom: 6 },
  nameInput: { fontSize: 22, fontWeight: '700', paddingVertical: 4 },
  h2: { fontSize: 17, fontWeight: '600' },
  row: { flexDirection: 'row', alignItems: 'center' },
  buttons: { flexDirection: 'row', gap: 12, marginTop: 14 },
  input: { borderWidth: 1, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, fontSize: 16, minWidth: 64 },
  segment: { flexDirection: 'row', borderWidth: 1, borderRadius: 10, overflow: 'hidden', alignSelf: 'flex-start', marginLeft: 0 },
  segmentItem: { paddingVertical: 9, paddingHorizontal: 16 },
  picker: { flex: 1, padding: 16, paddingTop: 24, paddingBottom: 32 },
  pickerTitle: { fontSize: 20, fontWeight: '700', textAlign: 'center', marginBottom: 4 },
  remove: { alignSelf: 'center', marginTop: 32, paddingVertical: 12, paddingHorizontal: 20 },
  pickRow: { flexDirection: 'row', alignItems: 'center', paddingVertical: 14, borderBottomWidth: StyleSheet.hairlineWidth },
});
