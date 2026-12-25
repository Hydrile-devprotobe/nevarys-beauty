// Kit de composants NÉVARYS (Imperial Nocturne) : typographie, écrans, champs, puces, cartes, lignes de liste.
// Cibles tactiles ≥ 44 pt, rôles et états d'accessibilité, texte système agrandi pris en charge (plafonds sur les titres).
import { BottomTabBarHeightContext } from '@react-navigation/bottom-tabs';
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ComponentProps, type ReactNode, type RefObject } from 'react';
import {
  ActivityIndicator, Image, Keyboard, Platform, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View,
  useWindowDimensions, type StyleProp, type TextStyle, type ViewStyle,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { defilementUtile, recouvrement } from '../clavier';
import { miseEnPage } from '../layout';
import { useOnline } from '../state/network';
import { APPUI, CIBLE, colors, fonts, Icon, Lueur, rayons, tailles, useReduceMotion, type SymbolName } from '../theme';
import { haptic } from '../haptics';

export const useLayout = () => {
  const f = useWindowDimensions();
  return miseEnPage(f.width, f.height, f.fontScale);
};

type Variant = 'display' | 'h1' | 'h2' | 'h3' | 'body' | 'small' | 'label' | 'price' | 'total';
/** Chiffres alignés : ceux de Playfair, elzéviriens, font lire « 0 » comme « o » (même règle que le site). */
const titre = { fontVariant: ['lining-nums' as const] };
const variants: Record<Variant, TextStyle> = {
  display: { ...titre, fontFamily: fonts.title, fontSize: tailles.xxxl, lineHeight: 42, color: colors.text },
  h1: { ...titre, fontFamily: fonts.titleItalic, fontSize: tailles.xxl, lineHeight: 36, color: colors.goldLight },
  h2: { ...titre, fontFamily: fonts.title, fontSize: tailles.xl, lineHeight: 28, color: colors.text },
  h3: { fontFamily: fonts.bold, fontSize: tailles.m, lineHeight: 22, color: colors.text },
  body: { fontFamily: fonts.body, fontSize: tailles.m, lineHeight: 24, color: colors.muted },
  small: { fontFamily: fonts.body, fontSize: tailles.s, lineHeight: 20, color: colors.mauve },
  label: { fontFamily: fonts.bold, fontSize: tailles.xs, lineHeight: 18, letterSpacing: 0.4, color: colors.gold },
  price: { fontFamily: fonts.bold, fontSize: tailles.m, lineHeight: 22, color: colors.goldLight },
  total: { fontFamily: fonts.bold, fontSize: tailles.xl, lineHeight: 28, color: colors.goldLight },
};
const titres: Variant[] = ['display', 'h1', 'h2'];

export function T({ v = 'body', color, style, children, header, ...rest }: {
  v?: Variant; color?: string; style?: StyleProp<TextStyle>; children: ReactNode; header?: boolean;
} & Omit<ComponentProps<typeof Text>, 'style'>) {
  return <Text accessibilityRole={header ? 'header' : undefined} maxFontSizeMultiplier={titres.includes(v) ? 1.6 : undefined}
    style={[variants[v], color ? { color } : null, style]} {...rest}>{children}</Text>;
}

/** Bandeau « hors connexion » : placé sous l'en-tête de chaque écran, il ne passe jamais sous l'encoche. */
export function OfflineBanner() {
  if (useOnline()) return null;
  return <View style={styles.offline} accessibilityLiveRegion="polite" accessibilityRole="alert">
    <Icon name="wifioff" size={16} color={colors.onGold} />
    <Text style={styles.offlineText} maxFontSizeMultiplier={1.4}>Connexion interrompue. Votre sac est conservé.</Text>
  </View>;
}

/** Hauteur recouverte par le clavier, mesurée à chaque ouverture (0 si le système a déjà réduit la fenêtre). */
function useClavier(vue: RefObject<View | null>) {
  const [etat, setEtat] = useState({ recouvert: 0, haut: Infinity });
  useEffect(() => {
    const ios = Platform.OS === 'ios';
    const ouvert = Keyboard.addListener(ios ? 'keyboardWillShow' : 'keyboardDidShow', e => {
      const haut = e.endCoordinates.screenY;
      vue.current?.measureInWindow((_x, y, _l, h) => setEtat({ recouvert: recouvrement(y + h, haut), haut }));
    });
    const ferme = Keyboard.addListener(ios ? 'keyboardWillHide' : 'keyboardDidHide', () => setEtat({ recouvert: 0, haut: Infinity }));
    return () => { ouvert.remove(); ferme.remove(); };
  }, [vue]);
  return etat;
}
const ChampActif = createContext<(champ: View | null) => void>(() => undefined);

/** Écran : fond nocturne et lueur prune, colonne centrée bornée, zones sûres, clavier, bandeau réseau, tirer pour rafraîchir, pied fixe facultatif. */
export function Screen({ children, scroll = true, onRefresh, refreshing = false, footer, entete, gap = 16 }: {
  children: ReactNode; scroll?: boolean; onRefresh?: () => void; refreshing?: boolean; footer?: ReactNode; entete?: ReactNode; gap?: number;
}) {
  const mise = useLayout();
  const insets = useSafeAreaInsets();
  const reduce = useReduceMotion();
  // Dans un onglet, la barre du bas occupe déjà la zone sûre : on ne l'ajoute pas une seconde fois.
  const bas = useContext(BottomTabBarHeightContext) === undefined ? insets.bottom : 0;
  const racine = useRef<View>(null);
  const defileur = useRef<ScrollView>(null);
  const zone = useRef<View>(null);
  const position = useRef(0);
  const champ = useRef<View | null>(null);
  const clavier = useClavier(racine);
  const ouvert = clavier.haut !== Infinity;
  const montrer = useCallback(() => {
    champ.current?.measureInWindow((_x, haut, _l, h) => zone.current?.measureInWindow((_a, z, _b, hz) => {
      const y = defilementUtile({ haut, bas: haut + h }, { haut: z, limite: z + hz });
      if (y > 0) defileur.current?.scrollTo({ y: position.current + y, animated: !reduce });
    }));
  }, [reduce]);
  // Le champ saisi reste visible une fois l'écran réduit par le clavier.
  useEffect(() => { if (ouvert) { const t = requestAnimationFrame(montrer); return () => cancelAnimationFrame(t); } }, [ouvert, clavier.recouvert, montrer]);
  const suivre = useCallback((c: View | null) => { champ.current = c; if (c && ouvert) requestAnimationFrame(montrer); }, [ouvert, montrer]);

  const contenu = { paddingHorizontal: mise.gouttiere, paddingTop: 12, paddingBottom: 24 + (footer || ouvert ? 0 : bas), gap, width: '100%' as const, maxWidth: mise.coquille, alignSelf: 'center' as const };
  return <View ref={racine} collapsable={false} style={[styles.screen, { paddingBottom: clavier.recouvert }]}>
    <Lueur fondu={!entete} />
    {entete}
    <OfflineBanner />
    <ChampActif.Provider value={suivre}>
      <View ref={zone} collapsable={false} style={styles.zone}>
        {scroll
          ? <ScrollView ref={defileur} contentContainerStyle={contenu} tabIndex={Platform.OS === 'web' ? 0 : undefined} keyboardShouldPersistTaps="handled" keyboardDismissMode={Platform.OS === 'ios' ? 'interactive' : 'on-drag'}
              contentInsetAdjustmentBehavior="never" scrollEventThrottle={64} onScroll={e => { position.current = e.nativeEvent.contentOffset.y; }}
              refreshControl={onRefresh ? <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.gold} colors={[colors.gold]} progressBackgroundColor={colors.surface3} /> : undefined}>
              {children}
            </ScrollView>
          : <View style={[contenu, { flex: 1 }]}>{children}</View>}
      </View>
      {footer ? <View style={[styles.footer, { paddingBottom: 12 + (ouvert ? 0 : bas), paddingHorizontal: mise.gouttiere }]}>
        <View style={{ width: '100%', maxWidth: mise.coquille, alignSelf: 'center', gap: 10 }}>{footer}</View></View> : null}
    </ChampActif.Provider>
  </View>;
}

/** Bouton d'icône d'en-tête : cible de 44 points, toujours nommé. */
export function BoutonIcone({ icon, label, onPress, color = colors.text, texte }: { icon: SymbolName; label: string; onPress: () => void; color?: string; texte?: string }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={() => { haptic.tap(); onPress(); }}
    style={({ pressed }) => [styles.minTouch, texte ? styles.iconeTexte : null, pressed && styles.pressed]}>
    <View><Icon name={icon} size={texte ? 18 : 22} color={color} /></View>
    {texte ? <T v="small" color={color} maxFontSizeMultiplier={1.2}>{texte}</T> : null}</Pressable>;
}
/** Concierge : le même bouton partout ; nommé dès qu'il y a la place, réduit à son signe à côté d'autres actions. */
export function BoutonConcierge({ onPress, compact = false }: { onPress: () => void; compact?: boolean }) {
  return <BoutonIcone icon="etincelle" label="Concierge" color={colors.gold} texte={compact ? undefined : 'Concierge'} onPress={onPress} />;
}

/** Actions d'en-tête : le système ajoute sa marge sur Android et iOS, l'export web non. */
export function EnTeteDroite({ children }: { children: ReactNode }) {
  return <View style={{ flexDirection: 'row', alignItems: 'center', marginRight: Platform.OS === 'web' ? 16 : 0 }}>{children}</View>;
}

export function Section({ title, action, onAction, children }: { title: string; action?: string; onAction?: () => void; children: ReactNode }) {
  return <View style={{ gap: 12 }}>
    <View style={styles.sectionHead}>
      <T v="h2" header style={{ flex: 1 }}>{title}</T>
      {action && onAction ? <Pressable accessibilityRole="link" accessibilityLabel={`${action} : ${title}`} onPress={onAction} style={styles.minTouch}><T v="small" color={colors.gold}>{action}</T></Pressable> : null}
    </View>
    {children}
  </View>;
}

/** Carte. `coche` en fait une case à cocher (état lu et affiché par la bordure) ; `inactive` la garde lisible mais sans action. */
export function Card({ children, style, onPress, label, coche, inactive = false }: { children: ReactNode; style?: StyleProp<ViewStyle>; onPress?: () => void; label?: string; coche?: boolean; inactive?: boolean }) {
  if (onPress) return <Pressable accessibilityRole={coche === undefined ? 'button' : 'checkbox'} accessibilityLabel={label} disabled={inactive}
    aria-checked={coche} aria-disabled={inactive} onPress={() => { haptic.tap(); onPress(); }}
    style={({ pressed }) => [styles.card, coche && styles.carteCochee, inactive && styles.inactive, style, pressed && styles.pressed]}>{children}</Pressable>;
  return <View style={[styles.card, style]}>{children}</View>;
}

/** Ligne de liste native : icône, titre, sous-titre, valeur, chevron. */
export function Row({ title, subtitle, value, icon, onPress, destructive, badge, last, expanded, label }: {
  title: string; subtitle?: string; value?: string; icon?: SymbolName; onPress?: () => void; destructive?: boolean; badge?: string | number; last?: boolean;
  /** Ligne qui se déplie sur place : l'état est annoncé et le chevron pivote. */
  expanded?: boolean; label?: string;
}) {
  const body = <>
    {icon ? <View style={styles.rowIcon}><Icon name={icon} size={20} color={destructive ? colors.error : colors.gold} /></View> : null}
    <View style={{ flex: 1, gap: 2 }}>
      <T v="h3" color={destructive ? colors.error : colors.text}>{title}</T>
      {subtitle ? <T v="small">{subtitle}</T> : null}
    </View>
    {badge ? <View style={styles.badge}><Text style={styles.badgeText}>{badge}</Text></View> : null}
    {value ? <T v="small" style={{ maxWidth: '40%', textAlign: 'right' }}>{value}</T> : null}
    {onPress ? <View style={expanded === undefined ? null : { transform: [{ rotate: expanded ? '-90deg' : '90deg' }] }}><Icon name="chevron" size={18} color={colors.mauve} /></View> : null}
  </>;
  const style = [styles.row, !last && styles.rowBorder];
  return onPress
    ? <Pressable accessibilityRole="button" accessibilityLabel={label ?? [title, subtitle, value, badge ? `${badge} à lire` : ''].filter(Boolean).join(', ')}
        aria-expanded={expanded} onPress={() => { haptic.select(); onPress(); }}
        style={({ pressed }) => [style, pressed && styles.pressed]}>{body}</Pressable>
    : <View style={style}>{body}</View>;
}

/** Ligne de récapitulatif (libellé à gauche, montant à droite) pour les cartes de totaux. */
export function Line({ label, value, tone, sub, strong }: { label: string; value: string; tone?: 'ok'; sub?: string; strong?: boolean }) {
  return <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', gap: 12 }}>
    <View style={{ flex: 1 }}><T v={strong ? 'h3' : 'body'} color={strong ? colors.text : colors.muted}>{label}</T>{sub ? <T v="small">{sub}</T> : null}</View>
    <T v={strong ? 'total' : 'body'} color={tone === 'ok' ? colors.ok : strong ? undefined : colors.text} style={strong ? { textAlign: 'right' } : { fontFamily: fonts.semibold }}>{value}</T>
  </View>;
}

export function Group({ children }: { children: ReactNode }) {
  return <View style={styles.group}>{children}</View>;
}

/** Puce : `selected` fourni = choix unique (bouton radio) ; `bascule` = case à cocher ; sinon simple bouton. */
export function Chip({ label, selected, onPress, icon, bascule }: { label: string; selected?: boolean; onPress: () => void; icon?: SymbolName; bascule?: boolean }) {
  return <Pressable accessibilityRole={selected === undefined ? 'button' : bascule ? 'checkbox' : 'radio'} aria-checked={selected}
    onPress={() => { haptic.select(); onPress(); }} style={({ pressed }) => [styles.chip, selected && styles.chipOn, pressed && styles.pressed]}>
    {icon ? <Icon name={icon} size={16} color={selected ? colors.onGold : colors.gold} /> : null}
    <Text style={[styles.chipText, selected && { color: colors.onGold }]} maxFontSizeMultiplier={1.6}>{label}</Text>
  </Pressable>;
}

/** Groupe de puces à choix unique, nommé pour les lecteurs d'écran ; `defile` l'aligne sur une seule ligne. */
export function Choix({ label, children, defile }: { label: string; children: ReactNode; defile?: boolean }) {
  if (defile) return <ScrollView horizontal showsHorizontalScrollIndicator={false} accessibilityRole="radiogroup" accessibilityLabel={label} contentContainerStyle={{ gap: 8 }}>{children}</ScrollView>;
  return <View accessibilityRole="radiogroup" accessibilityLabel={label} style={styles.wrap}>{children}</View>;
}

export function Badge({ children, tone = 'gold' }: { children: ReactNode; tone?: 'gold' | 'ok' | 'error' | 'muted' }) {
  const fond = { gold: colors.goldSoft, ok: colors.okSoft, error: colors.errorSoft, muted: colors.surface3 }[tone];
  const texte = { gold: colors.goldLight, ok: colors.ok, error: colors.error, muted: colors.muted }[tone];
  return <View style={[styles.pill, { backgroundColor: fond }]}><Text style={[styles.pillText, { color: texte }]} maxFontSizeMultiplier={1.4}>{children}</Text></View>;
}

/** Interrupteur : toute la ligne est la cible, le texte visible est le nom lu. */
export function Bascule({ label, name, value, onChange }: { label: string; name?: string; value: boolean; onChange: (v: boolean) => void }) {
  return <Pressable accessibilityRole="switch" accessibilityLabel={name ?? label} aria-checked={value} onPress={() => { haptic.select(); onChange(!value); }} style={styles.bascule}>
    <View style={[styles.piste, value && styles.pisteOn]}><View style={[styles.curseur, value && styles.curseurOn]} /></View>
    <T color={colors.text} style={{ flex: 1 }}>{label}</T>
  </Pressable>;
}

type FieldProps = Omit<ComponentProps<typeof TextInput>, 'style'> & {
  label: string; error?: string; hint?: string; secret?: boolean; multiline?: boolean; action?: { label: string; onPress: () => void; disabled?: boolean };
};
export function Field({ label, error, hint, secret, multiline, action, ...rest }: FieldProps) {
  const [shown, setShown] = useState(false);
  const [focus, setFocus] = useState(false);
  const boite = useRef<View>(null);
  const suivre = useContext(ChampActif);
  return <View ref={boite} collapsable={false} style={{ gap: 6 }}>
    <T v="small" color={colors.muted} style={{ fontFamily: fonts.semibold }}>{label}</T>
    <View style={[styles.field, focus && styles.fieldFocus, !!error && styles.fieldError]}>
      <TextInput accessibilityLabel={label} placeholderTextColor={colors.mauve} selectionColor={colors.gold}
        secureTextEntry={secret && !shown} multiline={multiline} textAlignVertical={multiline ? 'top' : 'center'}
        onFocus={() => { setFocus(true); suivre(boite.current); }} onBlur={() => { setFocus(false); suivre(null); }} maxFontSizeMultiplier={1.6}
        style={[styles.input, multiline && { minHeight: 96, paddingTop: 12 }]} {...rest} />
      {secret ? <Pressable accessibilityRole="button" accessibilityLabel={shown ? 'Masquer le mot de passe' : 'Afficher le mot de passe'} 
        onPress={() => setShown(s => !s)} style={styles.minTouch}><Icon name={shown ? 'eyeoff' : 'eye'} size={18} color={colors.mauve} /></Pressable> : null}
      {action ? <Pressable accessibilityRole="button" accessibilityLabel={action.label} aria-disabled={!!action.disabled} disabled={action.disabled} onPress={action.onPress}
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
  // Sans libellé, le visuel de remplacement est décoratif, comme la photo qu'il remplace : une image annoncée a un nom.
  if (!uri || failed) return <View style={[styles.photoEmpty, style]} accessible={!!label} accessibilityRole={label ? 'image' : undefined} accessibilityLabel={label}><Image source={require('../../assets/brand.png')} style={{ width: '40%', height: '40%', opacity: 0.5 }} resizeMode="contain" /></View>;
  return <Image source={{ uri }} accessibilityLabel={label} accessible={!!label} style={[{ backgroundColor: colors.surface2 }, style as never]} resizeMode="cover" onError={() => setFailed(true)} />;
}

export function Spinner() { return <View style={{ padding: 32, alignItems: 'center' }}><ActivityIndicator color={colors.gold} /></View>; }

export function Divider() { return <View style={{ height: 1, backgroundColor: colors.border }} />; }

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.nocturne },
  zone: { flex: 1 },
  offline: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, backgroundColor: colors.gold, paddingHorizontal: 14, paddingVertical: 8 },
  offlineText: { color: colors.onGold, fontFamily: fonts.bold, fontSize: tailles.s, flexShrink: 1 },
  footer: { borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surfaceLow, paddingTop: 12 },
  sectionHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  iconeTexte: { flexDirection: 'row', gap: 6, paddingHorizontal: 12, borderRadius: rayons.pilule, borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.imperial },
  carteCochee: { borderColor: colors.gold },
  inactive: { opacity: 0.55 },
  minTouch: { minHeight: CIBLE, minWidth: CIBLE, alignItems: 'center', justifyContent: 'center' },
  card: { backgroundColor: colors.card, borderRadius: rayons.l, borderWidth: 1, borderColor: colors.border, padding: 16, gap: 8 },
  pressed: { opacity: 0.85, transform: [{ scale: APPUI }] },
  group: { backgroundColor: colors.card, borderRadius: rayons.l, borderWidth: 1, borderColor: colors.border, overflow: 'hidden' },
  row: { minHeight: 56, flexDirection: 'row', alignItems: 'center', gap: 12, paddingHorizontal: 16, paddingVertical: 12 },
  rowBorder: { borderBottomWidth: 1, borderBottomColor: colors.border },
  rowIcon: { width: 36, height: 36, borderRadius: 18, backgroundColor: colors.imperial, alignItems: 'center', justifyContent: 'center' },
  badge: { minWidth: 24, minHeight: 24, borderRadius: 12, backgroundColor: colors.gold, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 6 },
  badgeText: { color: colors.onGold, fontFamily: fonts.bold, fontSize: tailles.xs },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { minHeight: CIBLE, flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 16, borderRadius: rayons.xl, borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.imperial },
  chipOn: { backgroundColor: colors.gold, borderColor: colors.goldLight },
  chipText: { color: colors.text, fontFamily: fonts.semibold, fontSize: tailles.s, flexShrink: 1 },
  pill: { alignSelf: 'flex-start', borderRadius: rayons.m, paddingHorizontal: 10, paddingVertical: 4 },
  pillText: { fontFamily: fonts.bold, fontSize: tailles.xs, letterSpacing: 0.2 },
  bascule: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 48 },
  piste: { width: 50, height: 30, borderRadius: 15, borderWidth: 1, borderColor: colors.fieldEdge, backgroundColor: colors.surface3, padding: 3, justifyContent: 'center' },
  pisteOn: { backgroundColor: colors.gold, borderColor: colors.goldLight },
  curseur: { width: 22, height: 22, borderRadius: 11, backgroundColor: colors.muted },
  curseurOn: { alignSelf: 'flex-end', backgroundColor: colors.onGold },
  field: { minHeight: 52, flexDirection: 'row', alignItems: 'center', borderWidth: 1, borderColor: colors.fieldEdge, borderRadius: rayons.m, backgroundColor: colors.surface, paddingHorizontal: 14 },
  fieldFocus: { borderColor: colors.goldLight },
  fieldError: { borderColor: colors.error },
  input: { flex: 1, minWidth: 0, outlineWidth: 0, minHeight: 50, color: colors.text, fontFamily: fonts.body, fontSize: tailles.m },
  photoEmpty: { backgroundColor: colors.surface2, alignItems: 'center', justifyContent: 'center' },
});
export { styles as kitStyles };
