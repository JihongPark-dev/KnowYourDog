import * as ImagePicker from 'expo-image-picker';
import { useState } from 'react';
import { ActivityIndicator, Alert, Image, ScrollView, StyleSheet, Text, View } from 'react-native';

import { DonutChart } from '@/components/DonutChart';
import { Button, Card, SectionTitle, useColors } from '@/components/ui';
import { ChartPalette } from '@/constants/Colors';
import { getBreedClassifier, type BreedResult } from '@/lib/breed';

const ENERGY_LABEL = { low: 'Low energy', moderate: 'Moderate energy', high: 'High energy' } as const;
const SIZE_LABEL = { toy: 'Toy', small: 'Small', medium: 'Medium', large: 'Large', giant: 'Giant' } as const;

export default function ScanScreen() {
  const c = useColors();
  const [photo, setPhoto] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<BreedResult | null>(null);

  async function pick(source: 'camera' | 'library') {
    const opts: ImagePicker.ImagePickerOptions = {
      mediaTypes: ['images'],
      allowsEditing: true,
      aspect: [1, 1], // square crop: the model expects a square input
      quality: 0.9,
    };
    if (source === 'camera') {
      const perm = await ImagePicker.requestCameraPermissionsAsync();
      if (!perm.granted) {
        Alert.alert('Camera access needed', 'Allow camera access in Settings to take a photo of your dog.');
        return;
      }
    }
    const res =
      source === 'camera' ? await ImagePicker.launchCameraAsync(opts) : await ImagePicker.launchImageLibraryAsync(opts);
    if (res.canceled || !res.assets?.[0]) return;

    const uri = res.assets[0].uri;
    setPhoto(uri);
    setResult(null);
    setBusy(true);
    try {
      const classifier = await getBreedClassifier();
      setResult(await classifier.classify(uri));
    } catch (e) {
      console.warn('[scan] classify failed', e);
      Alert.alert('Something went wrong', 'We could not analyze that photo. Please try another one.');
    } finally {
      setBusy(false);
    }
  }

  const ok = result?.kind === 'ok' ? result : null;
  const top = ok?.shares[0];

  return (
    <ScrollView style={{ backgroundColor: c.background }} contentContainerStyle={styles.container}>
      <Text style={[styles.title, { color: c.text }]}>What's in your dog's look?</Text>
      <Text style={[styles.subtitle, { color: c.muted }]}>
        Snap or upload a clear photo of your dog's face and body. We'll show which breeds they resemble most.
      </Text>

      <View style={styles.buttons}>
        <Button title="Take photo" onPress={() => pick('camera')} disabled={busy} />
        <Button title="Upload" variant="secondary" onPress={() => pick('library')} disabled={busy} />
      </View>

      {photo && (
        <Card style={styles.photoCard}>
          <Image source={{ uri: photo }} style={styles.photo} />
        </Card>
      )}

      {busy && (
        <View style={styles.busy}>
          <ActivityIndicator color={c.tint} />
          <Text style={{ color: c.muted, marginTop: 8 }}>Analyzing…</Text>
        </View>
      )}

      {result?.kind === 'no-dog' && (
        <Card style={{ marginTop: 16 }}>
          <Text style={[styles.h2, { color: c.text }]}>We couldn't find a dog 🤔</Text>
          <Text style={{ color: c.muted, marginTop: 4 }}>
            Try a well-lit photo where your dog fills most of the frame.
          </Text>
        </Card>
      )}

      {ok && top && (
        <>
          <Card style={styles.resultCard}>
            <DonutChart
              slices={ok.shares.map((s, i) => ({
                value: s.share,
                color: s.breed ? ChartPalette[i % (ChartPalette.length - 1)] : ChartPalette[ChartPalette.length - 1],
              }))}
              centerLabel={`${Math.round(top.share * 100)}%`}
              centerSub={top.breed?.name ?? 'Mixed'}
            />
            <View style={styles.legend}>
              {ok.shares.map((s, i) => (
                <View key={s.breed?.id ?? 'other'} style={styles.legendRow}>
                  <View
                    style={[
                      styles.swatch,
                      {
                        backgroundColor: s.breed
                          ? ChartPalette[i % (ChartPalette.length - 1)]
                          : ChartPalette[ChartPalette.length - 1],
                      },
                    ]}
                  />
                  <Text style={[styles.legendName, { color: c.text }]}>{s.breed?.name ?? 'Other breeds'}</Text>
                  <Text style={[styles.legendPct, { color: c.text }]}>{Math.round(s.share * 100)}%</Text>
                </View>
              ))}
            </View>
            {ok.engine === 'demo' && (
              <Text style={[styles.demo, { color: c.caution }]}>
                Demo result. On-device analysis needs a development build (see README).
              </Text>
            )}
          </Card>

          <SectionTitle>About these breeds</SectionTitle>
          {ok.shares
            .filter((s) => s.breed)
            .map((s, i) => (
              <Card key={s.breed!.id} style={styles.breedCard}>
                <View style={styles.breedHeader}>
                  <View style={[styles.swatch, { backgroundColor: ChartPalette[i % (ChartPalette.length - 1)] }]} />
                  <Text style={[styles.h2, { color: c.text, flex: 1 }]}>{s.breed!.name}</Text>
                  <Text style={[styles.h2, { color: c.muted }]}>{Math.round(s.share * 100)}%</Text>
                </View>
                {s.breed!.kind === 'designer' && s.breed!.parentNames && (
                  <Text style={{ color: c.muted, marginTop: 2 }}>A cross of {s.breed!.parentNames.join(' × ')}</Text>
                )}
                {s.breed!.group && s.breed!.size && s.breed!.energy && (
                  <Text style={{ color: c.muted, marginTop: 2 }}>
                    {s.breed!.group} group · {SIZE_LABEL[s.breed!.size]} · {ENERGY_LABEL[s.breed!.energy]}
                  </Text>
                )}
                {s.breed!.blurb && <Text style={{ color: c.text, marginTop: 8, lineHeight: 21 }}>{s.breed!.blurb}</Text>}
              </Card>
            ))}

          {/* Roadmap hook (v1.x): "Add your DNA test results" lives here. See docs/PROGRESS.md. */}
          <Card style={[styles.breedCard, { borderStyle: 'dashed' }]}>
            <Text style={[styles.h2, { color: c.text }]}>Did your dog take a DNA test?</Text>
            <Text style={{ color: c.muted, marginTop: 4, lineHeight: 20 }}>
              Coming soon: add your Embark or Wisdom Panel results and see how the photo scan compares.
            </Text>
          </Card>

          <Text style={[styles.disclaimer, { color: c.muted }]}>
            Results show visual resemblance based on your photo, not genetic ancestry. Only a DNA test can tell you
            your dog's actual breed mix.
          </Text>
        </>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, paddingBottom: 48 },
  title: { fontSize: 24, fontWeight: '700' },
  subtitle: { fontSize: 15, marginTop: 6, lineHeight: 21 },
  buttons: { flexDirection: 'row', gap: 12, marginTop: 16 },
  photoCard: { marginTop: 16, padding: 0, overflow: 'hidden' },
  photo: { width: '100%', aspectRatio: 1 },
  busy: { alignItems: 'center', marginTop: 24 },
  resultCard: { marginTop: 16, alignItems: 'center' },
  legend: { alignSelf: 'stretch', marginTop: 16, gap: 10 },
  legendRow: { flexDirection: 'row', alignItems: 'center' },
  swatch: { width: 12, height: 12, borderRadius: 6, marginRight: 10 },
  legendName: { flex: 1, fontSize: 15 },
  legendPct: { fontSize: 15, fontWeight: '600', fontVariant: ['tabular-nums'] },
  demo: { marginTop: 14, fontSize: 13, textAlign: 'center' },
  h2: { fontSize: 17, fontWeight: '600' },
  breedCard: { marginBottom: 12 },
  breedHeader: { flexDirection: 'row', alignItems: 'center' },
  disclaimer: { fontSize: 12, lineHeight: 17, marginTop: 8, textAlign: 'center' },
});
