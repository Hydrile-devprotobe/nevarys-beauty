// Coffrets, Box (configurateur) et abonnements à renouvellement MANUEL : le client règle lui-même chaque échéance.
import { useEffect, useMemo, useState } from 'react';
import { View } from 'react-native';
import { errorMessage } from '../errors';
import { dateFr, fcfa } from '../format';
import { haptic } from '../haptics';
import { openPayment, safePaymentUrl } from '../payment';
import { useNav } from '../navigation/auth';
import type { Props } from '../navigation/types';
import { useCart } from '../state/cart';
import { invalidate, useQuery } from '../state/query';
import { useSession } from '../state/session';
import { Action, colors } from '../theme';
import type { BundleCard, Operator, Subscription } from '../types';
import { EmptyState, Query, SkeletonList, useConfirm, useToast } from '../ui/feedback';
import { Badge, Card, Chip, Field, Group, Photo, Row, Screen, Section, T } from '../ui/kit';

function BundleList({ kind, q }: { kind: 'coffret' | 'box'; q: ReturnType<typeof useQuery<{ items: BundleCard[] }>> }) {
  const navigation = useNav();
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q} skeleton={<SkeletonList n={3} height={200} />} empty={d => d.items.length === 0 && <EmptyState icon="package" title={kind === 'box' ? 'Aucune Box pour le moment' : 'Aucun coffret pour le moment'} text="Revenez bientôt : nos sélections arrivent." />}>
      {d => <View style={{ gap: 14 }}>{d.items.map(b => <Card key={b.slug} onPress={() => navigation.navigate(kind === 'box' ? 'Box' : 'Coffret', { slug: b.slug })} label={b.name} style={{ padding: 0, overflow: 'hidden' }}>
        <Photo uri={b.imageUrl} style={{ width: '100%', height: 160 }} />
        <View style={{ padding: 16, gap: 4 }}><T v="h2">{b.name}</T>{b.tagline ? <T>{b.tagline}</T> : null}
          <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}><T v="price">{fcfa(b.price)}</T>{!b.available ? <Badge tone="muted">Indisponible</Badge> : null}{b.choose ? <Badge>{b.choose} à choisir</Badge> : null}</View></View></Card>)}</View>}
    </Query>
  </Screen>;
}

export function CoffretsScreen() {
  const { api } = useSession();
  return <BundleList kind="coffret" q={useQuery('coffrets', () => api.coffrets(), { ttlMs: 120_000 })} />;
}
export function BoxesScreen() {
  const { api } = useSession();
  return <BundleList kind="box" q={useQuery('boxes', () => api.boxes(), { ttlMs: 120_000 })} />;
}

export function CoffretScreen({ route, navigation }: Props<'Coffret'>) {
  const { api } = useSession();
  const cart = useCart();
  const toast = useToast();
  const q = useQuery(`coffret:${route.params.slug}`, () => api.coffret(route.params.slug), { ttlMs: 60_000 });
  useEffect(() => { if (q.data) navigation.setOptions({ title: q.data.name }); }, [q.data, navigation]);
  const ajouter = (b: BundleCard) => {
    cart.add({ sku: b.sku, productSlug: b.slug, name: b.name, label: 'Coffret', imageUrl: b.imageUrl, unitPrice: b.price ?? 0 });
    haptic.success(); toast(`${b.name} ajouté au panier`);
  };
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing} footer={q.data ? <Action disabled={!q.data.available || q.data.price === null} onPress={() => ajouter(q.data as BundleCard)}>
    {q.data.available ? `Ajouter au panier · ${fcfa(q.data.price)}` : 'Indisponible'}</Action> : undefined}>
    <Query q={q}>
      {b => <>
        <Photo uri={b.imageUrl} style={{ width: '100%', height: 240, borderRadius: 18 }} />
        <T v="h1" header>{b.name}</T>{b.tagline ? <T>{b.tagline}</T> : null}{b.description ? <T>{b.description}</T> : null}
        <Section title="Contenu du coffret"><Group>{b.fixed.map((c, i) => <Row key={c.sku} icon="gift" title={c.name} subtitle={c.label} value={`× ${c.quantity}`} last={i === b.fixed.length - 1} />)}</Group></Section>
        {!b.available ? <T color={colors.error}>Un des articles du coffret est momentanément épuisé.</T> : null}
      </>}
    </Query>
  </Screen>;
}

export function BoxScreen({ route, navigation }: Props<'Box'>) {
  const { api } = useSession();
  const q = useQuery(`box:${route.params.slug}`, () => api.box(route.params.slug), { ttlMs: 60_000 });
  useEffect(() => { if (q.data) navigation.setOptions({ title: q.data.name }); }, [q.data, navigation]);
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}
    footer={q.data ? <><Action disabled={!q.data.available} onPress={() => navigation.navigate('BoxConfigurator', { slug: q.data?.slug ?? '' })}>
      {q.data.choose ? `Composer ma Box · ${fcfa(q.data.price)}` : `Choisir cette Box · ${fcfa(q.data.price)}`}</Action></> : undefined}>
    <Query q={q}>
      {b => <>
        <Photo uri={b.imageUrl} style={{ width: '100%', height: 240, borderRadius: 18 }} />
        <T v="h1" header>{b.name}</T>{b.tagline ? <T>{b.tagline}</T> : null}{b.description ? <T>{b.description}</T> : null}
        {b.fixed.length ? <Section title="Toujours inclus"><Group>{b.fixed.map((c, i) => <Row key={c.sku} icon="gift" title={c.name} subtitle={c.label} last={i === b.fixed.length - 1} />)}</Group></Section> : null}
        {b.choose ? <T>Vous choisissez {b.choose} article{b.choose > 1 ? 's' : ''} parmi {b.options.length} proposé{b.options.length > 1 ? 's' : ''}.</T> : null}
        <Section title="Abonnement (renouvellement manuel)"><Card>
          {b.formulas.length ? b.formulas.map(f => <Row key={f.id} icon="refresh" title={f.label} subtitle={`Tous les ${f.months} mois · rappel ${f.reminderDays} jours avant`} last />) : <T>Cette Box s’achète à l’unité.</T>}
          <T v="small">Aucun prélèvement automatique : vous réglez vous-même chaque échéance, et vous pouvez suspendre ou résilier à tout moment.</T>
        </Card></Section>
      </>}
    </Query>
  </Screen>;
}

export function BoxConfiguratorScreen({ route, navigation }: Props<'BoxConfigurator'>) {
  const { slug } = route.params;
  const { api } = useSession();
  const cart = useCart();
  const toast = useToast();
  const q = useQuery(`box:${slug}`, () => api.box(slug), { ttlMs: 60_000 });
  const [selection, setSelection] = useState<string[]>([]);
  const [message, setMessage] = useState('');
  const [recipient, setRecipient] = useState('');
  const [verdict, setVerdict] = useState<{ valid: boolean; message: string } | null>(null);
  const b = q.data;
  const n = b?.choose ?? 0;

  useEffect(() => {
    if (!b || !n || selection.length !== n) { setVerdict(null); return; }
    let actif = true;
    api.validateBox(slug, selection).then(v => { if (actif) setVerdict(v); }).catch(() => { if (actif) setVerdict({ valid: false, message: 'Vérification impossible hors connexion.' }); });
    return () => { actif = false; };
  }, [api, slug, selection, b, n]);

  const bascule = (sku: string) => { haptic.select(); setSelection(s => s.includes(sku) ? s.filter(x => x !== sku) : s.length < n ? [...s, sku] : s); };
  const personnalisation = useMemo(() => ({ message: message.trim() || undefined, destinataire: recipient.trim() || undefined }), [message, recipient]);
  const pret = !!b && (n === 0 || (selection.length === n && verdict?.valid === true));
  const ajouter = () => {
    if (!b || !pret) return;
    cart.add({ sku: b.sku, productSlug: b.slug, name: b.name, label: 'Box', imageUrl: b.imageUrl, unitPrice: b.price ?? 0, selection, personalization: personnalisation });
    haptic.success(); toast(`${b.name} ajoutée au panier`); navigation.popTo('Tabs');
  };
  return <Screen footer={b ? <><T v="small" accessibilityLiveRegion="polite" style={{ textAlign: 'center' }}>{n ? `${selection.length} sur ${n} choisi${selection.length > 1 ? 's' : ''}` : 'Box prête'}{verdict && !verdict.valid ? ` — ${verdict.message}` : ''}</T>
      <Action disabled={!pret} onPress={ajouter}>Ajouter au panier · {fcfa(b.price)}</Action>
      {b.formulas.length ? <Action quiet disabled={!pret} onPress={() => navigation.navigate('Subscribe', { slug, selection, message: personnalisation.message, recipient: personnalisation.destinataire })}>S’abonner (renouvellement manuel)</Action> : null}</> : undefined}>
    <T v="h1" header>Composez votre Box</T>
    <Query q={q}>
      {d => <>
        {d.choose ? <T>Choisissez exactement {d.choose} article{d.choose > 1 ? 's' : ''}.</T> : <T>Cette Box a une composition fixe.</T>}
        {d.choose ? <View style={{ gap: 10 }}>{d.options.map(o => { const on = selection.includes(o.sku); return <Card key={o.sku} onPress={o.available ? () => bascule(o.sku) : undefined} label={`${o.name}${on ? ', sélectionné' : ''}`}
          style={on ? { borderColor: colors.gold } : o.available ? undefined : { opacity: 0.5 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><View style={{ flex: 1 }}><T v="h3">{o.name}</T><T v="small">{o.label}{o.available ? '' : ' · épuisé'}</T></View>{on ? <Badge tone="ok">Choisi</Badge> : null}</View></Card>; })}</View> : null}
        <Field label="Message cadeau (facultatif)" value={message} onChangeText={setMessage} maxLength={200} multiline />
        <Field label="Destinataire (facultatif)" value={recipient} onChangeText={setRecipient} maxLength={60} />
      </>}
    </Query>
  </Screen>;
}

export function SubscribeScreen({ route, navigation }: Props<'Subscribe'>) {
  const { slug, selection, message, recipient } = route.params;
  const { api, status } = useSession();
  const toast = useToast();
  const box = useQuery(`box:${slug}`, () => api.box(slug), { ttlMs: 60_000 });
  const addresses = useQuery('addresses', () => api.addresses(), { private: true, enabled: status === 'member' });
  const [formulaId, setFormulaId] = useState(0);
  const [addressId, setAddressId] = useState(0);
  const [operator, setOperator] = useState<Operator>('mtn');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => { if (box.data && !formulaId) setFormulaId(box.data.formulas[0]?.id ?? 0); }, [box.data, formulaId]);
  useEffect(() => { const d = addresses.data?.items.find(a => a.default) ?? addresses.data?.items[0]; if (d && !addressId) setAddressId(d.id); }, [addresses.data, addressId]);

  if (status !== 'member') return <Screen><EmptyState icon="user" title="Connectez-vous pour vous abonner" text="Votre abonnement est rattaché à votre compte pour que vous puissiez le suspendre ou le résilier à tout moment."
    action="Se connecter" onAction={() => navigation.navigate('Login', { redirect: { name: 'Subscribe', params: route.params } })} /></Screen>;

  const souscrire = async () => {
    if (!formulaId) { setError('Choisissez une formule.'); return; }
    if (!addressId) { setError('Ajoutez d’abord une adresse de livraison.'); return; }
    setBusy(true); setError('');
    try {
      const r = await api.subscribe({ formulaId, selection, operator, addressId, personalization: { message, destinataire: recipient } });
      invalidate('subscriptions'); haptic.success(); toast('Abonnement créé : réglez la première échéance.');
      navigation.replace('Payment', { order: r.order, kind: 'subscription' });
    } catch (e) { setError(errorMessage(e)); haptic.error(); } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void souscrire()}>Souscrire et régler la première échéance</Action>}>
    <T v="h1" header>Votre abonnement</T>
    <Query q={box}>{b => <>
      <T>{b.name}{selection.length ? ` · ${selection.length} article${selection.length > 1 ? 's' : ''} choisi${selection.length > 1 ? 's' : ''}` : ''}</T>
      <Section title="Formule"><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{b.formulas.map(f => <Chip key={f.id} label={`${f.label} · ${fcfa(b.price)}`} selected={formulaId === f.id} onPress={() => setFormulaId(f.id)} />)}</View></Section>
    </>}</Query>
    <Section title="Adresse de livraison">
      <Query q={addresses} empty={d => d.items.length === 0 && <EmptyState icon="pin" title="Aucune adresse enregistrée" action="Ajouter une adresse" onAction={() => navigation.navigate('AddressEdit')} />}>
        {d => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{d.items.map(a => <Chip key={a.id} icon="pin" label={`${a.label} · ${a.area}`} selected={addressId === a.id} onPress={() => setAddressId(a.id)} />)}</View>}
      </Query>
    </Section>
    <Section title="Mobile Money"><View style={{ flexDirection: 'row', gap: 8 }}>
      <Chip label="MTN MoMo" selected={operator === 'mtn'} onPress={() => setOperator('mtn')} /><Chip label="Orange Money" selected={operator === 'orange'} onPress={() => setOperator('orange')} /></View></Section>
    {error ? <T color={colors.error} accessibilityLiveRegion="polite">{error}</T> : null}
    <Card><T v="h3">Renouvellement manuel</T><T>Rien n’est prélevé automatiquement. Avant chaque échéance, nous vous envoyons un rappel : vous réglez vous-même, quand vous le souhaitez.</T></Card>
  </Screen>;
}

const STATUT: Record<Subscription['status'], { label: string; tone: 'gold' | 'ok' | 'error' | 'muted' }> = {
  en_attente: { label: 'En attente du premier paiement', tone: 'gold' }, actif: { label: 'Actif', tone: 'ok' }, suspendu: { label: 'Suspendu', tone: 'muted' }, resilie: { label: 'Résilié', tone: 'error' },
};

export function SubscriptionsScreen({ navigation }: Props<'Subscriptions'>) {
  const { api, status } = useSession();
  const q = useQuery('subscriptions', () => api.subscriptions(), { private: true, enabled: status === 'member', ttlMs: 15_000 });
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q} skeleton={<SkeletonList n={2} height={120} />} empty={d => d.items.length === 0 && <EmptyState icon="refresh" title="Aucun abonnement" text="Abonnez-vous à une Box : vous gardez la main, sans prélèvement automatique." action="Voir les Box" onAction={() => navigation.navigate('Boxes')} />}>
      {d => <View style={{ gap: 12 }}>{d.items.map(s => <Card key={s.id} onPress={() => navigation.navigate('Subscription', { id: s.id })} label={`Abonnement ${s.box.name}`}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 8 }}><T v="h3" style={{ flex: 1 }}>{s.box.name}</T><Badge tone={STATUT[s.status].tone}>{STATUT[s.status].label}</Badge></View>
        <T v="small">{s.formula.label}{s.nextDueDate ? ` · prochaine échéance le ${dateFr(s.nextDueDate)}` : ''}</T></Card>)}</View>}
    </Query>
  </Screen>;
}

export function SubscriptionScreen({ route, navigation }: Props<'Subscription'>) {
  const { id } = route.params;
  const { api } = useSession();
  const toast = useToast();
  const confirm = useConfirm();
  const q = useQuery(`subscription:${id}`, () => api.subscription(id), { private: true, ttlMs: 5_000 });
  const [busy, setBusy] = useState('');
  const action = async (nom: string, fn: () => Promise<Subscription>, message: string) => {
    setBusy(nom);
    try { const s = await fn(); q.setData(() => s); invalidate('subscriptions'); toast(message); } catch (e) { toast(errorMessage(e), 'error'); } finally { setBusy(''); }
  };
  const payer = async () => {
    setBusy('pay');
    try {
      const order = await api.paySubscription(id);
      if (order.status === 'pending' && safePaymentUrl(order.paymentUrl)) { await openPayment(order.paymentUrl); }
      navigation.navigate('Payment', { order, kind: 'subscription' });
    } catch (e) { toast(errorMessage(e), 'error'); } finally { setBusy(''); }
  };
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q}>
      {s => <>
        <Badge tone={STATUT[s.status].tone}>{STATUT[s.status].label}</Badge>
        <T v="h1" header>{s.box.name}</T><T>{s.formula.label} · renouvellement manuel</T>
        {s.payable ? <Card style={{ borderColor: colors.gold }}><T v="h3">Une échéance est à régler</T><T>Réglez-la quand vous le souhaitez : rien n’est prélevé sans votre action.</T><Action busy={busy === 'pay'} onPress={() => void payer()}>Régler l’échéance</Action></Card>
          : s.nextDueDate && s.status === 'actif' ? <T v="small">Prochaine échéance le {dateFr(s.nextDueDate)}{s.payableFrom ? ` · réglable dès le ${dateFr(s.payableFrom)}` : ''}.</T> : null}
        <Section title="Livraison"><Card><T v="h3">{s.address.name}</T><T>{s.address.area}, {s.address.zone}</T><T v="small">{s.address.phone}</T></Card></Section>
        {s.installments?.length ? <Section title="Échéances"><Group>{s.installments.map((e, i) => <Row key={e.number} title={`Échéance ${e.number}`} subtitle={dateFr(e.dueDate)} value={e.cancelled ? 'Annulée' : e.paid ? 'Réglée' : 'À régler'}
          onPress={e.orderReference ? () => navigation.navigate('Order', { reference: e.orderReference as string }) : undefined} last={i === (s.installments?.length ?? 0) - 1} />)}</Group></Section> : null}
        <View style={{ gap: 10 }}>
          {s.canSuspend ? <Action quiet busy={busy === 'suspend'} onPress={() => void action('suspend', () => api.suspendSubscription(id), 'Abonnement suspendu : aucune échéance ne sera émise.')}>Suspendre</Action> : null}
          {s.canResume ? <Action quiet busy={busy === 'resume'} onPress={() => void action('resume', () => api.resumeSubscription(id), 'Abonnement repris : réglez l’échéance en cours.')}>Reprendre</Action> : null}
          {s.canCancel ? <Action quiet busy={busy === 'cancel'} onPress={async () => { if (await confirm({ title: 'Résilier l’abonnement ?', message: 'Les échéances à venir seront annulées. Cette action est définitive.', confirm: 'Résilier', cancel: 'Garder', destructive: true })) void action('cancel', () => api.cancelSubscription(id), 'Abonnement résilié.'); }}>Résilier</Action> : null}
        </View>
      </>}
    </Query>
  </Screen>;
}
