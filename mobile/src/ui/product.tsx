// Composants produit : carte, grille adaptative, prix (promo barré), favori, sélecteur de quantité.
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { fcfa } from '../format';
import { haptic } from '../haptics';
import { useRequireAuth } from '../navigation/auth';
import { useFavorites } from '../state/favorites';
import { colors, fonts, Icon } from '../theme';
import type { ProductCard } from '../types';
import { Badge, Photo, Stars, T, useLayout } from './kit';

export function Price({ amount, promo, size = 'm' }: { amount: number | null; promo?: number | null; size?: 'm' | 'l' }) {
  const big = size === 'l';
  if (amount === null) return <T v="small">Prix à venir</T>;
  if (promo !== null && promo !== undefined && promo < amount) {
    return <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' }} accessible accessibilityLabel={`${fcfa(promo)}, au lieu de ${fcfa(amount)}`}>
      <Text style={[styles.price, big && styles.priceBig]}>{fcfa(promo)}</Text>
      <Text style={[styles.struck, big && { fontSize: 14 }]}>{fcfa(amount)}</Text>
    </View>;
  }
  return <Text style={[styles.price, big && styles.priceBig]}>{fcfa(amount)}</Text>;
}

export function FavoriteButton({ slug, name, size = 22 }: { slug: string; name: string; size?: number }) {
  const favorites = useFavorites();
  const requireAuth = useRequireAuth();
  const on = favorites.has(slug);
  return <Pressable accessibilityRole="button" accessibilityState={{ selected: on }}
    accessibilityLabel={on ? `Retirer ${name} des favoris` : `Ajouter ${name} aux favoris`} hitSlop={8}
    onPress={() => {
      if (!requireAuth({ name: 'Product', params: { slug } }, 'Connectez-vous pour enregistrer vos favoris.')) return;
      haptic.tap();
      void favorites.toggle(slug);
    }} style={styles.fav}>
    <Icon name="heart" size={size} color={on ? colors.magenta : colors.text} filled={on} />
  </Pressable>;
}

export function ProductTile({ p, onPress, width }: { p: ProductCard; onPress: () => void; width: number }) {
  const promo = p.promoPrice !== null && p.priceFrom !== null && p.promoPrice < p.priceFrom;
  return <Pressable accessibilityRole="button" accessibilityLabel={`Voir ${p.name}`} onPress={() => { haptic.select(); onPress(); }}
    style={({ pressed }) => [styles.tile, { width }, pressed && { opacity: 0.88, transform: [{ scale: 0.985 }] }]}>
    <View>
      <Photo uri={p.imageUrl} style={{ width: '100%', aspectRatio: 1 }} />
      <View style={styles.favOverlay}><FavoriteButton slug={p.slug} name={p.name} size={20} /></View>
      <View style={styles.tags}>
        {promo ? <Badge tone="gold">Promo</Badge> : null}
        {!p.available ? <Badge tone="muted">Indisponible</Badge> : null}
        {p.demo ? <Badge tone="muted">Démonstration</Badge> : null}
      </View>
    </View>
    <View style={{ padding: 12, gap: 4 }}>
      <T v="label" numberOfLines={1}>{p.brand ?? p.category}</T>
      <T v="h3" numberOfLines={2}>{p.name}</T>
      <Stars value={p.rating} count={p.reviewCount || undefined} size={12} />
      <View style={{ marginTop: 2 }}><Price amount={p.priceFrom} promo={p.promoPrice} /></View>
    </View>
  </Pressable>;
}

/** Grille adaptative : 2 colonnes sur smartphone, davantage sur tablette, 1 colonne si le texte système est très agrandi. */
export function ProductGrid({ items, onOpen }: { items: ProductCard[]; onOpen: (p: ProductCard) => void }) {
  const mise = useLayout();
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: mise.ecart }}>
    {items.map(p => <ProductTile key={p.slug} p={p} width={mise.carte} onPress={() => onOpen(p)} />)}
  </View>;
}

export function Stepper({ value, onChange, min = 0, max = 10, label }: { value: number; onChange: (n: number) => void; min?: number; max?: number; label: string }) {
  const bouton = (icone: 'plus' | 'minus', delta: number, off: boolean) => (
    <Pressable accessibilityRole="button" accessibilityLabel={`${delta > 0 ? 'Ajouter' : 'Retirer'} un ${label}`} accessibilityState={{ disabled: off }} disabled={off}
      hitSlop={6} onPress={() => { haptic.select(); onChange(value + delta); }} style={[styles.step, off && { opacity: 0.35 }]}>
      <Icon name={icone} size={18} color={colors.gold} />
    </Pressable>);
  return <View style={styles.stepper} accessible accessibilityRole="adjustable" accessibilityLabel={`Quantité de ${label}`} accessibilityValue={{ min, max, now: value }}
    accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}
    onAccessibilityAction={e => { if (e.nativeEvent.actionName === 'increment' && value < max) onChange(value + 1); if (e.nativeEvent.actionName === 'decrement' && value > min) onChange(value - 1); }}>
    {bouton('minus', -1, value <= min)}
    <Text style={styles.stepValue} maxFontSizeMultiplier={1.4}>{value}</Text>
    {bouton('plus', 1, value >= max)}
  </View>;
}

const styles = StyleSheet.create({
  price: { fontFamily: fonts.bold, fontSize: 15, color: colors.goldLight },
  priceBig: { fontSize: 22 },
  struck: { fontFamily: fonts.body, fontSize: 12, color: colors.mauve, textDecorationLine: 'line-through' },
  fav: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
  favOverlay: { position: 'absolute', top: 2, right: 2, backgroundColor: 'rgba(18,10,24,0.55)', borderRadius: 22 },
  tags: { position: 'absolute', left: 8, top: 8, gap: 4 },
  tile: { backgroundColor: colors.card, borderRadius: 16, borderWidth: 1, borderColor: colors.border, overflow: 'hidden' },
  stepper: { flexDirection: 'row', alignItems: 'center', borderWidth: 1, borderColor: colors.borderStrong, borderRadius: 12, backgroundColor: colors.imperial },
  step: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
  stepValue: { minWidth: 32, textAlign: 'center', color: colors.text, fontFamily: fonts.bold, fontSize: 16 },
});
