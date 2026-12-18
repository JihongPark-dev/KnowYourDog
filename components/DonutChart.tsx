import { StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, G } from 'react-native-svg';

import { useColors } from '@/components/ui';

export interface DonutSlice {
  value: number; // 0..1
  color: string;
}

/**
 * Donut chart built from stroked circles. Each slice is an arc drawn with
 * strokeDasharray, starting at 12 o'clock, with a small gap between slices.
 */
export function DonutChart({
  slices,
  size = 220,
  thickness = 28,
  centerLabel,
  centerSub,
}: {
  slices: DonutSlice[];
  size?: number;
  thickness?: number;
  centerLabel?: string;
  centerSub?: string;
}) {
  const c = useColors();
  const r = (size - thickness) / 2;
  const circ = 2 * Math.PI * r;
  const gap = slices.length > 1 ? 3 : 0; // px gap between slices

  let offset = 0;
  return (
    <View style={{ width: size, height: size }}>
      <Svg width={size} height={size}>
        <G rotation={-90} origin={`${size / 2}, ${size / 2}`}>
          <Circle cx={size / 2} cy={size / 2} r={r} stroke={c.border} strokeWidth={thickness} fill="none" />
          {slices.map((s, i) => {
            const len = Math.max(0, s.value * circ - gap);
            const el = (
              <Circle
                key={i}
                cx={size / 2}
                cy={size / 2}
                r={r}
                stroke={s.color}
                strokeWidth={thickness}
                fill="none"
                strokeDasharray={`${len} ${circ - len}`}
                strokeDashoffset={-offset}
              />
            );
            offset += s.value * circ;
            return el;
          })}
        </G>
      </Svg>
      {(centerLabel || centerSub) && (
        <View style={[StyleSheet.absoluteFill, styles.center]} pointerEvents="none">
          {centerLabel ? <Text style={[styles.label, { color: c.text }]}>{centerLabel}</Text> : null}
          {centerSub ? (
            <Text style={[styles.sub, { color: c.muted }]} numberOfLines={2}>
              {centerSub}
            </Text>
          ) : null}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  center: { alignItems: 'center', justifyContent: 'center', paddingHorizontal: 44 },
  label: { fontSize: 32, fontWeight: '700' },
  sub: { fontSize: 13, textAlign: 'center', marginTop: 2 },
});
