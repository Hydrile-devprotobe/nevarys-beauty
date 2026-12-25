import { useEffect, useId, useRef, useState, useSyncExternalStore, type ReactNode } from 'react';
import { AccessibilityInfo, ActivityIndicator, Animated, Easing, Pressable, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import Svg, { Defs, LinearGradient, Path, RadialGradient, Rect, Stop } from 'react-native-svg';

import { couleursAdouci, couleursImperial, jetonsDesign as d, jetonsMouvement as m } from './jetons';
import { niveauEffectif, reglageMouvement } from './mouvement';

// Charte Imperial Nocturne : valeurs générées depuis jetons/*.json, la source partagée avec le web (E02-D).
// Thème cible « Imperial adouci » (C03, P2-03) : choisi à la construction seulement ; sans la variable, rien ne change.
export const themeAdouci = process.env.EXPO_PUBLIC_THEME_CIBLE === '1';
export const colors: Record<keyof typeof couleursImperial, string> = themeAdouci ? couleursAdouci : couleursImperial;

// Polices OFL embarquées (@expo-google-fonts, fichiers TTF) : une famille par graisse, sans fontWeight,
// pour un rendu identique sur Android. Si le chargement échoue, le système retombe sur sa police par défaut.
export const fontFiles = {
  Manrope_400Regular: require('@expo-google-fonts/manrope/400Regular/Manrope_400Regular.ttf'),
  Manrope_600SemiBold: require('@expo-google-fonts/manrope/600SemiBold/Manrope_600SemiBold.ttf'),
  Manrope_700Bold: require('@expo-google-fonts/manrope/700Bold/Manrope_700Bold.ttf'),
  Manrope_800ExtraBold: require('@expo-google-fonts/manrope/800ExtraBold/Manrope_800ExtraBold.ttf'),
  PlayfairDisplay_600SemiBold: require('@expo-google-fonts/playfair-display/600SemiBold/PlayfairDisplay_600SemiBold.ttf'),
  PlayfairDisplay_700Bold: require('@expo-google-fonts/playfair-display/700Bold/PlayfairDisplay_700Bold.ttf'),
  PlayfairDisplay_500Medium_Italic: require('@expo-google-fonts/playfair-display/500Medium_Italic/PlayfairDisplay_500Medium_Italic.ttf'),
};
export const fonts = {
  body: 'Manrope_400Regular', semibold: 'Manrope_600SemiBold', bold: 'Manrope_700Bold', extrabold: 'Manrope_800ExtraBold',
  title: 'PlayfairDisplay_600SemiBold', titleBold: 'PlayfairDisplay_700Bold', titleItalic: 'PlayfairDisplay_500Medium_Italic',
};

// Échelle typographique, rayons et cible tactile : les jetons communs. Aucune taille n'est écrite dans un écran.
export const tailles = {
  xs: d['font-size-xs'], s: d['font-size-s'], m: d['font-size-m'], l: d['font-size-l'], xl: d['font-size-xl'], xxl: d['font-size-2xl'], xxxl: d['font-size-3xl'],
};
export const rayons = { s: d['radius-s'], m: d['radius-m'], l: d['radius-l'], xl: d['radius-xl'], pilule: d['radius-pill'] };
export const CIBLE = m['target-comfortable'];
/** Réduction à l'appui : le même retour partout. */
export const APPUI = m['motion-scale-press'];

// Durées de la charte (ms), générées depuis jetons/motion.json : les dix durées de E01-E.
export const motion = {
  feedback: m['dur-instant'], hover: m['dur-hover'], micro: m['dur-micro'], menu: m['dur-menu'], modal: m['dur-modal'],
  drawer: m['dur-drawer'], nav: m['dur-nav'], chart: m['dur-chart'], editorial: m['dur-editorial'], cinematic: m['dur-cinematic'],
};

/** Courbes de la charte (jetons/motion.json), les mêmes que sur le web. */
export const courbes = {
  enter: Easing.bezier(...m['easing-enter']), exit: Easing.bezier(...m['easing-exit']), standard: Easing.bezier(...m['easing-standard']),
};

// Dernière valeur connue du réglage : un écran ouvert ensuite ne joue pas une première animation avant de l'apprendre.
let reglageConnu = false;

/** Réglage système « Réduire les animations » (iOS / Android), suivi en direct. */
function useSystemeReduit() {
  const [reduce, setReduce] = useState(reglageConnu);
  useEffect(() => {
    let actif = true;
    const noter = (v: boolean) => { reglageConnu = v; if (actif) setReduce(v); };
    void AccessibilityInfo.isReduceMotionEnabled().then(noter).catch(() => undefined);
    const abonnement = AccessibilityInfo.addEventListener('reduceMotionChanged', noter);
    return () => { actif = false; abonnement.remove(); };
  }, []);
  return reduce;
}

/** Choix fait dans Réglages > Mouvement, suivi en direct. */
export const useChoixMouvement = () => useSyncExternalStore(reglageMouvement.suivre, reglageMouvement.lire, reglageMouvement.lire);

/** Niveau appliqué ici : `boutique` autorise « immersif » (accueil, fiche) ; partout ailleurs, « standard » au plus. */
export function useNiveau(boutique = false) {
  return niveauEffectif(useChoixMouvement(), useSystemeReduit(), boutique);
}

/** Vrai au niveau « essentiel » : réglage du téléphone ou choix de la personne. */
export const useReduceMotion = () => useNiveau() === 'essentiel';

/** Entrée en scène d'une photo de la boutique : un seul mouvement, au niveau « immersif » seulement. */
export function Scene({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const immersif = useNiveau(true) === 'immersif';
  const progress = useRef(new Animated.Value(immersif ? 0 : 1)).current;
  useEffect(() => {
    if (!immersif) { progress.setValue(1); return; }
    const animation = Animated.timing(progress, { toValue: 1, duration: motion.cinematic, easing: courbes.enter, useNativeDriver: true });
    animation.start();
    return () => animation.stop();
  }, [immersif, progress]);
  const scale = progress.interpolate({ inputRange: [0, 1], outputRange: [1.08, 1] });
  return <Animated.View style={[style, { transform: [{ scale }] }]}>{children}</Animated.View>;
}

/** Entrée en fondu + léger glissement (ease-out). Aucune entrée si le système demande moins d'animations. */
export function Appear({ children, delay = 0, duration = motion.nav, style }: { children: ReactNode; delay?: number; duration?: number; style?: StyleProp<ViewStyle> }) {
  const reduce = useReduceMotion();
  const progress = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    if (reduce) { progress.setValue(1); return; }
    const animation = Animated.timing(progress, { toValue: 1, duration, delay, easing: courbes.enter, useNativeDriver: true });
    animation.start();
    return () => animation.stop();
  }, [reduce, progress, duration, delay]);
  const translateY = progress.interpolate({ inputRange: [0, 1], outputRange: [10, 0] });
  return <Animated.View style={[style, { opacity: progress, transform: [{ translateY }] }]}>{children}</Animated.View>;
}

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
  shield: 'M12 3 4 6v6c0 4.5 3.4 8.3 8 9 4.6-.7 8-4.5 8-9V6l-8-3Zm-3.5 9 2.5 2.5 4.5-5',
  heart: 'M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 0 0 0-7.8Z',
  user: 'M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z',
  star: 'm12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1L12 2Z',
  gift: 'M20 12v10H4V12M2 7h20v5H2zM12 22V7M12 7H7.5a2.5 2.5 0 1 1 0-5C11 2 12 7 12 7Zm0 0h4.5a2.5 2.5 0 1 0 0-5C13 2 12 7 12 7Z',
  truck: 'M1 3h15v13H1zM16 8h4l3 3v5h-7zM5.5 21a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5ZM18.5 21a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z',
  bell: 'M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0',
  message: 'M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2Z',
  sliders: 'M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6',
  close: 'M18 6 6 18M6 6l12 12',
  filter: 'M22 3H2l8 9.5V19l4 2v-8.5L22 3Z',
  share: 'M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M16 6l-4-4-4 4M12 2v13',
  chevron: 'm9 18 6-6-6-6',
  lock: 'M5 11h14v10H5zM8 11V7a4 4 0 1 1 8 0v4',
  crown: 'M2 8l5 4 5-8 5 8 5-4-2 12H4L2 8Z',
  tag: 'M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L2 12V2h10l8.6 8.6a2 2 0 0 1 0 2.8ZM7 7h.01',
  package: 'M21 8 12 3 3 8v8l9 5 9-5V8ZM3.3 7.5 12 12.5l8.7-5M12 22V12.5',
  wifioff: 'M2 2l20 20M8.5 16.4a5 5 0 0 1 7 0M5 12.9a10 10 0 0 1 5.2-2.7M2 8.8a15 15 0 0 1 4.2-2.6M19 12.9a10 10 0 0 0-2.9-1.9M22 8.8a15 15 0 0 0-8.9-4.6M12 20h.01',
  clock: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM12 6v6l4 2',
  info: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM12 16v-4M12 8h.01',
  logout: 'M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9',
  edit: 'M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z',
  trash: 'M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M19 6l-1 14H6L5 6',
  pin: 'M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0ZM12 13a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z',
  refresh: 'M23 4v6h-6M1 20v-6h6M3.5 9a9 9 0 0 1 14.8-3.4L23 10M1 14l4.7 4.4A9 9 0 0 0 20.5 15',
  download: 'M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3',
  eye: 'M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8ZM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z',
  eyeoff: 'M17.9 17.9A10.9 10.9 0 0 1 12 20C5 20 1 12 1 12a18.5 18.5 0 0 1 5.1-5.9M9.9 4.2A9.1 9.1 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.2 3.2M14.1 14.1a3 3 0 1 1-4.2-4.2M1 1l22 22',
  help: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01',
  // Signes de la maison, repris du sprite de BEAUTY (storefront/templates/nb/symboles.html).
  lotus: 'M24 4c4 5 5 11 0 18-5-7-4-13 0-18zM11 10c5 1 9 5 11 12-6 0-10-4-11-12zM37 10c-5 1-9 5-11 12 6 0 10-4 11-12zM4 16c5 0 10 3 13 8-6 2-11 0-13-8zM44 16c-5 0-10 3-13 8 6 2 11 0 13-8zM14 28c4 2 8 2 10 0 2 2 6 2 10 0',
  etincelle: 'M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z',
  bulle: 'M4 5h16v11H11l-4.5 4v-4H4zM8 9h8M8 12h5',
};
const cadres: Partial<Record<keyof typeof paths, string>> = { lotus: '0 0 48 34' };
export type SymbolName = keyof typeof paths;

export function Icon({ name, color = colors.text, size = 22, filled = false }: { name: SymbolName; color?: string; size?: number; filled?: boolean }) {
  const cadre = cadres[name];
  return <Svg width={size} height={size} viewBox={cadre ?? '0 0 24 24'} accessible={false}>
    <Path d={paths[name]} fill={filled ? color : 'none'} stroke={color} strokeWidth={cadre ? 2.2 : 1.55} strokeLinecap="round" strokeLinejoin="round" />
  </Svg>;
}

/** Dégradé champagne : l'or des maquettes, réservé à l'action principale et à l'onglet actif. */
export function Champagne() {
  const id = `or${useId().replace(/\W/g, '')}`;
  return <Svg style={StyleSheet.absoluteFill} width="100%" height="100%" pointerEvents="none" accessible={false}>
    <Defs><LinearGradient id={id} x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor={colors.champagneHaut} /><Stop offset="1" stopColor={colors.champagneBas} /></LinearGradient></Defs>
    <Rect width="100%" height="100%" fill={`url(#${id})`} />
  </Svg>;
}

/** Voile de lecture au pied d'une photo : il naît en fondu, sans bord visible ; le texte commence là où il est assez dense. */
export function Voile() {
  const id = `voile${useId().replace(/\W/g, '')}`;
  return <Svg style={StyleSheet.absoluteFill} width="100%" height="100%" pointerEvents="none" accessible={false}>
    <Defs><LinearGradient id={id} x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor={colors.nocturne} stopOpacity={0} /><Stop offset="0.3" stopColor={colors.nocturne} stopOpacity={0.74} /><Stop offset="1" stopColor={colors.nocturne} stopOpacity={0.9} /></LinearGradient></Defs>
    <Rect width="100%" height="100%" fill={`url(#${id})`} />
  </Svg>;
}

/** Lueur prune en haut des écrans, comme sur BEAUTY : un seul dessin fixe, sans animation. Sous une barre de titre, elle naît en fondu (`fondu`). */
export function Lueur({ fondu = false }: { fondu?: boolean }) {
  const id = `lueur${useId().replace(/\W/g, '')}`;
  return <Svg style={styles.lueur} width="100%" height={LUEUR} pointerEvents="none" accessible={false}>
    <Defs><RadialGradient id={id} cx="0.8" cy="0" rx="0.9" ry="1" fx="0.8" fy="0"><Stop offset="0" stopColor={colors.plum} stopOpacity={0.85} /><Stop offset="1" stopColor={colors.plum} stopOpacity={0} /></RadialGradient>
      <LinearGradient id={`${id}f`} x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor={colors.nocturne} stopOpacity={1} /><Stop offset="0.4" stopColor={colors.nocturne} stopOpacity={0} /></LinearGradient></Defs>
    <Rect width="100%" height="100%" fill={`url(#${id})`} />
    {fondu ? <Rect width="100%" height="100%" fill={`url(#${id}f)`} /> : null}
  </Svg>;
}
const LUEUR = 320;

/** Bouton : champagne (action principale, texte prune) ou discret (contour or) ; retour immédiat à l'appui. */
export function Action({ children, onPress, quiet = false, busy = false, disabled = false, icon, label }: {
  children: ReactNode; onPress: () => void; quiet?: boolean; busy?: boolean; disabled?: boolean; icon?: SymbolName; label?: string;
}) {
  const plein = !quiet && !disabled;
  const foreground = disabled && !quiet ? colors.mauve : quiet ? colors.gold : colors.onGold;
  return <Pressable accessibilityRole="button" accessibilityLabel={label} aria-busy={busy} aria-disabled={disabled || busy}
    disabled={disabled || busy} onPress={onPress}
    style={({ pressed }) => [styles.action, quiet && styles.quiet, disabled && styles.disabled, pressed && styles.pressed]}>
    {plein ? <Champagne /> : null}
    {busy ? <ActivityIndicator color={foreground} /> : <>
      {icon ? <View><Icon name={icon} size={18} color={foreground} /></View> : null}
      <Text style={[styles.actionLabel, { color: foreground }]}>{children}</Text></>}
  </Pressable>;
}

const styles = StyleSheet.create({
  lueur: { position: 'absolute', top: 0, left: 0, right: 0 },
  action: { minHeight: 50, borderRadius: rayons.xl, overflow: 'hidden', flexDirection: 'row', gap: 8, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.gold, paddingHorizontal: 20, paddingVertical: 10, borderWidth: 1, borderColor: colors.goldEdge },
  quiet: { backgroundColor: colors.imperial, borderColor: colors.borderStrong },
  disabled: { backgroundColor: colors.surface3, borderColor: colors.surface3 },
  pressed: { transform: [{ scale: APPUI }], opacity: 0.9 },
  actionLabel: { flexShrink: 1, textAlign: 'center', fontFamily: fonts.bold, fontSize: tailles.m, letterSpacing: 0.2 },
});
