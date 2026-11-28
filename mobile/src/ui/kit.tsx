// Kit de composants NÉVARYS (Imperial Nocturne) : typographie, écrans, champs, puces, cartes, lignes de liste.
// Cibles tactiles ≥ 44 pt, rôles et états d'accessibilité, texte système agrandi pris en charge (plafonds sur les titres).
import { useState, type ComponentProps, type ReactNode } from 'react';
import {
  ActivityIndicator, Image, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View,
  useWindowDimensions, type StyleProp, type TextStyle, type ViewStyle,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { miseEnPage } from '../layout';
import { colors, fonts, Icon, type SymbolName } from '../theme';
import { haptic } from '../haptics';

export const useLayout = () => {
  const f = useWindowDimensions();
  return miseEnPage(f.width, f.height, f.fontScale);
};

type Variant = 'display' | 'h1' | 'h2' | 'h3' | 'body' | 'small' | 'label' | 'price';
const variants: Record<Variant, TextStyle> = {
  display: { fontFamily: fonts.title, fontSize: 32, lineHeight: 38, color: colors.text },
  h1: { fontFamily: fonts.title, fontSize: 26, lineHeight: 32, color: colors.text },
  h2: { fontFamily: fonts.title, fontSize: 21, lineHeight: 27, color: colors.text },
  h3: { fontFamily: fonts.bold, fontSize: 16, lineHeight: 22, color: colors.text },
  body: { fontFamily: fonts.body, fontSize: 15, lineHeight: 22, color: colors.muted },
  small: { fontFamily: fonts.body, fontSize: 13, lineHeight: 19, color: colors.mauve },
  label: { fontFamily: fonts.bold, fontSize: 11, lineHeight: 16, letterSpacing: 1.4, textTransform: 'uppercase', color: colors.gold },
  price: { fontFamily: fonts.bold, fontSize: 16, lineHeight: 22, color: colors.goldLight },
};
const titres: Variant[] = ['display', 'h1', 'h2'];

export function T({ v = 'body', color, style, children, header, ...rest }: {
  v?: Variant; color?: string; style?: StyleProp<TextStyle>; children: ReactNode; header?: boolean;
} & Omit<ComponentProps<typeof Text>, 'style'>) {
  return <Text accessibilityRole={header ? 'header' : undefined} maxFontSizeMultiplier={titres.includes(v) ? 1.6 : undefined}
    style={[variants[v], color ? { color } : null, style]} {...rest}>{children}</Text>;
}

/** Écran : fond nocturne, colonne centrée bornée, marges adaptatives, tirer pour rafraîchir, pied fixe facultatif. */
export function Screen({ children, scroll = true, onRefresh, refreshing = false, footer, padBottom = true, gap = 16 }: {
  children: ReactNode; scroll?: boolean; onRefresh?: () => void; refreshing?: boolean; footer?: ReactNode; padBottom?: boolean; gap?: number;
}) {
  const mise = useLayout();
  const insets = useSafeAreaInsets();
  const contenu = { paddingHorizontal: mise.gouttiere, paddingTop: 12, paddingBottom: padBottom ? 24 + (footer ? 0 : insets.bottom) : 0, gap, width: '100%' as const, maxWidth: mise.coquille, alignSelf: 'center' as const };
  return <View style={styles.screen}>
    {scroll
      ? <ScrollView contentContainerStyle={contenu} keyboardShouldPersistTaps="handled" contentInsetAdjustmentBehavior="automatic"
          refreshControl={onRefresh ? <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.gold} colors={[colors.gold]} /> : undefined}>
          {children}
        </ScrollView>
      : <View style={[contenu, { flex: 1 }]}>{children}</View>}
    {footer ? <View style={[styles.footer, { paddingBottom: 12 + insets.bottom, paddingHorizontal: mise.gouttiere }]}>
      <View style={{ width: '100%', maxWidth: mise.coquille, alignSelf: 'center', gap: 10 }}>{footer}</View></View> : null}
  </View>;
}

export function Section({ title, action, onAction, children }: { title: string; action?: string; onAction?: () => void; children: ReactNode }) {
  return <View style={{ gap: 12 }}>
    <View style={styles.sectionHead}>
      <T v="h2" header style={{ flex: 1 }}>{title}</T>
      {action && onAction ? <Pressable accessibilityRole="link" onPress={onAction} hitSlop={10} style={styles.minTouch}><T v="small" color={colors.gold}>{action}</T></Pressable> : null}
    </View>
    {children}
  </View>;
}

export function Card({ children, style, onPress, label }: { children: ReactNode; style?: StyleProp<ViewStyle>; onPress?: () => void; label?: string }) {
  if (onPress) return <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={() => { haptic.tap(); onPress(); }}
    style={({ pressed }) => [styles.card, style, pressed && styles.pressed]}>{children}</Pressable>;
  return <View style={[styles.card, style]}>{children}</View>;
}

/** Ligne de liste native : icône, titre, sous-titre, valeur, chevron. */
export function Row({ title, subtitle, value, icon, onPress, destructive, badge, last }: {
  title: string; subtitle?: string; value?: string; icon?: SymbolName; onPress?: () => void; destructive?: boolean; badge?: string | number; last?: boolean;
}) {
  const body = <>
    {icon ? <View style={styles.rowIcon}><Icon name={icon} size={20} color={destructive ? colors.error : colors.gold} /></View> : null}
    <View style={{ flex: 1, gap: 2 }}>
      <T v="h3" color={destructive ? colors.error : colors.text}>{title}</T>
      {subtitle ? <T v="small">{subtitle}</T> : null}
    </View>
    {badge ? <View style={styles.badge}><Text style={styles.badgeText}>{badge}</Text></View> : null}
    {value ? <T v="small" style={{ maxWidth: '40%', textAlign: 'right' }}>{value}</T> : null}
    {onPress ? <Icon name="chevron" size={18} color={colors.mauve} /> : null}
  </>;
  const style = [styles.row, !last && styles.rowBorder];
  return onPress
    ? <Pressable accessibilityRole="button" accessibilityLabel={[title, subtitle, value].filter(Boolean).join(', ')} onPress={() => { haptic.select(); onPress(); }}
        style={({ pressed }) => [style, pressed && styles.pressed]}>{body}</Pressable>
    : <View style={style}>{body}</View>;
}

/** Ligne de récapitulatif (libellé à gauche, montant à droite) pour les cartes de totaux. */
export function Line({ label, value, tone, sub, strong }: { label: string; value: string; tone?: 'ok'; sub?: string; strong?: boolean }) {
  return <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', gap: 12 }}>
    <View style={{ flex: 1 }}><T v={strong ? 'h3' : 'body'} color={strong ? colors.text : colors.muted}>{label}</T>{sub ? <T v="small">{sub}</T> : null}</View>
    <T v={strong ? 'price' : 'body'} color={tone === 'ok' ? colors.ok : strong ? undefined : colors.text} style={strong ? { fontSize: 20 } : { fontFamily: fonts.semibold }}>{value}</T>
  </View>;
}

export function Group({ children }: { children: ReactNode }) {
  return <View style={styles.group}>{children}</View>;
}

export function Chip({ label, selected, onPress, icon }: { label: string; selected?: boolean; onPress: () => void; icon?: SymbolName }) {
  return <Pressable accessibilityRole="button" accessibilityState={{ selected: !!selected }} onPress={() => { haptic.select(); onPress(); }}
    style={({ pressed }) => [styles.chip, selected && styles.chipOn, pressed && styles.pressed]}>
    {icon ? <Icon name={icon} size={16} color={selected ? colors.onGold : colors.gold} /> : null}
    <Text style={[styles.chipText, selected && { color: colors.onGold }]} maxFontSizeMultiplier={1.4}>{label}</Text>
  </Pressable>;
}

export function Badge({ children, tone = 'gold' }: { children: ReactNode; tone?: 'gold' | 'ok' | 'error' | 'muted' }) {
  const fond = { gold: 'rgba(230,196,119,0.16)', ok: 'rgba(111,220,156,0.16)', error: 'rgba(255,138,138,0.16)', muted: colors.surface3 }[tone];
  const texte = { gold: colors.goldLight, ok: colors.ok, error: colors.error, muted: colors.muted }[tone];
  return <View style={[styles.pill, { backgroundColor: fond }]}><Text style={[styles.pillText, { color: texte }]} maxFontSizeMultiplier={1.4}>{children}</Text></View>;
}

type FieldProps = Omit<ComponentProps<typeof TextInput>, 'style'> & {
  label: string; error?: string; hint?: string; secret?: boolean; multiline?: boolean; action?: { label: string; onPress: () => void; disabled?: boolean };
};
export function Field({ label, error, hint, secret, multiline, action, ...rest }: FieldProps) {
  const [shown, setShown] = useState(false);
  const [focus, setFocus] = useState(false);
  return <View style={{ gap: 6 }}>
    <T v="small" color={colors.muted} style={{ fontFamily: fonts.semibold }}>{label}</T>
    <View style={[styles.field, focus && styles.fieldFocus, !!error && styles.fieldError]}>
      <TextInput accessibilityLabel={label} placeholderTextColor={colors.mauve} selectionColor={colors.gold}
        secureTextEntry={secret && !shown} multiline={multiline} textAlignVertical={multiline ? 'top' : 'center'}
        onFocus={() => setFocus(true)} onBlur={() => setFocus(false)} maxFontSizeMultiplier={1.6}
        style={[styles.input, multiline && { minHeight: 96, paddingTop: 12 }]} {...rest} />
      {secret ? <Pressable accessibilityRole="button" accessibilityLabel={shown ? 'Masquer le mot de passe' : 'Afficher le mot de passe'} hitSlop={8}
        onPress={() => setShown(s => !s)} style={styles.minTouch}><Icon name={shown ? 'eyeoff' : 'eye'} size={18} color={colors.mauve} /></Pressable> : null}
      {action ? <Pressable accessibilityRole="button" accessibilityLabel={action.label} accessibilityState={{ disabled: !!action.disabled }} disabled={action.disabled} onPress={action.onPress} hitSlop={6}
        style={[styles.minTouch, { paddingHorizontal: 6, opacity: action.disabled ? 0.45 : 1 }]}><T v="h3" color={colors.gold}>{action.label}</T></Pressable> : null}
    </View>
    {error ? <T v="small" color={colors.error} accessibilityLiveRegion="polite">{error}</T> : hint ? <T v="small">{hint}</T> : null}
  </View>;
}

export function Stars({ value, size = 14, count }: { value: number | null; size?: number; count?: number }) {
  if (value === null) return count ? <T v="small">{count} avis</T> : null;
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: 2 }} accessible accessibilityLabel={`Note ${value} sur 5${count !== undefined ? `, ${count} avis` : ''}`}>
    {[1, 2, 3, 4, 5].map(i => <Icon key={i} name="star" size={size} color={colors.gold} filled={i <= Math.round(value)} />)}
    {count !== undefined ? <T v="small" style={{ marginLeft: 4 }}>({count})</T> : null}
  </View>;
}

export function Photo({ uri, style, label }: { uri: string | null | undefined; style?: StyleProp<ViewStyle>; label?: string }) {
  const [failed, setFailed] = useState(false);
  if (!uri || failed) return <View style={[styles.photoEmpty, style]} accessibilityLabel={label}><Image source={require('../../assets/brand.png')} style={{ width: '40%', height: '40%', opacity: 0.5 }} resizeMode="contain" /></View>;
  return <Image source={{ uri }} accessibilityLabel={label} accessible={!!label} style={[{ backgroundColor: colors.surface2 }, style as never]} resizeMode="cover" onError={() => setFailed(true)} />;
}

export function Spinner() { return <View style={{ padding: 32, alignItems: 'center' }}><ActivityIndicator color={colors.gold} /></View>; }

export function Divider() { return <View style={{ height: 1, backgroundColor: colors.border }} />; }

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.nocturne },
  footer: { borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surfaceLow, paddingTop: 12 },
  sectionHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  minTouch: { minHeight: 44, minWidth: 44, alignItems: 'center', justifyContent: 'center' },
  card: { backgroundColor: colors.card, borderRadius: 16, borderWidth: 1, borderColor: colors.border, padding: 16, gap: 8 },
  pressed: { opacity: 0.85, transform: [{ scale: 0.99 }] },
  group: { backgroundColor: colors.card, borderRadius: 16, borderWidth: 1, borderColor: colors.border, overflow: 'hidden' },
  row: { minHeight: 56, flexDirection: 'row', alignItems: 'center', gap: 12, paddingHorizontal: 16, paddingVertical: 12 },
  rowBorder: { borderBottomWidth: 1, borderBottomColor: colors.border },
  rowIcon: { width: 36, height: 36, borderRadius: 18, backgroundColor: colors.imperial, alignItems: 'center', justifyContent: 'center' },
  badge: { minWidth: 22, height: 22, borderRadius: 11, backgroundColor: colors.magenta, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 6 },
  badgeText: { color: colors.text, fontFamily: fonts.bold, fontSize: 12 },
  chip: { minHeight: 40, flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 14, borderRadius: 20, borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.imperial },
  chipOn: { backgroundColor: colors.gold, borderColor: colors.goldLight },
  chipText: { color: colors.text, fontFamily: fonts.semibold, fontSize: 13 },
  pill: { alignSelf: 'flex-start', borderRadius: 10, paddingHorizontal: 10, paddingVertical: 4 },
  pillText: { fontFamily: fonts.bold, fontSize: 11, letterSpacing: 0.4 },
  field: { minHeight: 52, flexDirection: 'row', alignItems: 'center', borderWidth: 1, borderColor: colors.border, borderRadius: 12, backgroundColor: colors.surface, paddingHorizontal: 14 },
  fieldFocus: { borderColor: colors.gold },
  fieldError: { borderColor: colors.error },
  input: { flex: 1, minHeight: 50, color: colors.text, fontFamily: fonts.body, fontSize: 16 },
  photoEmpty: { backgroundColor: colors.surface2, alignItems: 'center', justifyContent: 'center' },
});
export { styles as kitStyles };
