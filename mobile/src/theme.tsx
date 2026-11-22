import type { ReactNode } from 'react';
import { ActivityIndicator, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';

export const colors = {
  ivory: '#FFF8EC', paper: '#FFFDF9', plum: '#24072E', purple: '#5C1D64',
  gold: '#E8B74E', ink: '#231823', muted: '#685664', border: '#E1D3DA',
};
export const serif = Platform.select({ ios: 'Georgia', android: 'serif', web: 'Georgia, serif', default: 'serif' });

const paths = {
  home: 'M2.5 10 12 2.75 21.5 10M5 8.4V21h14V8.4M10 21v-7h4v7',
  catalog: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  bag: 'M5 7h14l2 14H3L5 7ZM9 9V6a3 3 0 1 1 6 0v3',
  receipt: 'M6 3h12v18l-3-2-3 2-3-2-3 2V3ZM9 8h6m-6 4h6',
  back: 'm14 6-6 6 6 6',
  arrow: 'M4 12h15m-5-5 5 5-5 5',
  search: 'm16 16 5 5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0Z',
  plus: 'M5 12h14M12 5v14',
  minus: 'M5 12h14',
  check: 'm4 12 5 5L20 6',
};
export type SymbolName = keyof typeof paths;

export function Icon({ name, color = colors.plum, size = 22 }: { name: SymbolName; color?: string; size?: number }) {
  return <Svg width={size} height={size} viewBox="0 0 24 24" accessible={false}>
    <Path d={paths[name]} fill="none" stroke={color} strokeWidth={1.55} strokeLinecap="round" strokeLinejoin="round" />
  </Svg>;
}

export function Action({ children, onPress, quiet = false, gold = false, busy = false, disabled = false }: {
  children: ReactNode; onPress: () => void; quiet?: boolean; gold?: boolean; busy?: boolean; disabled?: boolean;
}) {
  const foreground = quiet || gold ? colors.plum : colors.ivory;
  return <Pressable accessibilityRole="button" accessibilityState={{ busy, disabled: disabled || busy }}
    disabled={disabled || busy} onPress={onPress}
    style={({ pressed }) => [styles.action, quiet && styles.quiet, gold && styles.gold, (pressed || disabled) && styles.dim]}>
    {busy ? <ActivityIndicator color={foreground} /> : <Text style={[styles.actionLabel, { color: foreground }]}>{children}</Text>}
  </Pressable>;
}

export function Notice({ children }: { children: ReactNode }) {
  return <View style={styles.notice}><Text accessibilityLiveRegion="polite" style={styles.noticeText}>{children}</Text></View>;
}

const styles = StyleSheet.create({
  action: { minHeight: 48, borderRadius: 5, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.plum, paddingHorizontal: 18, paddingVertical: 10 },
  quiet: { backgroundColor: 'transparent', borderWidth: 1, borderColor: colors.border },
  gold: { backgroundColor: colors.gold },
  dim: { opacity: 0.55 },
  actionLabel: { textAlign: 'center', fontWeight: '700', fontSize: 14, letterSpacing: 0.2 },
  notice: { borderWidth: 1, borderColor: colors.border, borderRadius: 6, padding: 14, backgroundColor: colors.paper },
  noticeText: { color: colors.purple, fontSize: 13, lineHeight: 19 },
});
