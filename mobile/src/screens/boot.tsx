// Écrans hors navigation : lancement, présentation (première ouverture), boutique non reliée, mise à jour requise.
import { useEffect, useRef, useState } from 'react';
import { Animated, Image, Linking, Pressable, ScrollView, StyleSheet, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { haptic } from '../haptics';
import { Action, colors, courbes, Icon, motion, useReduceMotion, type SymbolName } from '../theme';
import { T, useLayout } from '../ui/kit';

/** Écran de lancement : marque, devise, fondu doux (statique si l'animation est réduite). */
export function Launch({ message }: { message?: string }) {
  const reduce = useReduceMotion();
  const o = useRef(new Animated.Value(reduce ? 1 : 0)).current;
  useEffect(() => {
    if (reduce) { o.setValue(1); return; }
    Animated.timing(o, { toValue: 1, duration: motion.editorial, easing: courbes.enter, useNativeDriver: true }).start();
  }, [o, reduce]);
  return <View style={styles.center} accessibilityLabel="NÉVARYS BEAUTY, chargement" accessibilityLiveRegion="polite">
    <Animated.View style={{ alignItems: 'center', gap: 16, opacity: o, transform: [{ scale: o.interpolate({ inputRange: [0, 1], outputRange: [0.94, 1] }) }] }}>
      <Image source={require('../../assets/brand.png')} style={{ width: 120, height: 120 }} resizeMode="contain" accessible={false} />
      <T v="display" style={{ textAlign: 'center' }}>NÉVARYS</T><T v="label">Beauty</T>
      {message ? <T v="small" style={{ textAlign: 'center' }}>{message}</T> : null}
    </Animated.View>
  </View>;
}

const SLIDES: { icon: SymbolName; title: string; text: string }[] = [
  { icon: 'catalog', title: 'La beauté, sélectionnée pour vous', text: 'Parfums, brumes, coffrets et Box : une sélection exigeante, livrée à Douala et Yaoundé.' },
  { icon: 'shield', title: 'Payez en Mobile Money, en confiance', text: 'MTN MoMo ou Orange Money. Vous validez sur votre téléphone : NÉVARYS ne vous demande jamais votre code secret.' },
  { icon: 'crown', title: 'NÉVARYS PRIVILÈGE', text: 'Cumulez des points, montez de niveau, parrainez vos proches et offrez des cartes cadeaux.' },
  { icon: 'truck', title: 'Suivez chaque étape', text: 'Commandes, livraisons, retours et messages : tout est dans votre poche, même avec une connexion lente.' },
];

export function Onboarding({ onDone }: { onDone: () => void }) {
  const f = useWindowDimensions();
  const mise = useLayout();
  const insets = useSafeAreaInsets();
  const reduce = useReduceMotion();
  const [index, setIndex] = useState(0);
  const [hauteur, setHauteur] = useState(0);
  const ref = useRef<ScrollView>(null);
  const largeur = Math.min(f.width, mise.coquille);
  const aller = (i: number) => { setIndex(i); ref.current?.scrollTo({ x: i * largeur, animated: !reduce }); haptic.select(); };
  const dernier = index === SLIDES.length - 1;
  return <View style={[styles.screen, { paddingTop: insets.top, paddingBottom: insets.bottom + 16 }]}>
    <View style={{ alignItems: 'flex-end', paddingHorizontal: 20, minHeight: 48, justifyContent: 'center' }}>
      {!dernier ? <Pressable accessibilityRole="button" onPress={onDone} style={{ minHeight: 44, minWidth: 44, alignItems: 'flex-end', justifyContent: 'center' }}><T v="small" color={colors.gold}>Passer</T></Pressable> : null}</View>
    <ScrollView ref={ref} horizontal pagingEnabled showsHorizontalScrollIndicator={false} style={{ flex: 1, alignSelf: 'center', width: largeur }} contentContainerStyle={{ flexGrow: 1 }} tabIndex={0} onLayout={e => setHauteur(e.nativeEvent.layout.height)}
      onMomentumScrollEnd={e => setIndex(Math.round(e.nativeEvent.contentOffset.x / largeur))}>
      {SLIDES.map((s, i) => <View key={i} style={{ width: largeur, minHeight: hauteur, paddingHorizontal: 32, alignItems: 'center', justifyContent: 'center', gap: 18 }} accessible accessibilityLabel={`${s.title}. ${s.text}. Page ${i + 1} sur ${SLIDES.length}`}>
        <View style={styles.badge}><Icon name={s.icon} size={44} color={colors.gold} /></View>
        <T v="h1" header style={{ textAlign: 'center' }}>{s.title}</T><T style={{ textAlign: 'center' }}>{s.text}</T></View>)}
    </ScrollView>
    <View style={{ alignItems: 'center', gap: 18, paddingHorizontal: 24, width: '100%', maxWidth: mise.coquille, alignSelf: 'center' }}>
      <View style={{ flexDirection: 'row', gap: 6 }}>{SLIDES.map((_, i) => <View key={i} style={{ width: i === index ? 20 : 7, height: 7, borderRadius: 4, backgroundColor: i === index ? colors.gold : colors.surface3 }} />)}</View>
      <View style={{ alignSelf: 'stretch' }}><Action onPress={() => dernier ? onDone() : aller(index + 1)}>{dernier ? 'Commencer' : 'Continuer'}</Action></View>
    </View>
  </View>;
}

export function NotConnected() {
  return <View style={styles.center}>
    <View style={styles.badge}><Icon name="wifioff" size={40} color={colors.gold} /></View>
    <T v="h1" header style={{ textAlign: 'center' }}>Boutique non reliée</T>
    <T style={{ textAlign: 'center' }}>Cette version de l’application n’est pas connectée à une boutique NÉVARYS (adresse de l’API absente). Aucune commande ni aucun compte ne peut être créé : installez la version officielle ou la version de recette.</T>
  </View>;
}

export function UpdateRequired({ latest, storeUrl }: { latest: string; storeUrl?: string }) {
  return <View style={styles.center}>
    <View style={styles.badge}><Icon name="download" size={40} color={colors.gold} /></View>
    <T v="h1" header style={{ textAlign: 'center' }}>Mise à jour nécessaire</T>
    <T style={{ textAlign: 'center' }}>Cette version de NÉVARYS n’est plus prise en charge. Installez la version {latest} pour continuer à commander en toute sécurité.</T>
    {storeUrl ? <View style={{ alignSelf: 'stretch' }}><Action onPress={() => void Linking.openURL(storeUrl)}>Mettre à jour</Action></View> : null}
  </View>;
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.nocturne },
  center: { flex: 1, backgroundColor: colors.nocturne, alignItems: 'center', justifyContent: 'center', padding: 32, gap: 16 },
  badge: { width: 96, height: 96, borderRadius: 48, backgroundColor: colors.imperial, borderWidth: 1, borderColor: colors.borderStrong, alignItems: 'center', justifyContent: 'center' },
});
