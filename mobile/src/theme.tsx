import { useEffect, useRef, useState, type ReactNode } from 'react';
import { AccessibilityInfo, ActivityIndicator, Animated, Easing, Pressable, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import Svg, { Path } from 'react-native-svg';

// Charte Imperial Nocturne (Stitch, V5) : mêmes valeurs que les jetons --nx-* du web (static/css/nevarys.css).
export const colors = {
  nocturne: '#120A18', surface: '#18101E', surfaceLow: '#130B19', card: '#1E1027', surface2: '#251C2B', surface3: '#302636',
  imperial: '#230D30', plum: '#430B38', gold: '#E6C477', goldLight: '#FFE1A0', onGold: '#230D30',
  text: '#FAF4FA', muted: '#D0C5B4', mauve: '#B89EB8', border: 'rgba(230,196,119,0.18)', borderStrong: 'rgba(230,196,119,0.38)',
  magenta: '#E500A4', mtn: '#FFCC00', orange: '#FF7900', ok: '#6FDC9C', error: '#FF8A8A',
};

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

// Durées de la charte (ms) : retour 100, micro 160, menus 220, modales 260, navigation 300, éditorial 600.
export const motion = { feedback: 100, micro: 160, menu: 220, modal: 260, nav: 300, editorial: 600 };

/** Réglage système « Réduire les animations » (iOS / Android), suivi en direct. */
export function useReduceMotion() {
  const [reduce, setReduce] = useState(false);
  useEffect(() => {
    let actif = true;
    void AccessibilityInfo.isReduceMotionEnabled().then(v => { if (actif) setReduce(v); }).catch(() => undefined);
    const abonnement = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduce);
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
    const animation = Animated.timing(progress, { toValue: 1, duration, delay, easing: Easing.out(Easing.cubic), useNativeDriver: true });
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
};
export type SymbolName = keyof typeof paths;

export function Icon({ name, color = colors.text, size = 22 }: { name: SymbolName; color?: string; size?: number }) {
  return <Svg width={size} height={size} viewBox="0 0 24 24" accessible={false}>
    <Path d={paths[name]} fill="none" stroke={color} strokeWidth={1.55} strokeLinecap="round" strokeLinejoin="round" />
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
