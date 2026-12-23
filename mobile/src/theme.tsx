import { useEffect, useRef, useState, type ReactNode } from 'react';
import { AccessibilityInfo, ActivityIndicator, Animated, Easing, Pressable, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import Svg, { Path } from 'react-native-svg';

import { couleursImperial, jetonsMouvement as m } from './jetons';

// Charte Imperial Nocturne : valeurs générées depuis jetons/*.json, la source partagée avec le web (E02-D).
export const colors: Record<keyof typeof couleursImperial, string> = couleursImperial;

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
/** @deprecated conservé pour compatibilité : titres en Playfair Display. */
export const serif = fonts.title;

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
export function useReduceMotion() {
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
};
export type SymbolName = keyof typeof paths;

export function Icon({ name, color = colors.text, size = 22, filled = false }: { name: SymbolName; color?: string; size?: number; filled?: boolean }) {
  return <Svg width={size} height={size} viewBox="0 0 24 24" accessible={false}>
    <Path d={paths[name]} fill={filled ? color : 'none'} stroke={color} strokeWidth={1.55} strokeLinecap="round" strokeLinejoin="round" />
  </Svg>;
}

/** Bouton : or (action principale, texte prune), discret (contour or) ; retour immédiat à l'appui. */
export function Action({ children, onPress, quiet = false, gold = false, busy = false, disabled = false }: {
  children: ReactNode; onPress: () => void; quiet?: boolean; gold?: boolean; busy?: boolean; disabled?: boolean;
}) {
  const foreground = quiet ? colors.gold : colors.onGold;
  void gold; // l'action principale est déjà or dans la charte
  return <Pressable accessibilityRole="button" accessibilityState={{ busy, disabled: disabled || busy }}
    disabled={disabled || busy} onPress={onPress}
    style={({ pressed }) => [styles.action, quiet && styles.quiet, disabled && styles.disabled, pressed && styles.pressed]}>
    {busy ? <ActivityIndicator color={foreground} /> : <Text style={[styles.actionLabel, { color: disabled && !quiet ? colors.mauve : foreground }]}>{children}</Text>}
  </Pressable>;
}

export function Notice({ children }: { children: ReactNode }) {
  return <View style={styles.notice}><Text accessibilityLiveRegion="polite" style={styles.noticeText}>{children}</Text></View>;
}

const styles = StyleSheet.create({
  action: { minHeight: 48, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.gold, paddingHorizontal: 18, paddingVertical: 10, borderWidth: 1, borderColor: 'rgba(255,225,160,0.5)' },
  quiet: { backgroundColor: colors.imperial, borderColor: colors.borderStrong },
  disabled: { backgroundColor: colors.surface3, borderColor: 'transparent' },
  pressed: { transform: [{ scale: 0.98 }], opacity: 0.9 },
  actionLabel: { textAlign: 'center', fontFamily: fonts.bold, fontSize: 15, letterSpacing: 0.2 },
  notice: { borderWidth: 1, borderColor: colors.border, borderRadius: 12, padding: 14, backgroundColor: colors.imperial },
  noticeText: { color: colors.muted, fontFamily: fonts.body, fontSize: 13, lineHeight: 19 },
});
