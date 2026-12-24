// Découverte : accueil, catalogue (recherche, filtres, tri, pagination), collections, marques, familles, favoris, promotions.
import { useCallback, useEffect, useRef, useState } from 'react';
import { Image, Modal, Pressable, ScrollView, StyleSheet, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { BUDGETS } from '../concierge';
import { delais } from '../delais';
import { fcfa } from '../format';
import { ApiError } from '../http';
import { useNav } from '../navigation/auth';
import type { Props } from '../navigation/types';
import { useSession } from '../state/session';
import { useQuery } from '../state/query';
import { useReprise } from '../state/reprise';
import { Action, Appear, colors, fonts, Icon, rayons, Scene, tailles, useReduceMotion, Voile } from '../theme';
import type { Filters, Home, ProductCard, ProductQuery, SortKey } from '../types';
import { EmptyState, ErrorLine, ErrorState, Query, SkeletonList, UpdateBanner } from '../ui/feedback';
import { Badge, BoutonConcierge, BoutonIcone, Card, Chip, Choix, Group, kitStyles, Photo, Row, Screen, Section, T, useLayout } from '../ui/kit';
import { CollectionCardLarge, ProductGrid } from '../ui/product';

// --- Accueil -----------------------------------------------------------------------------------------------------------
function Rail({ children }: { children: React.ReactNode }) {
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10, paddingRight: 16 }}>{children}</ScrollView>;
}

/** En-tête de marque : l'accueil n'a pas de barre de titre, il gère donc lui-même la zone sûre du haut. */
function EnTete() {
  const nav = useNav();
  const insets = useSafeAreaInsets();
  const mise = useLayout();
  return <View style={{ paddingTop: insets.top + 4, paddingLeft: mise.gouttiere, paddingRight: mise.gouttiere, width: '100%', maxWidth: mise.coquille, alignSelf: 'center' }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', minHeight: 52 }}>
      <View style={{ flex: 1, flexDirection: 'row', alignItems: 'center', gap: 8 }} accessible accessibilityRole="header" accessibilityLabel="NÉVARYS BEAUTY">
        <Icon name="lotus" size={28} color={colors.gold} /><T v="h2" color={colors.goldLight} style={{ letterSpacing: 2 }} maxFontSizeMultiplier={1.2}>NÉVARYS</T></View>
      <BoutonIcone icon="heart" label="Mes favoris" onPress={() => nav.navigate('Favorites')} />
      <BoutonConcierge compact={mise.coquille < 380} onPress={() => nav.navigate('Concierge', { sujet: 'decouverte' })} />
    </View>
  </View>;
}

function Ouverture({ o }: { o: Home['opening'] | undefined }) {
  const nav = useNav();
  const mise = useLayout();
  const ouvrir = () => o?.collectionSlug ? nav.navigate('Collection', { slug: o.collectionSlug }) : o?.productSlug ? nav.navigate('Product', { slug: o.productSlug }) : nav.navigate('Collections');
  return <Appear><View style={[styles.hero, { minHeight: mise.ouverture }]}>
    <Scene style={StyleSheet.absoluteFill}>{o?.imageUrl ? <Photo uri={o.imageUrl} style={StyleSheet.absoluteFill} /> : <Image source={require('../../assets/portrait.webp')} style={styles.portrait} resizeMode="cover" accessible={false} />}</Scene>
    <View style={styles.heroTexte}>
      <Voile />
      {o?.demo ? <Badge tone="muted">Démonstration</Badge> : null}
      {o ? <T v="display" header maxFontSizeMultiplier={1.4}>{o.title}</T>
        : <View accessible accessibilityRole="header" accessibilityLabel="Votre beauté. Votre signature."><T v="display" maxFontSizeMultiplier={1.4}>Votre beauté.</T><T v="display" color={colors.goldLight} style={{ fontFamily: fonts.titleItalic }} maxFontSizeMultiplier={1.4}>Votre signature.</T></View>}
      <Action onPress={ouvrir}>Découvrir la collection</Action>
    </View>
  </View></Appear>;
}

export function HomeScreen() {
  const nav = useNav();
  const { api, status, customer } = useSession();
  const home = useQuery('home', () => api.home(), { ttlMs: 120_000 });
  const reco = useQuery('reco', () => api.recommendations(), { private: true, enabled: status === 'member', ttlMs: 300_000 });
  const open = (p: { slug: string }) => nav.navigate('Product', { slug: p.slug });
  return <Screen entete={<EnTete />} onRefresh={() => { void home.refetch(); void reco.refetch(); }} refreshing={home.refreshing} gap={24}>
    <UpdateBanner />
    <Ouverture o={home.data?.opening ?? undefined} />
    <Pressable accessibilityRole="search" accessibilityLabel="Rechercher un produit" onPress={() => nav.navigate('Catalog', { autofocus: true, title: 'Recherche' })} style={styles.search}>
      <Icon name="search" size={20} color={colors.gold} /><T color={colors.muted} style={{ flex: 1 }}>Que recherchez-vous ?</T>
    </Pressable>
    <Query q={home} skeleton={<SkeletonList n={3} height={160} />}>
      {h => <>
        {h.categories.length ? <Section title="Catégories"><Rail>
          {h.categories.map(c => <Chip key={c.slug} label={c.name} onPress={() => nav.navigate('Catalog', { category: c.slug, title: c.name })} />)}
        </Rail></Section> : null}

        {status === 'member' && reco.data?.items.length ? <Section title={`Pour vous${customer?.firstName ? `, ${customer.firstName}` : ''}`}>
          <ProductGrid items={reco.data.items.slice(0, 4)} onOpen={open} /></Section> : null}

        {h.newArrivals.length ? <Section title="Nouveautés" action="Tout voir" onAction={() => nav.navigate('Catalog', { sort: 'nouveautes', title: 'Nouveautés' })}>
          <ProductGrid items={h.newArrivals.slice(0, 4)} onOpen={open} /></Section> : null}

        {h.collections.length ? <Section title="Collections" action="Tout voir" onAction={() => nav.navigate('Tabs', { screen: 'Universe' })}><Rail>
          {h.collections.map(c => <CollectionCardLarge key={c.slug} c={c} style={{ width: 272 }} onPress={() => nav.navigate('Collection', { slug: c.slug })} />)}
        </Rail></Section> : null}

        {h.bestSellers.length ? <Section title="Meilleures ventes" action="Tout voir" onAction={() => nav.navigate('Catalog', { sort: 'meilleures-ventes', title: 'Meilleures ventes' })}>
          <ProductGrid items={h.bestSellers.slice(0, 4)} onOpen={open} /></Section> : null}
      </>}
    </Query>
  </Screen>;
}

// --- Catalogue ----------------------------------------------------------------------------------------------------------
const TRIS_PAR_DEFAUT: { key: SortKey; label: string }[] = [
  { key: 'selection', label: 'Sélection NÉVARYS' }, { key: 'nouveautes', label: 'Nouveautés' }, { key: 'meilleures-ventes', label: 'Meilleures ventes' },
  { key: 'prix-asc', label: 'Prix croissant' }, { key: 'prix-desc', label: 'Prix décroissant' },
];

function useDebounced<T>(value: T, ms: number = delais.recherche) {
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
  const [saisie, setSaisie] = useState(false);
  const [query, setQuery] = useState<ProductQuery>({ category: p?.category, brand: p?.brand, family: p?.family, sort: p?.sort, minPrice: p?.minPrice, maxPrice: p?.maxPrice, inStock: p?.inStock });
  const [sheet, setSheet] = useState(false);
  const reduce = useReduceMotion();
  const [items, setItems] = useState<ProductCard[]>([]);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [more, setMore] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const filters = useQuery('filters', () => api.filters(), { ttlMs: 600_000 });
  const inputRef = useRef<TextInput>(null);
  const requête = useRef(0);

  useEffect(() => { if (titled) navigation.setOptions({ title: p?.title ?? 'Boutique' }); }, [navigation, p?.title, titled]);
  useEffect(() => { if (!p?.autofocus) return; const t = setTimeout(() => inputRef.current?.focus(), delais.focus); return () => clearTimeout(t); }, [p?.autofocus]);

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
      setError(e instanceof ApiError ? e : new ApiError(0, 'offline', '', { offline: true }));
    } finally { if (id === requête.current) { setLoading(false); setMore(false); } }
  }, [api, query, q]);
  useEffect(() => { void charger(1); }, [charger]);
  useReprise(() => { if (error) void charger(items.length ? page + 1 : 1); });

  const actifs = [query.category, query.brand, query.family, query.minPrice, query.maxPrice, query.inStock ? 1 : 0].filter(Boolean).length;
  const f: Filters | undefined = filters.data;
  const tris = f?.sorts?.length ? f.sorts : TRIS_PAR_DEFAUT;
  return <>
    <Screen onRefresh={() => void charger(1)} refreshing={loading && items.length > 0}>
      <View style={styles.searchRow}>
        <View style={[styles.search, { flex: 1 }, saisie && { borderColor: colors.goldLight }]}>
          <Icon name="search" size={20} color={colors.mauve} />
          <TextInput ref={inputRef} accessibilityLabel="Rechercher un produit" value={text} onChangeText={setText} placeholder="Rechercher…" placeholderTextColor={colors.mauve}
            returnKeyType="search" onFocus={() => setSaisie(true)} onBlur={() => setSaisie(false)} style={styles.searchInput} selectionColor={colors.gold} autoCapitalize="none" maxFontSizeMultiplier={1.5} />
          {text ? <Pressable accessibilityRole="button" accessibilityLabel="Effacer la recherche" onPress={() => setText('')} style={kitStyles.minTouch}><Icon name="close" size={18} color={colors.mauve} /></Pressable> : null}
        </View>
        <Pressable accessibilityRole="button" accessibilityLabel={`Filtres${actifs ? `, ${actifs} actif${actifs > 1 ? 's' : ''}` : ''}`} onPress={() => setSheet(true)} style={styles.filterBtn}>
          <Icon name="sliders" size={20} color={colors.gold} />{actifs ? <View style={styles.filterDot}><T v="label" color={colors.onGold} maxFontSizeMultiplier={1.2}>{actifs}</T></View> : null}
        </Pressable>
      </View>
      {f?.categories.length ? <Choix defile label="Catégorie">
        <Chip label="Tout" selected={!query.category} onPress={() => setQuery(s => ({ ...s, category: undefined }))} />
        {f.categories.map(c => <Chip key={c.slug} label={c.name} selected={query.category === c.slug} onPress={() => setQuery(s => ({ ...s, category: c.slug }))} />)}
      </Choix> : null}
      {total !== null ? <T v="small" accessibilityLiveRegion="polite">{total} produit{total > 1 ? 's' : ''}{q ? ` pour « ${q} »` : ''}</T> : null}
      {loading && !items.length ? <SkeletonList n={4} height={200} />
        : error && !items.length ? <ErrorState error={error} onRetry={() => void charger(1)} />
        : !items.length ? <EmptyState icon="search" title="Aucun produit trouvé" text="Modifiez votre recherche ou retirez des filtres." action={actifs || q ? 'Réinitialiser' : undefined}
            onAction={() => { setText(''); setQuery(s => ({ sort: s.sort })); }} />
        : <>
          <ProductGrid items={items} onOpen={pr => navigation.navigate('Product', { slug: pr.slug })} />
          {error ? <ErrorLine error={error} onRetry={() => void charger(page < pages ? page + 1 : 1)} /> : null}
          {page < pages ? <Action quiet busy={more} onPress={() => void charger(page + 1)}>Voir plus de produits</Action> : null}
        </>}
    </Screen>
    <Modal visible={sheet} animationType={reduce ? 'none' : 'slide'} transparent onRequestClose={() => setSheet(false)}>
      <View style={styles.sheetBackdrop}>
        <Pressable accessibilityRole="button" accessibilityLabel="Fermer les filtres" style={{ flex: 1 }} onPress={() => setSheet(false)} />
        <View style={[styles.sheet, { paddingBottom: 16 + insets.bottom }]} accessibilityViewIsModal>
          <View style={styles.sheetHead}><T v="h2" header style={{ flex: 1 }}>Filtres et tri</T>
            <BoutonIcone icon="close" label="Fermer" onPress={() => setSheet(false)} /></View>
          <ScrollView contentContainerStyle={{ gap: 18, paddingBottom: 12 }}>
            <View style={{ gap: 8 }}><T v="label">Trier par</T><Choix label="Trier par">
              {tris.map(t => <Chip key={t.key} label={t.label} selected={(query.sort ?? 'selection') === t.key} onPress={() => setQuery(s => ({ ...s, sort: t.key }))} />)}</Choix></View>
            {f?.brands.length ? <View style={{ gap: 8 }}><T v="label">Marque</T><Choix label="Marque">
              <Chip label="Toutes" selected={!query.brand} onPress={() => setQuery(s => ({ ...s, brand: undefined }))} />
              {f.brands.map(b => <Chip key={b.slug} label={b.name} selected={query.brand === b.slug} onPress={() => setQuery(s => ({ ...s, brand: b.slug }))} />)}</Choix></View> : null}
            {f?.olfactiveFamilies.length ? <View style={{ gap: 8 }}><T v="label">Famille olfactive</T><Choix label="Famille olfactive">
              <Chip label="Toutes" selected={!query.family} onPress={() => setQuery(s => ({ ...s, family: undefined }))} />
              {f.olfactiveFamilies.map(b => <Chip key={b.slug} label={b.name} selected={query.family === b.slug} onPress={() => setQuery(s => ({ ...s, family: b.slug }))} />)}</Choix></View> : null}
            <View style={{ gap: 8 }}><T v="label">Budget (FCFA)</T><Choix label="Budget">
              {[{ libelle: 'Tous prix' } as (typeof BUDGETS)[number], ...BUDGETS].map(b => (
                <Chip key={b.libelle} label={b.libelle} selected={query.minPrice === b.minPrice && query.maxPrice === b.maxPrice} onPress={() => setQuery(s => ({ ...s, minPrice: b.minPrice, maxPrice: b.maxPrice }))} />))}</Choix></View>
            <Chip bascule icon="check" label="Uniquement les produits disponibles" selected={!!query.inStock} onPress={() => setQuery(s => ({ ...s, inStock: !s.inStock }))} />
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
      {d => <View style={{ gap: 14 }}>{d.items.map(c => <CollectionCardLarge key={c.slug} c={c} onPress={() => navigation.navigate('Collection', { slug: c.slug })} />)}</View>}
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
        <Photo uri={d.imageUrl} style={{ width: '100%', height: 180, borderRadius: rayons.l }} />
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
  search: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 52, borderRadius: rayons.xl, borderWidth: 1, borderColor: colors.fieldEdge, backgroundColor: colors.surface, paddingLeft: 16, paddingRight: 6 },
  searchInput: { flex: 1, minWidth: 0, outlineWidth: 0, color: colors.text, fontFamily: fonts.body, fontSize: tailles.m, minHeight: 48 },
  searchRow: { flexDirection: 'row', gap: 10, alignItems: 'center' },
  filterBtn: { width: 52, height: 52, borderRadius: 26, borderWidth: 1, borderColor: colors.fieldEdge, backgroundColor: colors.imperial, alignItems: 'center', justifyContent: 'center' },
  filterDot: { position: 'absolute', top: -4, right: -4, minWidth: 22, height: 22, borderRadius: 11, backgroundColor: colors.gold, alignItems: 'center', justifyContent: 'center' },
  hero: { borderRadius: rayons.xl, overflow: 'hidden', justifyContent: 'flex-end', borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.surfaceLow },
  portrait: { position: 'absolute', top: 0, right: 0, width: '100%', height: '100%' },
  heroTexte: { padding: 20, paddingTop: 72, gap: 14 },
  sheetBackdrop: { flex: 1, backgroundColor: colors.scrim, justifyContent: 'flex-end' },
  sheet: { maxHeight: '86%', backgroundColor: colors.surface, borderTopLeftRadius: rayons.xl, borderTopRightRadius: rayons.xl, padding: 20, gap: 14, borderWidth: 1, borderColor: colors.borderStrong },
  sheetHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
});
