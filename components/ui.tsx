import { Pressable, StyleSheet, Text, View, type PressableProps, type ViewProps } from 'react-native';

import { useThemeColor } from '@/components/Themed';

export function useColors() {
  return {
    text: useThemeColor({}, 'text'),
    muted: useThemeColor({}, 'muted'),
    background: useThemeColor({}, 'background'),
    card: useThemeColor({}, 'card'),
    border: useThemeColor({}, 'border'),
    tint: useThemeColor({}, 'tint'),
    safe: useThemeColor({}, 'safe'),
    caution: useThemeColor({}, 'caution'),
    danger: useThemeColor({}, 'danger'),
  };
}

export function Card({ style, ...rest }: ViewProps) {
  const c = useColors();
  return <View style={[styles.card, { backgroundColor: c.card, borderColor: c.border }, style]} {...rest} />;
}

export function SectionTitle({ children }: { children: React.ReactNode }) {
  const c = useColors();
  return <Text style={[styles.section, { color: c.muted }]}>{children}</Text>;
}

export function Button({
  title,
  variant = 'primary',
  style,
  ...rest
}: PressableProps & { title: string; variant?: 'primary' | 'secondary' }) {
  const c = useColors();
  const primary = variant === 'primary';
  return (
    <Pressable
      accessibilityRole="button"
      style={({ pressed }) => [
        styles.button,
        primary ? { backgroundColor: c.tint } : { borderColor: c.border, borderWidth: 1, backgroundColor: c.card },
        { opacity: pressed ? 0.75 : rest.disabled ? 0.5 : 1 },
        typeof style === 'function' ? undefined : style,
      ]}
      {...rest}>
      <Text style={[styles.buttonText, { color: primary ? '#fff' : c.text }]}>{title}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: { borderRadius: 16, borderWidth: StyleSheet.hairlineWidth, padding: 16 },
  section: {
    fontSize: 13,
    fontWeight: '600',
    textTransform: 'uppercase',
    letterSpacing: 0.6,
    marginTop: 24,
    marginBottom: 8,
  },
  button: { borderRadius: 12, paddingVertical: 14, paddingHorizontal: 18, alignItems: 'center', flex: 1 },
  buttonText: { fontSize: 16, fontWeight: '600' },
});
