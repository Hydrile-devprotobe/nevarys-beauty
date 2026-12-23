// Découverte : accueil, catalogue (recherche, filtres, tri, pagination), collections, marques, familles, favoris, promotions.
import { useCallback, useEffect, useRef, useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { fcfa } from '../format';
import { useNav } from '../navigation/auth';
import type { Props } from '../navigation/types';
import { useSession } from '../state/session';
import { useQuery } from '../state/query';
import { Action, Appear, colors, fonts, Icon, useReduceMotion } from '../theme';
import type { Filters, ProductCard, ProductQuery, SortKey } from '../types';
import { EmptyState, ErrorState, Query, SkeletonList } from '../ui/feedback';
import { Badge, Card, Chip, Group, Photo, Row, Screen, Section, T, useLayout } from '../ui/kit';
import { ProductGrid } from '../ui/product';

// --- Accueil -----------------------------------------------------------------------------------------------------------
function Rail({ children }: { children: React.ReactNode }) {
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10, paddingRight: 16 }}>{children}</ScrollView>;
}

export function HomeScreen() {
  const nav = useNav();
  const { api, status, customer } = useSession();
  const mise = useLayout();
  const home = useQuery('home', () => api.home(), { ttlMs: 120_000 });
  const reco = useQuery('reco', () => api.recommendations(), { private: true, enabled: status === 'member', ttlMs: 300_000 });
  const open = (p: { slug: string }) => nav.navigate('Product', { slug: p.slug });
  return <Screen onRefresh={() => { void home.refetch(); void reco.refetch(); }} refreshing={home.refreshing} gap={24}>
    <Pressable accessibilityRole="search" accessibilityLabel="Rechercher un produit" onPress={() => nav.navigate('Catalog', { autofocus: true, title: 'Recherche' })} style={styles.search}>
      <Icon name="search" size={20} color={colors.mauve} /><T color={colors.mauve}>Rechercher un parfum, un soin…</T>
    </Pressable>
    <Query q={home} skeleton={<SkeletonList n={3} height={160} />}>
      {h => <>
        {h.opening ? <Appear>
          <Pressable accessibilityRole="button" accessibilityLabel={h.opening.title}
            onPress={() => h.opening?.collectionSlug ? nav.navigate('Collection', { slug: h.opening.collectionSlug }) : h.opening?.productSlug ? nav.navigate('Product', { slug: h.opening.productSlug }) : nav.navigate('Catalog')}
            style={[styles.hero, { height: mise.ouverture }]}>
            <Photo uri={h.opening.imageUrl} style={StyleSheet.absoluteFill} />
            <View style={styles.heroShade} />
            <View style={styles.heroText}>
              {h.opening.demo ? <Badge tone="muted">Démonstration</Badge> : null}
              <T v="label">À la une</T><T v="display" maxFontSizeMultiplier={1.4}>{h.opening.title}</T>
              <View style={{ alignSelf: 'flex-start', marginTop: 6 }}><Action onPress={() => undefined}>Découvrir</Action></View>
            </View>
          </Pressable></Appear> : null}

        <Section title="Univers">
          <Rail>
            <Chip icon="gift" label="Cartes cadeaux" onPress={() => nav.navigate('GiftCardBuy')} />
            <Chip icon="package" label="Coffrets" onPress={() => nav.navigate('Coffrets')} />
            <Chip icon="refresh" label="Box" onPress={() => nav.navigate('Boxes')} />
            <Chip icon="tag" label="Promotions" onPress={() => nav.navigate('Promotions')} />
            <Chip icon="crown" label="PRIVILÈGE" onPress={() => nav.navigate('Tabs', { screen: 'Club' })} />
          </Rail>
        </Section>

        {h.categories.length ? <Section title="Catégories"><Rail>
          {h.categories.map(c => <Chip key={c.slug} label={c.name} onPress={() => nav.navigate('Catalog', { category: c.slug, title: c.name })} />)}
        </Rail></Section> : null}

        {status === 'member' && reco.data?.items.length ? <Section title={`Pour vous${customer?.firstName ? `, ${customer.firstName}` : ''}`}>
          <ProductGrid items={reco.data.items.slice(0, 4)} onOpen={open} /></Section> : null}

        {h.newArrivals.length ? <Section title="Nouveautés" action="Tout voir" onAction={() => nav.navigate('Catalog', { sort: 'nouveautes', title: 'Nouveautés' })}>
          <ProductGrid items={h.newArrivals.slice(0, 4)} onOpen={open} /></Section> : null}

        {h.collections.length ? <Section title="Collections" action="Tout voir" onAction={() => nav.navigate('Collections')}><Rail>
          {h.collections.map(c => <Pressable key={c.slug} accessibilityRole="button" accessibilityLabel={`Collection ${c.name}`} onPress={() => nav.navigate('Collection', { slug: c.slug })} style={styles.collection}>
            <Photo uri={c.imageUrl} style={{ width: '100%', height: 120 }} /><View style={{ padding: 12, gap: 2 }}><T v="h3" numberOfLines={1}>{c.name}</T>{c.tagline ? <T v="small" numberOfLines={2}>{c.tagline}</T> : null}</View>
          </Pressable>)}
        </Rail></Section> : null}

        {h.bestSellers.length ? <Section title="Meilleures ventes" action="Tout voir" onAction={() => nav.navigate('Catalog', { sort: 'meilleures-ventes', title: 'Meilleures ventes' })}>
          <ProductGrid items={h.bestSellers.slice(0, 4)} onOpen={open} /></Section> : null}

        <Section title="Explorer"><Group>
          <Row icon="tag" title="Marques" subtitle={`${h.brands.length} marque${h.brands.length > 1 ? 's' : ''}`} onPress={() => nav.navigate('Taxonomy', { kind: 'brands' })} />
          <Row icon="heart" title="Familles olfactives" subtitle={`${h.olfactiveFamilies.length} famille${h.olfactiveFamilies.length > 1 ? 's' : ''}`} onPress={() => nav.navigate('Taxonomy', { kind: 'families' })} />
          <Row icon="info" title="Conseils et tutoriels" onPress={() => nav.navigate('Articles')} last />
        </Group></Section>
      </>}
    </Query>
  </Screen>;
}

// --- Catalogue ----------------------------------------------------------------------------------------------------------
const TRIS_PAR_DEFAUT: { key: SortKey; label: string }[] = [
  { key: 'selection', label: 'Sélection NÉVARYS' }, { key: 'nouveautes', label: 'Nouveautés' }, { key: 'meilleures-ventes', label: 'Meilleures ventes' },
  { key: 'prix-asc', label: 'Prix croissant' }, { key: 'prix-desc', label: 'Prix décroissant' },
];

function useDebounced<T>(value: T, ms = 350) {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}

export function CatalogScreen({ route, navigation }: Props<'Catalog'>) {
  return <CatalogView p={route.params} navigation={navigation} titled />;
}

/** Onglet Boutique : même catalogue, sans paramètres d'entrée. */
export function ShopScreen() {
  return <CatalogView p={undefined} navigation={useNav()} titled={false} />;
}

type CatalogParams = Props<'Catalog'>['route']['params'];
function CatalogView({ p, navigation, titled }: { p: CatalogParams; navigation: ReturnType<typeof useNav>; titled: boolean }) {
  const { api } = useSession();
  const insets = useSafeAreaInsets();
  const [text, setText] = useState(p?.q ?? '');
  const q = useDebounced(text.trim());
  const [query, setQuery] = useState<ProductQuery>({ category: p?.category, brand: p?.brand, family: p?.family, sort: p?.sort });
  const [sheet, setSheet] = useState(false);
  const reduce = useReduceMotion();
  const [items, setItems] = useState<ProductCard[]>([]);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [more, setMore] = useState(false);
  const [error, setError] = useState<{ offline?: boolean; message?: string } | null>(null);
  const filters = useQuery('filters', () => api.filters(), { ttlMs: 600_000 });
  const inputRef = useRef<TextInput>(null);
  const requête = useRef(0);

  useEffect(() => { if (titled) navigation.setOptions({ title: p?.title ?? 'Boutique' }); }, [navigation, p?.title, titled]);
  useEffect(() => { if (p?.autofocus) setTimeout(() => inputRef.current?.focus(), 250); }, [p?.autofocus]);

  const charger = useCallback(async (nextPage: number) => {
    const id = ++requête.current;
    if (nextPage === 1) setLoading(true); else setMore(true);
    try {
      const r = await api.products({ ...query, q: q || undefined, page: nextPage, perPage: 20 });
      if (id !== requête.current) return;
      setItems(old => nextPage === 1 ? r.items : [...old, ...r.items]);
      setPage(r.page); setPages(r.pages); setTotal(r.total); setError(null);
    } catch (e) {
      if (id !== requête.current) return;
      setError({ offline: (e as { offline?: boolean }).offline, message: (e as Error).message });
    } finally { if (id === requête.current) { setLoading(false); setMore(false); } }
  }, [api, query, q]);
  useEffect(() => { void charger(1); }, [charger]);

  const actifs = [query.category, query.brand, query.family, query.minPrice, query.maxPrice, query.inStock ? 1 : 0].filter(Boolean).length;
  const f: Filters | undefined = filters.data;
  const tris = f?.sorts?.length ? f.sorts : TRIS_PAR_DEFAUT;
  return <>
    <Screen onRefresh={() => void charger(1)} refreshing={false}>
      <View style={styles.searchRow}>
        <View style={[styles.search, { flex: 1 }]}>
          <Icon name="search" size={20} color={colors.mauve} />
          <TextInput ref={inputRef} accessibilityLabel="Rechercher un produit" value={text} onChangeText={setText} placeholder="Rechercher…" placeholderTextColor={colors.mauve}
            returnKeyType="search" style={styles.searchInput} selectionColor={colors.gold} autoCapitalize="none" maxFontSizeMultiplier={1.5} />
          {text ? <Pressable accessibilityRole="button" accessibilityLabel="Effacer la recherche" onPress={() => setText('')} hitSlop={10}><Icon name="close" size={18} color={colors.mauve} /></Pressable> : null}
        </View>
        <Pressable accessibilityRole="button" accessibilityLabel={`Filtres${actifs ? `, ${actifs} actif${actifs > 1 ? 's' : ''}` : ''}`} onPress={() => setSheet(true)} style={styles.filterBtn}>
          <Icon name="sliders" size={20} color={colors.gold} />{actifs ? <View style={styles.filterDot}><T v="small" color={colors.onGold} style={{ fontFamily: fonts.bold, fontSize: 11 }}>{actifs}</T></View> : null}
        </Pressable>
      </View>
      {f?.categories.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
        <Chip label="Tout" selected={!query.category} onPress={() => setQuery(s => ({ ...s, category: undefined }))} />
        {f.categories.map(c => <Chip key={c.slug} label={c.name} selected={query.category === c.slug} onPress={() => setQuery(s => ({ ...s, category: c.slug }))} />)}
      </ScrollView> : null}
      {total !== null ? <T v="small" accessibilityLiveRegion="polite">{total} produit{total > 1 ? 's' : ''}{q ? ` pour « ${q} »` : ''}</T> : null}
      {loading && !items.length ? <SkeletonList n={4} height={200} />
        : error && !items.length ? <ErrorState error={error} onRetry={() => void charger(1)} />
        : !items.length ? <EmptyState icon="search" title="Aucun produit trouvé" text="Modifiez votre recherche ou retirez des filtres." action={actifs || q ? 'Réinitialiser' : undefined}
            onAction={() => { setText(''); setQuery(s => ({ sort: s.sort })); }} />
        : <>
          <ProductGrid items={items} onOpen={pr => navigation.navigate('Product', { slug: pr.slug })} />
          {page < pages ? <Action quiet busy={more} onPress={() => void charger(page + 1)}>Voir plus de produits</Action> : null}
        </>}
    </Screen>
    <Modal visible={sheet} animationType={reduce ? 'none' : 'slide'} transparent onRequestClose={() => setSheet(false)}>
      <View style={styles.sheetBackdrop}>
        <Pressable accessibilityLabel="Fermer les filtres" style={{ flex: 1 }} onPress={() => setSheet(false)} />
        <View style={[styles.sheet, { paddingBottom: 16 + insets.bottom }]} accessibilityViewIsModal>
          <View style={styles.sheetHead}><T v="h2" header style={{ flex: 1 }}>Filtres et tri</T>
            <Pressable accessibilityRole="button" accessibilityLabel="Fermer" onPress={() => setSheet(false)} hitSlop={10}><Icon name="close" size={22} /></Pressable></View>
          <ScrollView contentContainerStyle={{ gap: 18, paddingBottom: 12 }}>
            <View style={{ gap: 8 }}><T v="label">Trier par</T><View style={styles.wrap}>
              {tris.map(t => <Chip key={t.key} label={t.label} selected={(query.sort ?? 'selection') === t.key} onPress={() => setQuery(s => ({ ...s, sort: t.key }))} />)}</View></View>
            {f?.brands.length ? <View style={{ gap: 8 }}><T v="label">Marque</T><View style={styles.wrap}>
              <Chip label="Toutes" selected={!query.brand} onPress={() => setQuery(s => ({ ...s, brand: undefined }))} />
              {f.brands.map(b => <Chip key={b.slug} label={b.name} selected={query.brand === b.slug} onPress={() => setQuery(s => ({ ...s, brand: b.slug }))} />)}</View></View> : null}
            {f?.olfactiveFamilies.length ? <View style={{ gap: 8 }}><T v="label">Famille olfactive</T><View style={styles.wrap}>
              <Chip label="Toutes" selected={!query.family} onPress={() => setQuery(s => ({ ...s, family: undefined }))} />
              {f.olfactiveFamilies.map(b => <Chip key={b.slug} label={b.name} selected={query.family === b.slug} onPress={() => setQuery(s => ({ ...s, family: b.slug }))} />)}</View></View> : null}
            <View style={{ gap: 8 }}><T v="label">Budget</T><View style={styles.wrap}>
              {[{ l: 'Tous prix' }, { l: 'Moins de 10 000', max: 10000 }, { l: '10 000 – 25 000', min: 10000, max: 25000 }, { l: 'Plus de 25 000', min: 25000 }].map(b => (
                <Chip key={b.l} label={b.l} selected={query.minPrice === b.min && query.maxPrice === b.max} onPress={() => setQuery(s => ({ ...s, minPrice: b.min, maxPrice: b.max }))} />))}</View></View>
            <Chip icon="check" label="Uniquement les produits disponibles" selected={!!query.inStock} onPress={() => setQuery(s => ({ ...s, inStock: !s.inStock }))} />
          </ScrollView>
          <View style={{ gap: 10 }}><Action onPress={() => setSheet(false)}>Afficher les résultats</Action>
            <Action quiet onPress={() => setQuery({ sort: undefined })}>Tout réinitialiser</Action></View>
        </View>
      </View>
    </Modal>
  </>;
}

// --- Collections, marques, familles, favoris, promotions ---------------------------------------------------------------
export function CollectionsScreen({ navigation }: Props<'Collections'>) {
  const { api } = useSession();
  const q = useQuery('collections', () => api.collections(), { ttlMs: 300_000 });
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q} empty={d => d.items.length === 0 && <EmptyState icon="catalog" title="Aucune collection pour le moment" />}>
      {d => <View style={{ gap: 14 }}>{d.items.map(c => <Card key={c.slug} onPress={() => navigation.navigate('Collection', { slug: c.slug })} label={`Collection ${c.name}`} style={{ padding: 0, overflow: 'hidden' }}>
        <Photo uri={c.imageUrl} style={{ width: '100%', height: 140 }} /><View style={{ padding: 16, gap: 4 }}><T v="h2">{c.name}</T>{c.tagline ? <T>{c.tagline}</T> : null}</View></Card>)}</View>}
    </Query>
  </Screen>;
}

export function CollectionScreen({ route, navigation }: Props<'Collection'>) {
  const { api } = useSession();
  const q = useQuery(`collection:${route.params.slug}`, () => api.collection(route.params.slug), { ttlMs: 120_000 });
  useEffect(() => { if (q.data) navigation.setOptions({ title: q.data.name }); }, [q.data, navigation]);
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q}>
      {d => <>
        <Photo uri={d.imageUrl} style={{ width: '100%', height: 180, borderRadius: 16 }} />
        <T v="h1" header>{d.name}</T>{d.tagline ? <T>{d.tagline}</T> : null}
        {d.items.length ? <ProductGrid items={d.items} onOpen={p => navigation.navigate('Product', { slug: p.slug })} /> : <EmptyState icon="catalog" title="Cette collection est vide" />}
      </>}
    </Query>
  </Screen>;
}

export function TaxonomyScreen({ route, navigation }: Props<'Taxonomy'>) {
  const { api } = useSession();
  const brands = route.params.kind === 'brands';
  const q = useQuery('filters', () => api.filters(), { ttlMs: 600_000 });
  useEffect(() => { navigation.setOptions({ title: brands ? 'Marques' : 'Familles olfactives' }); }, [navigation, brands]);
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q}>
      {d => { const liste = brands ? d.brands : d.olfactiveFamilies; return liste.length
        ? <Group>{liste.map((x, i) => <Row key={x.slug} title={x.name} last={i === liste.length - 1}
            onPress={() => navigation.navigate('Catalog', { [brands ? 'brand' : 'family']: x.slug, title: x.name })} />)}</Group>
        : <EmptyState icon="tag" title="Rien à afficher pour le moment" />; }}
    </Query>
  </Screen>;
}

export function FavoritesScreen({ navigation }: Props<'Favorites'>) {
  const { api, status } = useSession();
  const q = useQuery('favorites', () => api.favorites(), { private: true, enabled: status === 'member', ttlMs: 20_000 });
  if (status !== 'member') return <Screen><EmptyState icon="heart" title="Vos favoris vous attendent" text="Connectez-vous pour enregistrer vos produits préférés et les retrouver sur tous vos appareils."
    action="Se connecter" onAction={() => navigation.navigate('Login', { redirect: { name: 'Favorites' } })} /></Screen>;
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q} empty={d => d.items.length === 0 && <EmptyState icon="heart" title="Aucun favori pour le moment" text="Touchez le cœur d’un produit pour le retrouver ici." action="Découvrir la boutique" onAction={() => navigation.navigate('Catalog')} />}>
      {d => <Group>{d.items.map((i, k) => <Row key={i.slug} title={i.name} subtitle={`${i.brand ?? i.category}${i.available ? '' : ' · indisponible'}`} value={i.priceFrom !== null ? fcfa(i.priceFrom) : undefined}
        onPress={() => navigation.navigate('Product', { slug: i.slug })} last={k === d.items.length - 1} />)}</Group>}
    </Query>
  </Screen>;
}

export function PromotionsScreen() {
  const { api } = useSession();
  const q = useQuery('promotions', () => api.promotions(), { ttlMs: 120_000 });
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q} empty={d => d.promotions.length === 0 && <EmptyState icon="tag" title="Aucune promotion en cours" text="Revenez bientôt : nos offres sont annoncées ici." />}>
      {d => <View style={{ gap: 12 }}>{d.promotions.map(p => <Card key={p.slug}>
        <Badge>{p.discount}</Badge><T v="h3">{p.name}</T>{p.description ? <T>{p.description}</T> : null}
        {p.code ? <T v="price">Code : {p.code}</T> : null}{p.endsAt ? <T v="small">Jusqu’au {new Date(p.endsAt).toLocaleDateString('fr-FR')}</T> : null}
      </Card>)}</View>}
    </Query>
  </Screen>;
}



const styles = StyleSheet.create({
  search: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 50, borderRadius: 14, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, paddingHorizontal: 14 },
  searchInput: { flex: 1, color: colors.text, fontFamily: fonts.body, fontSize: 16, minHeight: 48 },
  searchRow: { flexDirection: 'row', gap: 10, alignItems: 'center' },
  filterBtn: { width: 50, height: 50, borderRadius: 14, borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.imperial, alignItems: 'center', justifyContent: 'center' },
  filterDot: { position: 'absolute', top: -4, right: -4, minWidth: 20, height: 20, borderRadius: 10, backgroundColor: colors.gold, alignItems: 'center', justifyContent: 'center' },
  hero: { borderRadius: 20, overflow: 'hidden', justifyContent: 'flex-end', borderWidth: 1, borderColor: colors.border },
  heroShade: { ...StyleSheet.absoluteFill, backgroundColor: 'rgba(18,10,24,0.55)' },
  heroText: { padding: 20, gap: 6 },
  collection: { width: 220, backgroundColor: colors.card, borderRadius: 16, borderWidth: 1, borderColor: colors.border, overflow: 'hidden' },
  sheetBackdrop: { flex: 1, backgroundColor: 'rgba(8,4,12,0.7)', justifyContent: 'flex-end' },
  sheet: { maxHeight: '86%', backgroundColor: colors.surface, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: 20, gap: 14, borderWidth: 1, borderColor: colors.borderStrong },
  sheetHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
});
