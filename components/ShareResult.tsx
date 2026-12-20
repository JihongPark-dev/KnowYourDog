import { requireOptionalNativeModule } from 'expo';
import { useRef, useState, type ComponentRef, type Ref } from 'react';
import {
  ActivityIndicator,
  Alert,
  Image,
  Modal,
  NativeModules,
  ScrollView,
  StyleSheet,
  Text,
  TurboModuleRegistry,
  View,
} from 'react-native';
import { captureRef } from 'react-native-view-shot';

import { DonutChart } from '@/components/DonutChart';
import { Button, useColors } from '@/components/ui';
import Colors, { ChartPalette } from '@/constants/Colors';
import { roundPercents, shareHeadline } from '@/lib/breed/share';
import type { BreedShare } from '@/lib/breed/types';

/** The card always renders in the light theme so shared images look the same everywhere. */
const L = Colors.light;
const CARD_WIDTH = 320;
type ViewHandle = ComponentRef<typeof View>;

/**
 * Sharing needs two native modules. An app binary built before they were added (or Expo Go / web)
 * doesn't have them: then we hide the Share button instead of crashing. `expo-sharing` throws on
 * import when its native module is missing, so it is only required after this check.
 */
export const shareSupported: boolean =
  requireOptionalNativeModule('ExpoSharing') != null &&
  (TurboModuleRegistry.get('RNViewShot') ?? NativeModules.RNViewShot) != null;

function loadSharing(): typeof import('expo-sharing') {
  return require('expo-sharing') as typeof import('expo-sharing');
}

export function sliceColor(share: BreedShare, rank: number): string {
  return share.breed ? ChartPalette[rank % (ChartPalette.length - 1)] : ChartPalette[ChartPalette.length - 1];
}

/** The image that gets shared: photo, headline, donut + legend, honest footer. */
export function ShareCard({
  ref,
  photo,
  shares,
  dogName,
  onPhotoLoad,
}: {
  ref?: Ref<ViewHandle>;
  photo: string;
  shares: BreedShare[];
  dogName?: string;
  onPhotoLoad?: () => void;
}) {
  const pcts = roundPercents(shares);
  const topIdx = shares.findIndex((s) => s.breed);
  const top = topIdx >= 0 ? shares[topIdx] : shares[0];
  return (
    // collapsable={false}: Android must keep this as a real native view so it can be captured.
    <View ref={ref} collapsable={false} style={styles.card}>
      <Image source={{ uri: photo }} style={styles.photo} onLoad={onPhotoLoad} onError={onPhotoLoad} />
      <Text style={styles.headline}>{shareHeadline(shares, dogName)}</Text>
      <View style={styles.row}>
        <DonutChart
          size={124}
          thickness={16}
          colors={{ border: L.border, text: L.text, muted: L.muted }}
          slices={shares.map((s, i) => ({ value: s.share, color: sliceColor(s, i) }))}
          centerLabel={`${pcts[topIdx >= 0 ? topIdx : 0]}%`}
          centerSub={top?.breed?.name ?? 'Mixed'}
        />
        <View style={styles.legend}>
          {shares.map((s, i) => (
            <View key={s.breed?.id ?? 'other'} style={styles.legendRow}>
              <View style={[styles.swatch, { backgroundColor: sliceColor(s, i) }]} />
              <Text style={styles.legendName} numberOfLines={2}>
                {s.breed?.name ?? 'Other breeds'}
              </Text>
              <Text style={styles.legendPct}>{pcts[i]}%</Text>
            </View>
          ))}
        </View>
      </View>
      <View style={styles.footer}>
        <Text style={styles.brand}>🐾 Know Your Dog</Text>
        <Text style={styles.fine}>Based on looks, not a DNA test</Text>
      </View>
    </View>
  );
}

/** Preview sheet: shows the card, then captures it as a PNG and opens the system share sheet. */
export function ShareResultModal({
  visible,
  onClose,
  photo,
  shares,
  dogName,
}: {
  visible: boolean;
  onClose: () => void;
  photo: string;
  shares: BreedShare[];
  dogName?: string;
}) {
  const c = useColors();
  const cardRef = useRef<ViewHandle>(null);
  const [photoReady, setPhotoReady] = useState(false);
  const [sharing, setSharing] = useState(false);

  async function share() {
    if (!cardRef.current || !shareSupported) return;
    const Sharing = loadSharing();
    setSharing(true);
    try {
      if (!(await Sharing.isAvailableAsync())) {
        Alert.alert('Sharing unavailable', "This device doesn't support sharing images.");
        return;
      }
      const uri = await captureRef(cardRef, { format: 'png', quality: 1, result: 'tmpfile' });
      await Sharing.shareAsync(uri, { mimeType: 'image/png', UTI: 'public.png', dialogTitle: 'Share your scan' });
    } catch (e) {
      console.warn('[share] failed', e);
      Alert.alert('Could not share', 'Something went wrong creating the image. Please try again.');
    } finally {
      setSharing(false);
    }
  }

  return (
    <Modal visible={visible} animationType="slide" presentationStyle="pageSheet" onRequestClose={onClose}>
      <ScrollView style={{ backgroundColor: c.background }} contentContainerStyle={styles.sheet}>
        <Text style={[styles.sheetTitle, { color: c.text }]}>Share your scan</Text>
        <ShareCard ref={cardRef} photo={photo} shares={shares} dogName={dogName} onPhotoLoad={() => setPhotoReady(true)} />
        <View style={styles.actions}>
          <Button title="Close" variant="secondary" onPress={onClose} disabled={sharing} />
          <Button title={sharing ? 'Preparing…' : 'Share'} onPress={share} disabled={!photoReady || sharing} />
        </View>
        {!photoReady && <ActivityIndicator style={{ marginTop: 12 }} color={c.tint} />}
      </ScrollView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  card: {
    width: CARD_WIDTH,
    alignSelf: 'center',
    backgroundColor: L.background,
    borderRadius: 24,
    padding: 16,
    borderWidth: StyleSheet.hairlineWidth,
    borderColor: L.border,
  },
  photo: { width: CARD_WIDTH - 32, aspectRatio: 1, borderRadius: 16, backgroundColor: L.border },
  headline: { color: L.text, fontSize: 20, fontWeight: '700', marginTop: 14, lineHeight: 26 },
  row: { flexDirection: 'row', alignItems: 'center', marginTop: 12, gap: 14 },
  legend: { flex: 1, gap: 8 },
  legendRow: { flexDirection: 'row', alignItems: 'center' },
  swatch: { width: 10, height: 10, borderRadius: 5, marginRight: 8 },
  legendName: { flex: 1, color: L.text, fontSize: 13 },
  legendPct: { color: L.text, fontSize: 13, fontWeight: '600', fontVariant: ['tabular-nums'], marginLeft: 6 },
  footer: {
    marginTop: 14,
    paddingTop: 10,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: L.border,
    alignItems: 'center',
    gap: 2,
  },
  brand: { color: L.tint, fontSize: 13, fontWeight: '700' },
  fine: { color: L.muted, fontSize: 11 },
  sheet: { padding: 16, paddingTop: 24, paddingBottom: 48 },
  sheetTitle: { fontSize: 20, fontWeight: '700', marginBottom: 16, textAlign: 'center' },
  actions: { flexDirection: 'row', gap: 12, marginTop: 20 },
});
