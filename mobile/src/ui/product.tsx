// Composants produit : carte, grille adaptative, prix (promo barré), favori, sélecteur de quantité.
import { Pressable, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import { fcfa } from '../format';
import { haptic } from '../haptics';
import { useRequireAuth } from '../navigation/auth';
import { useFavorites } from '../state/favorites';
import { APPUI, CIBLE, colors, fonts, Icon, rayons, tailles, Voile } from '../theme';
import type { CollectionCard, ProductCard } from '../types';
import { Badge, Photo, Stars, T, useLayout } from './kit';

export function Price({ amount, promo, size = 'm' }: { amount: number | null; promo?: number | null; size?: 'm' | 'l' }) {
  const big = size === 'l';
  if (amount === null) return <T v="small">Prix à venir</T>;
  if (promo !== null && promo !== undefined && promo < amount) {
    return <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' }} accessible accessibilityLabel={`${fcfa(promo)}, au lieu de ${fcfa(amount)}`}>
      <Text style={[styles.price, big && styles.priceBig]}>{fcfa(promo)}</Text>
      <Text style={styles.struck}>{fcfa(amount)}</Text>
    </View>;
  }
  return <Text style={[styles.price, big && styles.priceBig]}>{fcfa(amount)}</Text>;
}

export function FavoriteButton({ slug, name, size = 22 }: { slug: string; name: string; size?: number }) {
  const favorites = useFavorites();
  const requireAuth = useRequireAuth();
  const on = favorites.has(slug);
  return <Pressable accessibilityRole="button" accessibilityLabel={on ? `Retirer ${name} des favoris` : `Ajouter ${name} aux favoris`}
    onPress={() => {
      if (!requireAuth({ name: 'Product', params: { slug } }, 'Connectez-vous pour enregistrer vos favoris.')) return;
      haptic.tap();
      void favorites.toggle(slug);
    }} style={styles.fav}>
    <Icon name="heart" size={size} color={on ? colors.magenta : colors.text} filled={on} />
  </Pressable>;
}

/** Carte produit : la fiche et le favori sont deux boutons voisins, jamais l'un dans l'autre. */
export function ProductTile({ p, onPress, width }: { p: ProductCard; onPress: () => void; width: number }) {
  const promo = p.promoPrice !== null && p.priceFrom !== null && p.promoPrice < p.priceFrom;
  const nom = [`Voir ${p.name}`, p.priceFrom !== null ? fcfa(promo ? p.promoPrice as number : p.priceFrom) : 'prix à venir', p.available ? '' : 'indisponible'].filter(Boolean).join(', ');
  return <View style={[styles.tile, { width }]}>
    <Pressable accessibilityRole="button" accessibilityLabel={nom} onPress={() => { haptic.select(); onPress(); }}
      style={({ pressed }) => [{ flexGrow: 1 }, pressed && { opacity: 0.88, transform: [{ scale: APPUI }] }]}>
      <Photo uri={p.imageUrl} style={{ width: '100%', aspectRatio: 1 }} />
      <View style={styles.tags}>
        {promo ? <Badge tone="gold">Promo</Badge> : null}
        {!p.available ? <Badge tone="muted">Indisponible</Badge> : null}
        {p.demo ? <Badge tone="muted">Démonstration</Badge> : null}
      </View>
      <View style={{ padding: 12, gap: 4, flexGrow: 1 }}>
        <T v="label">{p.brand ?? p.category}</T>
        <T v="h3" numberOfLines={2}>{p.name}</T>
        <Stars value={p.rating} count={p.reviewCount || undefined} size={12} />
        <View style={{ marginTop: 'auto', paddingTop: 2 }}><Price amount={p.priceFrom} promo={p.promoPrice} /></View>
      </View>
    </Pressable>
    <View style={styles.favOverlay}><FavoriteButton slug={p.slug} name={p.name} size={20} /></View>
  </View>;
}

/** Collection : image pleine largeur, nom en italique sur voile sombre, comme sur la page Univers de BEAUTY. */
export function CollectionCardLarge({ c, onPress, style }: { c: CollectionCard; onPress: () => void; style?: StyleProp<ViewStyle> }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={['Collection ' + c.name, c.tagline].filter(Boolean).join(', ')} onPress={() => { haptic.select(); onPress(); }}
    style={({ pressed }) => [styles.collection, style, pressed && { opacity: 0.88, transform: [{ scale: APPUI }] }]}>
    <Photo uri={c.imageUrl} style={StyleSheet.absoluteFill} />
    <View style={styles.collectionTexte}><Voile /><T v="label">Collection</T><T v="h1">{c.name}</T>{c.tagline ? <T v="small" color={colors.text} numberOfLines={2}>{c.tagline}</T> : null}</View>
  </Pressable>;
}

/** Grille adaptative : 2 colonnes sur smartphone, davantage sur tablette, 1 colonne si le texte système est très agrandi. */
export function ProductGrid({ items, onOpen }: { items: ProductCard[]; onOpen: (p: ProductCard) => void }) {
  const mise = useLayout();
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: mise.ecart }}>
    {items.map(p => <ProductTile key={p.slug} p={p} width={mise.carte} onPress={() => onOpen(p)} />)}
  </View>;
}

/** Quantité : deux boutons nommés et la valeur annoncée à chaque changement. */
export function Stepper({ value, onChange, min = 0, max = 10, label }: { value: number; onChange: (n: number) => void; min?: number; max?: number; label: string }) {
  const bouton = (icone: 'plus' | 'minus', delta: number, off: boolean) => (
    <Pressable accessibilityRole="button" accessibilityLabel={`${delta > 0 ? 'Augmenter' : 'Diminuer'} la quantité de ${label}`} aria-disabled={off} disabled={off}
      onPress={() => { haptic.select(); onChange(value + delta); }} style={[styles.step, off && { opacity: 0.45 }]}>
      <Icon name={icone} size={18} color={colors.gold} />
    </Pressable>);
  return <View style={styles.stepper}>
    {bouton('minus', -1, value <= min)}
    <Text style={styles.stepValue} accessibilityLiveRegion="polite" accessibilityLabel={`Quantité : ${value}`} maxFontSizeMultiplier={1.6}>{value}</Text>
    {bouton('plus', 1, value >= max)}
  </View>;
}

const styles = StyleSheet.create({
  price: { fontFamily: fonts.bold, fontSize: tailles.m, color: colors.goldLight },
  priceBig: { fontSize: tailles.xl },
  struck: { fontFamily: fonts.body, fontSize: tailles.s, color: colors.mauve, textDecorationLine: 'line-through' },
  fav: { width: CIBLE, height: CIBLE, alignItems: 'center', justifyContent: 'center' },
  favOverlay: { position: 'absolute', top: 4, right: 4, backgroundColor: colors.veil, borderRadius: CIBLE / 2 },
  tags: { position: 'absolute', left: 8, top: 8, gap: 4 },
  tile: { backgroundColor: colors.card, borderRadius: rayons.l, borderWidth: 1, borderColor: colors.border, overflow: 'hidden' },
  collection: { minHeight: 180, borderRadius: rayons.l, borderWidth: 1, borderColor: colors.borderStrong, overflow: 'hidden', justifyContent: 'flex-end', backgroundColor: colors.card },
  collectionTexte: { padding: 16, paddingTop: 48, gap: 2 },
  stepper: { flexDirection: 'row', alignItems: 'center', borderWidth: 1, borderColor: colors.fieldEdge, borderRadius: rayons.xl, backgroundColor: colors.imperial },
  step: { width: 48, height: 48, alignItems: 'center', justifyContent: 'center' },
  stepValue: { minWidth: 28, textAlign: 'center', color: colors.text, fontFamily: fonts.bold, fontSize: tailles.m },
});
