// Univers (collections, offrir, découvrir) et Concierge contextuel : les mêmes entrées que BEAUTY, en écrans natifs.
import { View } from 'react-native';
import { BUDGETS, servicesPour, SUGGESTIONS } from '../concierge';
import { useNav } from '../navigation/auth';
import type { Props } from '../navigation/types';
import { useQuery } from '../state/query';
import { useSession } from '../state/session';
import { colors, Icon } from '../theme';
import { ErrorLine, SkeletonList } from '../ui/feedback';
import { Card, Chip, Group, Row, Screen, Section, T, useLayout } from '../ui/kit';
import { CollectionCardLarge } from '../ui/product';

/** Une seule réponse (`home`) partagée avec l'accueil : aucun appel réseau de plus quand elle est déjà connue. */
function useMaison() {
  const { api } = useSession();
  return useQuery('home', () => api.home(), { ttlMs: 120_000 });
}

export function UniverseScreen() {
  const nav = useNav();
  const mise = useLayout();
  const q = useMaison();
  const h = q.data;
  const compte = (n: number, mot: string) => `${n} ${mot}${n > 1 ? 's' : ''}`;
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing} gap={24}>
    <Section title="Collections" action={h?.collections.length ? 'Tout voir' : undefined} onAction={() => nav.navigate('Collections')}>
      {h ? h.collections.length
        ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 12 }}>{h.collections.slice(0, 4).map(c => <CollectionCardLarge key={c.slug} c={c} style={{ width: mise.large ? '48.5%' : '100%' }} onPress={() => nav.navigate('Collection', { slug: c.slug })} />)}</View>
        : <T>Aucune collection pour le moment.</T>
        : q.loading || q.refreshing ? <SkeletonList n={2} height={180} /> : <ErrorLine error={q.error} onRetry={() => void q.refetch()} />}
    </Section>
    <Section title="Offrir"><Group>
      <Row icon="gift" title="Coffrets" subtitle="Des sélections prêtes à offrir" onPress={() => nav.navigate('Coffrets')} />
      <Row icon="package" title="Box et abonnement" subtitle="Une Box à composer, une fois ou chaque mois" onPress={() => nav.navigate('Boxes')} />
      <Row icon="tag" title="Cartes cadeaux" subtitle="À offrir par code, utilisables dans le sac" onPress={() => nav.navigate('GiftCardBuy')} last />
    </Group></Section>
    <Section title="Découvrir"><Group>
      <Row icon="star" title="Promotions" subtitle="Les offres en cours" onPress={() => nav.navigate('Promotions')} />
      <Row icon="lotus" title="Conseils" subtitle="Articles et tutoriels" onPress={() => nav.navigate('Articles')} last={!h?.brands.length && !h?.olfactiveFamilies.length} />
      {h?.brands.length ? <Row icon="crown" title="Marques" subtitle={compte(h.brands.length, 'marque')} onPress={() => nav.navigate('Taxonomy', { kind: 'brands' })} last={!h.olfactiveFamilies.length} /> : null}
      {h?.olfactiveFamilies.length ? <Row icon="etincelle" title="Familles olfactives" subtitle={compte(h.olfactiveFamilies.length, 'famille')} onPress={() => nav.navigate('Taxonomy', { kind: 'families' })} last /> : null}
    </Group></Section>
  </Screen>;
}

const INTRO: Record<string, string> = {
  decouverte: 'Trouver, suivre, demander.', produit: 'Une question sur ce produit ?', sac: 'Une question avant de commander ?',
  commande: 'Une question sur votre commande ?', compte: 'Que souhaitez-vous faire ?',
};

export function ConciergeScreen({ route, navigation }: Props<'Concierge'>) {
  const contexte = route.params ?? { sujet: 'decouverte' as const };
  const q = useMaison();
  const services = servicesPour(contexte);
  const aller = (ecran: string, params?: object) => (navigation.navigate as (n: string, p?: object) => void)(ecran, params);
  return <Screen gap={24}>
    <View style={{ gap: 4 }}><T v="h1" header>Concierge</T><T>{INTRO[contexte.sujet]}{contexte.nom ? ` (${contexte.nom})` : contexte.reference ? ` (${contexte.reference})` : ''}</T></View>
    <Group>{services.map((s, i) => <Row key={s.cle} icon={s.icone} title={s.titre} subtitle={s.detail} onPress={() => aller(s.ecran, s.params)} last={i === services.length - 1} />)}</Group>
    <Section title="Recherche guidée">
      {q.data?.categories.length ? <><T v="label">Que cherchez-vous ?</T><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {q.data.categories.map(c => <Chip key={c.slug} label={c.name} onPress={() => navigation.navigate('Catalog', { category: c.slug, title: c.name })} />)}</View></> : null}
      <T v="label">Quel budget ? (FCFA)</T><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {BUDGETS.map(b => <Chip key={b.libelle} label={b.libelle} onPress={() => navigation.navigate('Catalog', { minPrice: b.minPrice, maxPrice: b.maxPrice, title: b.libelle })} />)}</View>
    </Section>
    <Section title="Suggestions"><Group>
      {SUGGESTIONS.map((s, i) => <Row key={s.titre} icon={s.icone} title={s.titre} subtitle={s.detail} onPress={() => aller(s.ecran, s.params)} last={i === SUGGESTIONS.length - 1} />)}
    </Group></Section>
    <Card style={{ flexDirection: 'row', gap: 12, borderColor: colors.borderStrong }}><Icon name="info" size={20} color={colors.gold} />
      <T v="small" color={colors.muted} style={{ flex: 1 }}>L’assistant conversationnel n’est pas encore disponible : aucune réponse n’est simulée. La recherche guidée et l’équipe NÉVARYS, elles, sont là.</T></Card>
  </Screen>;
}
