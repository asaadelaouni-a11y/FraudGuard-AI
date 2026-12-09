import React from 'react';
import type { PropsWithChildren } from 'react';
import type { ColorValue } from 'react-native';
import { ActivityIndicator, Image, Pressable, StyleSheet, Text, View } from 'react-native';

export const color = {
  background: '#F5F7FB', white: '#FFFFFF', blue: '#2563EB', ink: '#0F172A', muted: '#64748B',
  border: '#E2E8F0', green: '#16A34A', red: '#DC2626', amber: '#D97706',
};

export const tones = {
  blue: { ink: '#1D4ED8', bg: '#EAF1FF', fill: color.blue },
  neutral: { ink: '#475569', bg: '#EEF2F7', fill: color.muted },
  green: { ink: '#166534', bg: '#EAF7EE', fill: color.green },
  red: { ink: '#B91C1C', bg: '#FEEEEE', fill: color.red },
  amber: { ink: '#92400E', bg: '#FFF3E0', fill: color.amber },
};

const glyphs = {
  shield: require('../assets/icons/shield.png'),
  grid: require('../assets/icons/grid.png'),
  list: require('../assets/icons/list.png'),
  bell: require('../assets/icons/bell.png'),
  chart: require('../assets/icons/chart.png'),
  scan: require('../assets/icons/scan.png'),
  logout: require('../assets/icons/logout.png'),
  chevron: require('../assets/icons/chevron.png'),
  arrow: require('../assets/icons/arrow.png'),
  check: require('../assets/icons/check.png'),
  blocked: require('../assets/icons/blocked.png'),
  clock: require('../assets/icons/clock.png'),
  lock: require('../assets/icons/lock.png'),
  user: require('../assets/icons/user.png'),
  info: require('../assets/icons/info.png'),
};

export type Glyph = keyof typeof glyphs;
export type Tone = keyof typeof tones;

export function Icon({ name, tint = color.muted, size = 20 }: { name: Glyph; tint?: ColorValue; size?: number }) {
  return <Image source={glyphs[name]} resizeMode="contain" accessible={false} style={{ width: size, height: size, tintColor: tint }} />;
}

export function Brand({ compact = false }: { compact?: boolean }) {
  return <View style={[styles.brand, compact && styles.brandCompact]}>
    <View style={[styles.brandMark, compact && styles.brandSmall]}><Icon name="shield" tint={color.white} size={compact ? 22 : 27} /></View>
    <View style={styles.flex}>
      <Text style={[styles.brandName, compact && styles.brandNameSmall]}>FraudGuard<Text style={styles.accent}>-AI</Text></Text>
      {!compact && <Text style={styles.small}>Centre de surveillance</Text>}
    </View>
  </View>;
}

export function Tile({ name, tone = 'blue' }: { name: Glyph; tone?: Tone }) {
  return <View style={[styles.tile, { backgroundColor: tones[tone].bg }]}><Icon name={name} tint={tones[tone].ink} size={19} /></View>;
}

export function Badge({ text, tone = 'neutral' }: { text: string; tone?: Tone }) {
  return <View style={[styles.badge, { backgroundColor: tones[tone].bg }]}>
    <View style={[styles.dot, { backgroundColor: tones[tone].fill }]} />
    <Text style={[styles.badgeText, { color: tones[tone].ink }]}>{text}</Text>
  </View>;
}

export function Card({ children }: PropsWithChildren) {
  return <View style={styles.card}>{children}</View>;
}

export function Section({ title, description, icon }: { title: string; description?: string; icon?: Glyph }) {
  return <View style={styles.section}>
    <View style={styles.flex}>
      <Text accessibilityRole="header" style={styles.sectionTitle}>{title}</Text>
      {description && <Text style={styles.small}>{description}</Text>}
    </View>
    {icon && <Tile name={icon} />}
  </View>;
}

export function Line({ label, value }: { label: string; value: string }) {
  return <View style={styles.line}>
    <Text style={[styles.small, styles.flex]}>{label}</Text>
    <Text style={styles.lineValue}>{value}</Text>
  </View>;
}

export function Meter({ segments }: { segments: { weight: number; tone: Tone }[] }) {
  return <View style={styles.meter} importantForAccessibility="no-hide-descendants">
    {segments.filter(segment => segment.weight > 0).map(segment =>
      <View key={segment.tone} style={{ flex: segment.weight, backgroundColor: tones[segment.tone].fill }} />)}
  </View>;
}

export function Action({ label, action, icon, busy, secondary, disabled }: {
  label: string; action: () => void; icon?: Glyph; busy?: boolean; secondary?: boolean; disabled?: boolean;
}) {
  const ink = secondary ? tones.blue.ink : color.white;
  return <Pressable
    accessibilityRole="button"
    accessibilityState={{ disabled: Boolean(disabled || busy), busy: Boolean(busy) }}
    disabled={disabled || busy}
    onPress={action}
    style={({ pressed }) => [styles.action, secondary && styles.secondary, (pressed || disabled) && styles.faded]}
  >
    {busy && <ActivityIndicator color={ink} />}
    <Text style={[styles.actionText, { color: ink }]}>{label}</Text>
    {!busy && icon && <Icon name={icon} tint={ink} size={18} />}
  </Pressable>;
}

export function Notice({ children, danger = false }: PropsWithChildren<{ danger?: boolean }>) {
  const tone = tones[danger ? 'red' : 'amber'];
  return <View accessibilityRole="alert" accessibilityLiveRegion="polite" style={[styles.notice, { backgroundColor: tone.bg }]}>
    <Icon name="info" tint={tone.ink} size={18} />
    <Text style={[styles.flex, styles.noteText, { color: tone.ink }]}>{children}</Text>
  </View>;
}

export function State({ title, description, icon = 'info', busy = false, retry }: {
  title: string; description: string; icon?: Glyph; busy?: boolean; retry?: () => void;
}) {
  return <Card>
    <View style={styles.state}>
      {busy ? <ActivityIndicator accessibilityLabel={title} color={color.blue} /> : <Tile name={icon} />}
      <Text accessibilityRole="header" style={[styles.sectionTitle, styles.center]}>{title}</Text>
      <Text style={[styles.body, styles.center]}>{description}</Text>
      {retry && <Action label="Réessayer" action={retry} secondary />}
    </View>
  </Card>;
}

export function Radar({ compact = false }: { compact?: boolean }) {
  return <View importantForAccessibility="no-hide-descendants" pointerEvents="none" style={[styles.radar, compact && styles.radarCompact]}>
    {[100, 145, 190, 235, 280].map(size => <View key={size} style={[styles.ring, { width: size, height: size, borderRadius: size / 2 }]} />)}
    <View style={styles.radarCenter}><Icon name="shield" tint={color.white} size={compact ? 31 : 48} /></View>
    <View style={[styles.radarDot, { top: '27%', right: '24%' }]} />
    <View style={[styles.radarDot, { bottom: '24%', left: '24%' }]} />
  </View>;
}

export const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: color.background },
  flex: { flex: 1, minWidth: 0 },
  content: { gap: 14, padding: 18, paddingBottom: 24, width: '100%', maxWidth: 720, alignSelf: 'center' },
  body: { color: color.muted, fontSize: 14, lineHeight: 20 },
  small: { color: color.muted, fontSize: 12, lineHeight: 17 },
  accent: { color: color.blue },
  title: { color: color.ink, fontSize: 34, lineHeight: 39, letterSpacing: -1.3, fontWeight: '800' },
  sectionTitle: { color: color.ink, fontSize: 18, letterSpacing: -.4, fontWeight: '700' },
  section: { flexDirection: 'row', alignItems: 'flex-start', gap: 12, marginBottom: 4 },
  brand: { flexDirection: 'row', alignItems: 'center', gap: 10, minWidth: 0 },
  brandCompact: { flex: 1 },
  brandMark: { alignItems: 'center', justifyContent: 'center', width: 46, height: 46, backgroundColor: color.blue, borderRadius: 13 },
  brandSmall: { width: 36, height: 36, borderRadius: 10 },
  brandName: { color: color.ink, fontSize: 23, fontWeight: '800', letterSpacing: -.7 },
  brandNameSmall: { fontSize: 18 },
  tile: { width: 36, height: 36, borderRadius: 10, alignItems: 'center', justifyContent: 'center', flexShrink: 0 },
  badge: { flexDirection: 'row', alignItems: 'center', alignSelf: 'flex-start', flexShrink: 1, gap: 6, borderRadius: 30, paddingHorizontal: 9, paddingVertical: 5 },
  badgeText: { fontSize: 11, fontWeight: '700', flexShrink: 1 },
  dot: { width: 6, height: 6, borderRadius: 3, flexShrink: 0 },
  card: { gap: 10, padding: 15, borderRadius: 16, backgroundColor: color.white, borderWidth: 1, borderColor: color.border, boxShadow: '0 3px 12px rgba(15, 23, 42, 0.045)' },
  line: { minHeight: 31, gap: 10, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: color.border, paddingVertical: 5 },
  lineValue: { color: color.ink, fontSize: 13, fontWeight: '600', flexShrink: 1, textAlign: 'right', fontVariant: ['tabular-nums'] },
  meter: { height: 8, flexDirection: 'row', borderRadius: 8, overflow: 'hidden', backgroundColor: '#EDF2F8' },
  action: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', minHeight: 48, paddingHorizontal: 14, paddingVertical: 8, borderRadius: 10, gap: 8, backgroundColor: color.blue },
  actionText: { fontWeight: '700', fontSize: 14, flexShrink: 1, textAlign: 'center' },
  secondary: { backgroundColor: '#EAF1FF' },
  faded: { opacity: .73 },
  notice: { flexDirection: 'row', alignItems: 'flex-start', padding: 12, gap: 9, borderRadius: 10 },
  noteText: { fontSize: 13, lineHeight: 18 },
  state: { minHeight: 115, alignItems: 'center', justifyContent: 'center', gap: 9, paddingVertical: 12 },
  center: { textAlign: 'center' },
  radar: { position: 'absolute', width: 290, height: 290, right: -60, top: -56, alignItems: 'center', justifyContent: 'center' },
  radarCompact: { right: -125, top: -75, opacity: .7 },
  ring: { borderColor: '#DBEAFE50', borderWidth: 1, position: 'absolute' },
  radarCenter: { width: 74, height: 74, alignItems: 'center', justifyContent: 'center', borderRadius: 20, borderWidth: 1, borderColor: '#DBEAFE55', backgroundColor: '#4A78E8', transform: [{rotate: '-10deg'}] },
  radarDot: { position: 'absolute', width: 5, height: 5, borderRadius: 3, backgroundColor: '#BFDBFE' },
});
