// Barre d'onglets NÉVARYS : cinq entrées, capsule sombre à liseré or, onglet actif en champagne (comme la barre de BEAUTY).
// Elle s'efface quand le clavier est ouvert et reste au-dessus de la zone sûre.
import type { BottomTabBarProps } from '@react-navigation/bottom-tabs';
import { useEffect, useState } from 'react';
import { Keyboard, Platform, Pressable, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { haptic } from '../haptics';
import { nomLu, ONGLETS } from '../navigation/onglets';
import { useCart } from '../state/cart';
import { Champagne, colors, fonts, Icon, rayons, tailles } from '../theme';

export function BarreOnglets({ state, navigation }: BottomTabBarProps) {
  const { count } = useCart();
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const [clavier, setClavier] = useState(false);
  useEffect(() => {
    if (Platform.OS === 'ios') return; // sur iOS le clavier recouvre la barre sans déplacer l'écran
    const o = Keyboard.addListener('keyboardDidShow', () => setClavier(true));
    const f = Keyboard.addListener('keyboardDidHide', () => setClavier(false));
    return () => { o.remove(); f.remove(); };
  }, []);
  if (clavier) return null;
  return <View style={[styles.zone, { paddingBottom: Math.max(insets.bottom, 8), paddingLeft: insets.left + 8, paddingRight: insets.right + 8 }]}>
    <View style={styles.barre} accessibilityRole="tablist" accessibilityLabel="Navigation principale">
      {ONGLETS.map((o, i) => {
        const actif = state.index === i;
        const teinte = actif ? colors.onGold : colors.muted;
        const route = state.routes[i];
        return <Pressable key={o.nom} accessibilityRole="tab" accessibilityLabel={nomLu(o, count)} aria-selected={actif} style={({ pressed }) => [styles.onglet, pressed && { opacity: 0.8 }]}
          onPress={() => {
            haptic.select();
            const e = navigation.emit({ type: 'tabPress', target: route.key, canPreventDefault: true });
            if (!actif && !e.defaultPrevented) navigation.navigate(route.name, route.params);
          }}
          onLongPress={() => navigation.emit({ type: 'tabLongPress', target: route.key })}>
          {actif ? <View style={styles.actif}><Champagne /></View> : null}
          <View><Icon name={o.icone} color={teinte} size={24} />
            {o.nom === 'Cart' && count > 0 ? <View style={[styles.pastille, actif && styles.pastilleActive]}><Text style={[styles.nombre, actif && { color: colors.goldLight }]} maxFontSizeMultiplier={1.2}>{count > 99 ? '99+' : count}</Text></View> : null}</View>
          <Text style={[styles.libelle, { color: teinte }]} numberOfLines={1} maxFontSizeMultiplier={width < 360 ? 1.05 : 1.25}>{o.libelle}</Text>
        </Pressable>;
      })}
    </View>
  </View>;
}

const styles = StyleSheet.create({
  zone: { backgroundColor: colors.nocturne, paddingTop: 6 },
  barre: { flexDirection: 'row', width: '100%', maxWidth: 560, alignSelf: 'center', padding: 4, borderRadius: rayons.xl, borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.card },
  onglet: { flexGrow: 1, flexShrink: 1, minWidth: 44, minHeight: 58, alignItems: 'center', justifyContent: 'center', gap: 3, paddingHorizontal: 5, borderRadius: rayons.xl - 4, overflow: 'hidden' },
  actif: { ...StyleSheet.absoluteFill },
  libelle: { fontFamily: fonts.semibold, fontSize: tailles.xs, letterSpacing: -0.1 },
  pastille: { position: 'absolute', top: -5, left: 14, minWidth: 18, height: 18, paddingHorizontal: 4, borderRadius: 9, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.gold },
  pastilleActive: { backgroundColor: colors.onGold },
  nombre: { fontFamily: fonts.bold, fontSize: tailles.xs, lineHeight: 16, color: colors.onGold },
});
