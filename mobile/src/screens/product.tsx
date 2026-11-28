// Fiche produit : galerie, variantes, prix et promotion, stock, ajout au panier, favori, partage, détails, avis, livraison, associés.
import { useEffect, useState } from 'react';
import { Linking, Pressable, ScrollView, Share, StyleSheet, View, useWindowDimensions } from 'react-native';
import { fcfa } from '../format';
import { haptic } from '../haptics';
import { productShareUrl } from '../deepLinks';
import { siteUrl } from '../config';
import { useNav } from '../navigation/auth';
import type { Props } from '../navigation/types';
import { useCart } from '../state/cart';
import { useQuery } from '../state/query';
import { useSession } from '../state/session';
import { Action, colors, Icon } from '../theme';
import { Query, SkeletonList, useToast } from '../ui/feedback';
import { Badge, Card, Chip, Group, Photo, Row, Screen, Section, Stars, T, useLayout } from '../ui/kit';
import { FavoriteButton, Price, ProductGrid, Stepper } from '../ui/product';

function Gallery({ images, name }: { images: string[]; name: string }) {
  const f = useWindowDimensions();
  const mise = useLayout();
  const largeur = Math.min(f.width, mise.coquille) - (mise.large ? 0 : 0);
  const taille = mise.large ? Math.min(mise.photo, 520) : Math.min(largeur - 2 * mise.gouttiere, 520);
  const [index, setIndex] = useState(0);
  const liste = images.length ? images : [null];
  return <View style={{ gap: 10, alignItems: 'center' }}>
    <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} style={{ width: taille, borderRadius: 18 }}
      onMomentumScrollEnd={e => setIndex(Math.round(e.nativeEvent.contentOffset.x / taille))} accessibilityLabel={`Photos de ${name}`}>
      {liste.map((u, i) => <Photo key={i} uri={u} label={`${name}, photo ${i + 1} sur ${liste.length}`} style={{ width: taille, height: taille }} />)}
    </ScrollView>
    {liste.length > 1 ? <View style={{ flexDirection: 'row', gap: 6 }} accessibilityLabel={`Photo ${index + 1} sur ${liste.length}`}>
      {liste.map((_, i) => <View key={i} style={[styles.dot, i === index && styles.dotOn]} />)}</View> : null}
  </View>;
}

function Detail({ title, text }: { title: string; text: string }) {
  const [open, setOpen] = useState(false);
  if (!text.trim()) return null;
  return <View style={styles.accordion}>
    <Pressable accessibilityRole="button" accessibilityState={{ expanded: open }} onPress={() => { haptic.select(); setOpen(o => !o); }} style={styles.accordionHead}>
      <T v="h3" style={{ flex: 1 }}>{title}</T><Icon name="chevron" size={18} color={colors.gold} />
    </Pressable>
    {open ? <View style={{ paddingBottom: 14 }}><T>{text}</T></View> : null}
  </View>;
}

export function ProductScreen({ route, navigation }: Props<'Product'>) {
  const { slug } = route.params;
  const { api } = useSession();
  const cart = useCart();
  const toast = useToast();
  const nav = useNav();
  const q = useQuery(`product:${slug}`, () => api.product(slug), { ttlMs: 60_000 });
  const [sku, setSku] = useState('');
  const [qty, setQty] = useState(1);
  const p = q.data;

  useEffect(() => {
    if (!p) return;
    if (!p.variants.some(v => v.sku === sku)) setSku((p.variants.find(v => v.available) ?? p.variants[0])?.sku ?? '');
  }, [p, sku]);
  useEffect(() => {
    if (!p) return;
    navigation.setOptions({
      title: '',
      headerRight: () => <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        <FavoriteButton slug={p.slug} name={p.name} />
        <Pressable accessibilityRole="button" accessibilityLabel={`Partager ${p.name}`} hitSlop={8} style={styles.headBtn}
          onPress={() => { haptic.tap(); const url = productShareUrl(siteUrl, p.slug); void Share.share({ message: `${p.name} — ${url}`, url, title: p.name }); }}>
          <Icon name="share" size={22} color={colors.text} /></Pressable>
      </View>,
    });
  }, [p, navigation]);

  const variant = p?.variants.find(v => v.sku === sku);
  // Le panier garde le prix catalogue (c'est ce que le serveur contrôle) ; la promotion s'affiche en remise dans le devis.
  const unit = variant?.amount ?? 0;
  const shown = variant?.promoAmount ?? variant?.amount ?? 0;
  const ajouter = () => {
    if (!p || !variant || !variant.available) return;
    cart.add({ sku: variant.sku, productSlug: p.slug, name: p.name, label: variant.label, imageUrl: p.imageUrl, unitPrice: unit, quantity: qty });
    haptic.success();
    toast(`${p.name} ajouté au panier`);
  };

  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing} gap={20}
    footer={p ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
      <Stepper value={qty} onChange={setQty} min={1} max={10} label={p.name} />
      <View style={{ flex: 1 }}><Action disabled={!variant?.available} onPress={ajouter}>
        {variant?.available ? `Ajouter · ${fcfa(shown * qty)}` : 'Indisponible'}</Action></View>
    </View> : undefined}>
    <Query q={q} skeleton={<SkeletonList n={3} height={220} />}>
      {d => <>
        <Gallery images={d.images.length ? d.images : d.imageUrl ? [d.imageUrl] : []} name={d.name} />
        <View style={{ gap: 6 }}>
          <T v="label">{d.brand ?? d.category}</T>
          <T v="h1" header>{d.name}</T>
          {d.tagline ? <T>{d.tagline}</T> : null}
          <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <Stars value={d.reviews.average} count={d.reviews.count} />
            {d.olfactiveFamily ? <Badge>{d.olfactiveFamily}</Badge> : null}
            {d.demo ? <Badge tone="muted">Fiche de démonstration</Badge> : null}
          </View>
        </View>
        {d.variants.length > 1 ? <View style={{ gap: 8 }}><T v="label">Format</T><View style={styles.wrap}>
          {d.variants.map(v => <Chip key={v.sku} label={`${v.label}${v.available ? '' : ' · épuisé'}`} selected={v.sku === sku} onPress={() => setSku(v.sku)} />)}</View></View> : null}
        <View style={{ gap: 4 }}>
          <Price amount={variant?.amount ?? d.priceFrom} promo={variant ? variant.promoAmount : d.promoPrice} size="l" />
          {variant && !variant.available ? <T color={colors.error}>Ce format est momentanément épuisé.</T>
            : variant?.lowStock ? <T color={colors.gold}>Plus que quelques exemplaires disponibles.</T>
            : <T v="small">Disponible · livraison à Douala et Yaoundé</T>}
        </View>
        {d.description ? <T>{d.description}</T> : null}
        <View><Detail title="Conseils d’utilisation" text={d.usage} /><Detail title="Composition (INCI)" text={d.ingredients} /><Detail title="Précautions" text={d.precautions} /></View>

        {d.deliveryZones.length ? <Section title="Livraison"><Group>
          {d.deliveryZones.map((z, i) => <Row key={z.id} icon="truck" title={z.label} subtitle={z.delay} value={fcfa(z.fee)} last={i === d.deliveryZones.length - 1} />)}
        </Group></Section> : null}

        <Section title={`Avis clients${d.reviews.count ? ` (${d.reviews.count})` : ''}`}>
          {d.reviews.count < d.reviews.minimumForAverage && d.reviews.count > 0
            ? <T v="small">La note moyenne s’affiche à partir de {d.reviews.minimumForAverage} avis.</T> : null}
          {d.reviews.items.length ? d.reviews.items.map((r, i) => <Card key={i}>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 8 }}><Stars value={r.rating} /><T v="small">{r.date}</T></View>
            {r.title ? <T v="h3">{r.title}</T> : null}{r.text ? <T>{r.text}</T> : null}
            <T v="small">{r.author} · achat vérifié</T>
            {r.reply ? <View style={styles.reply}><T v="label">Réponse de NÉVARYS</T><T>{r.reply}</T></View> : null}
          </Card>) : <T>Aucun avis pour le moment. Les avis sont déposés après livraison.</T>}
        </Section>

        {d.related.length ? <Section title="Complétez votre rituel"><ProductGrid items={d.related} onOpen={r => nav.push('Product', { slug: r.slug })} /></Section> : null}
        <Pressable accessibilityRole="link" onPress={() => void Linking.openURL(productShareUrl(siteUrl, d.slug))} style={{ minHeight: 44, justifyContent: 'center' }}>
          <T v="small" color={colors.gold}>Voir cette fiche sur le site</T></Pressable>
      </>}
    </Query>
  </Screen>;
}

const styles = StyleSheet.create({
  dot: { width: 7, height: 7, borderRadius: 4, backgroundColor: colors.surface3 },
  dotOn: { backgroundColor: colors.gold, width: 18 },
  headBtn: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  accordion: { borderTopWidth: 1, borderTopColor: colors.border },
  accordionHead: { minHeight: 52, flexDirection: 'row', alignItems: 'center' },
  reply: { backgroundColor: colors.imperial, borderRadius: 12, padding: 12, gap: 4, marginTop: 4 },
});
