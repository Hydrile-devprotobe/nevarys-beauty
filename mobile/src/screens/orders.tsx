// Commandes : historique, détail avec suivi de livraison, annulation, retour/échange, remboursement, assistance, avis, justificatif.
import { useEffect, useState } from 'react';
import { Pressable, View } from 'react-native';
import { errorMessage } from '../errors';
import { dateFr, fcfa } from '../format';
import { haptic } from '../haptics';
import { shareReceipt } from '../receipt';
import { openPayment, safePaymentUrl } from '../payment';
import type { Props } from '../navigation/types';
import { invalidate, useQuery } from '../state/query';
import { readTracked, type TrackedOrder } from '../state/checkoutStore';
import { useSession } from '../state/session';
import { Action, colors, Icon } from '../theme';
import type { OrderDetail, OrderSummary, PaymentStatus, SupportType } from '../types';
import { EmptyState, Query, SkeletonList, useConfirm, useToast } from '../ui/feedback';
import { Badge, Card, Chip, Field, Group, Line, Row, Screen, Section, Stars, T } from '../ui/kit';
import { Stepper } from '../ui/product';

const PAIEMENT: Record<PaymentStatus, { label: string; tone: 'gold' | 'ok' | 'error' | 'muted' }> = {
  pending: { label: 'Paiement en attente', tone: 'gold' }, paid: { label: 'Payée', tone: 'ok' }, failed: { label: 'Paiement refusé', tone: 'error' },
  expired: { label: 'Paiement expiré', tone: 'error' }, review: { label: 'Paiement en vérification', tone: 'muted' },
};
const LOGISTIQUE: Record<string, string> = {
  aucune: 'Non lancée', a_preparer: 'À préparer', en_preparation: 'En préparation', expediee: 'Expédiée', livree: 'Livrée', bloquee: 'Préparation bloquée', retournee: 'Retournée au dépôt',
};
const SAV_STATUT: Record<string, string> = { ouverte: 'Reçue', en_cours: 'En cours de traitement', retour_attendu: 'Retour attendu', retour_recu: 'Retour reçu', cloturee: 'Clôturée', refusee: 'Refusée' };

function etatCommande(o: Pick<OrderSummary, 'status' | 'fulfillment' | 'cancelled'>) {
  if (o.cancelled) return { label: 'Annulée', tone: 'muted' as const };
  if (o.status === 'paid') return { label: LOGISTIQUE[o.fulfillment] ?? 'Payée', tone: 'ok' as const };
  return PAIEMENT[o.status];
}

export function OrdersScreen({ navigation }: Props<'Orders'>) {
  const { api, status } = useSession();
  const q = useQuery('orders', () => api.orders(), { private: true, enabled: status === 'member', ttlMs: 15_000 });
  const [invite, setInvite] = useState<TrackedOrder[]>([]);
  useEffect(() => { if (status !== 'member') void readTracked().then(setInvite); }, [status]);

  if (status !== 'member') return <Screen>
    <T v="h1" header>Suivi de commande</T>
    {invite.length ? <Group>{invite.map((o, i) => <Row key={o.id} icon="receipt" title={o.reference} subtitle={dateFr(new Date(o.savedAt).toISOString())} value={fcfa(o.amount)}
      onPress={() => navigation.navigate('Payment', { order: { id: o.id, reference: o.reference, token: o.token, status: 'pending', amount: o.amount, currency: 'XAF' }, kind: 'order' })} last={i === invite.length - 1} />)}</Group>
      : <EmptyState icon="receipt" title="Aucune commande suivie sur cet appareil" text="Connectez-vous pour retrouver toutes vos commandes, vos reçus et vos retours." />}
    <Action onPress={() => navigation.navigate('Login', { redirect: { name: 'Orders' } })}>Se connecter</Action>
  </Screen>;

  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q} skeleton={<SkeletonList n={4} />}
      empty={d => d.items.length === 0 && <EmptyState icon="receipt" title="Aucune commande pour le moment" text="Vos commandes apparaîtront ici avec leur suivi de livraison." action="Découvrir la boutique" onAction={() => navigation.navigate('Catalog')} />}>
      {d => <View style={{ gap: 12 }}>{d.items.map(o => { const e = etatCommande(o); return <Card key={o.reference} onPress={() => navigation.navigate('Order', { reference: o.reference })} label={`Commande ${o.reference}`}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 8, alignItems: 'center' }}><T v="h3">{o.reference}</T><Badge tone={e.tone}>{e.label}</Badge></View>
        <T v="small">{dateFr(o.date)} · {o.itemCount} article{o.itemCount > 1 ? 's' : ''}{o.digital ? ' · carte cadeau' : ''}</T>
        <T v="price">{fcfa(o.total)}</T></Card>; })}</View>}
    </Query>
  </Screen>;
}

const ETAPES = [{ key: 'a_preparer', label: 'Confirmée' }, { key: 'en_preparation', label: 'En préparation' }, { key: 'expediee', label: 'Expédiée' }, { key: 'livree', label: 'Livrée' }];

function Suivi({ o }: { o: OrderDetail }) {
  const index = ETAPES.findIndex(e => e.key === o.fulfillment);
  if (o.digital || o.status !== 'paid' || o.cancelled) return null;
  return <Card>
    <T v="label">Suivi de livraison</T>
    {ETAPES.map((e, i) => <View key={e.key} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 36 }} accessible accessibilityLabel={`${e.label}${i <= index ? ', étape atteinte' : ', à venir'}`}>
      <View style={{ width: 22, height: 22, borderRadius: 11, alignItems: 'center', justifyContent: 'center', backgroundColor: i <= index ? colors.gold : colors.surface3 }}>{i <= index ? <Icon name="check" size={13} color={colors.onGold} /> : null}</View>
      <T v="h3" color={i <= index ? colors.text : colors.mauve}>{e.label}</T>
    </View>)}
    {o.delivery.carrier ? <T v="small">Transporteur : {o.delivery.carrier}{o.delivery.trackingNumber ? ` · n° ${o.delivery.trackingNumber}` : ''}</T> : null}
    {o.delivery.delay && o.fulfillment !== 'livree' ? <T v="small">Délai estimé : {o.delivery.delay}</T> : null}
    {o.delivery.deliveredAt ? <T v="small">Livrée le {dateFr(o.delivery.deliveredAt)}</T> : null}
  </Card>;
}

export function OrderScreen({ route, navigation }: Props<'Order'>) {
  const { reference } = route.params;
  const { api } = useSession();
  const toast = useToast();
  const confirm = useConfirm();
  const q = useQuery(`order:${reference}`, () => api.order(reference), { private: true, ttlMs: 10_000 });
  const [busy, setBusy] = useState('');
  useEffect(() => { navigation.setOptions({ title: reference }); }, [navigation, reference]);

  const annuler = async (o: OrderDetail) => {
    const ok = await confirm({ title: 'Annuler cette commande ?', message: o.status === 'paid' ? 'Votre paiement sera remboursé par notre équipe selon la procédure indiquée dans l’e-mail de confirmation.' : 'Les articles réservés seront libérés.', confirm: 'Annuler la commande', cancel: 'Garder ma commande', destructive: true });
    if (!ok) return;
    setBusy('cancel');
    try { const r = await api.cancelOrder(reference); q.setData(() => r); invalidate('orders'); toast('Commande annulée'); }
    catch (e) { toast(errorMessage(e), 'error'); } finally { setBusy(''); }
  };
  const recu = async () => {
    setBusy('receipt');
    try { const r = await shareReceipt(api, reference); if (r === 'unavailable') toast('Le partage n’est pas disponible sur cet appareil.', 'error'); }
    catch (e) { toast(errorMessage(e, 'Le justificatif n’a pas pu être téléchargé.'), 'error'); } finally { setBusy(''); }
  };
  const payer = async (o: OrderDetail) => {
    if (!(await openPayment(o.paymentUrl).catch(() => false))) toast('La page de paiement n’est pas disponible.', 'error'); else void q.refetch();
  };

  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q} skeleton={<SkeletonList n={3} height={140} />}>
      {o => { const e = etatCommande(o); return <>
        <View style={{ gap: 6 }}><View style={{ flexDirection: 'row', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}><Badge tone={e.tone}>{e.label}</Badge>{o.digital ? <Badge tone="muted">Carte cadeau</Badge> : null}</View>
          <T v="h1" header>{o.reference}</T><T v="small">Commandée le {dateFr(o.date, true)}</T></View>

        {o.status === 'pending' && !o.cancelled && safePaymentUrl(o.paymentUrl) ? <Action onPress={() => void payer(o)}>Reprendre le paiement</Action> : null}
        <Suivi o={o} />

        <Section title="Articles"><Group>{o.lines.map((l, i) => <View key={l.sku} style={{ gap: 4 }}>
          <Row title={`${l.name}${l.quantity > 1 ? ` × ${l.quantity}` : ''}`} subtitle={l.label + (l.selection.length ? ` · ${l.selection.join(', ')}` : '')} value={fcfa(l.total)} last={i === o.lines.length - 1 && !l.canReview && !l.review} />
          {l.canReview ? <View style={{ paddingHorizontal: 16, paddingBottom: 12 }}><Action quiet onPress={() => navigation.navigate('Review', { reference, sku: l.sku, name: l.name })}>Donner mon avis</Action></View> : null}
          {l.review ? <View style={{ paddingHorizontal: 16, paddingBottom: 12, flexDirection: 'row', gap: 8, alignItems: 'center' }}><Stars value={l.review.rating} /><T v="small">{l.review.status === 'publie' ? 'Avis publié' : 'Avis en modération'}</T></View> : null}
        </View>)}</Group></Section>

        <Section title="Montants"><Card style={{ gap: 10 }}>
          <Line label="Sous-total" value={fcfa(o.amounts.subtotal)} />
          {o.amounts.discount ? <Line label={`Remise${o.amounts.promoCode ? ` (${o.amounts.promoCode})` : ''}`} value={`− ${fcfa(o.amounts.discount)}`} tone="ok" /> : null}
          {!o.digital ? <Line label="Livraison" value={fcfa(o.amounts.deliveryFee)} /> : null}
          {o.amounts.giftCard ? <Line label="Carte cadeau" value={`− ${fcfa(o.amounts.giftCard)}`} tone="ok" /> : null}
          <Line strong label="Payé par Mobile Money" value={fcfa(o.amounts.paidByMobileMoney)} />
        </Card></Section>

        {!o.digital ? <Section title="Livraison"><Card>
          <T v="h3">{o.delivery.name}</T><T>{o.delivery.area}, {o.delivery.zone}</T>{o.delivery.landmark ? <T v="small">{o.delivery.landmark}</T> : null}<T v="small">{o.delivery.phone}</T></Card></Section> : null}

        {o.giftCards.length ? <Section title="Cartes cadeaux achetées"><Group>{o.giftCards.map((c, i) => <Row key={c.reference} icon="gift" title={c.reference} subtitle={`Code se terminant par ${c.codeEnd}`} value={fcfa(c.balance)}
          onPress={() => navigation.navigate('GiftCard', { reference: c.reference })} last={i === o.giftCards.length - 1} />)}</Group></Section> : null}

        {o.refunds.length || o.refundDue ? <Section title="Remboursements"><Group>
          {o.refunds.map((r, i) => <Row key={i} title={fcfa(r.amount)} subtitle={dateFr(r.date)} value={r.status === 'execute' ? 'Effectué' : r.status === 'echoue' ? 'Échoué' : 'En cours'} last={i === o.refunds.length - 1 && !o.refundDue} />)}
          {o.refundDue ? <Row title="Reste à rembourser" value={fcfa(o.refundDue)} last /> : null}</Group>
          <T v="small">Les remboursements sont traités manuellement par notre équipe et tracés ; aucun prélèvement automatique n’est effectué.</T></Section> : null}

        {o.requests.length ? <Section title="Mes demandes"><Group>{o.requests.map((r, i) => <Row key={r.number} icon="message" title={r.number} subtitle={SAV_STATUT[r.status] ?? r.status} value={dateFr(r.date)} last={i === o.requests.length - 1} />)}</Group></Section> : null}

        <Section title="Actions"><View style={{ gap: 10 }}>
          {o.receiptAvailable ? <Action quiet busy={busy === 'receipt'} onPress={() => void recu()}>Télécharger le justificatif (PDF)</Action> : null}
          {o.canCancel ? <Action quiet busy={busy === 'cancel'} onPress={() => void annuler(o)}>Annuler la commande</Action> : o.cancelReason && !o.cancelled ? <T v="small">{o.cancelReason}</T> : null}
          {o.canReturn ? <Action quiet onPress={() => navigation.navigate('Return', { reference })}>Retour ou échange</Action> : o.returnReason && o.status === 'paid' && !o.cancelled ? <T v="small">{o.returnReason}</T> : null}
          {o.status === 'paid' ? <Action quiet onPress={() => navigation.navigate('Support', { reference })}>Un problème avec cette commande ?</Action> : null}
        </View></Section>
      </>; }}
    </Query>
  </Screen>;
}

export function ReturnScreen({ route, navigation }: Props<'Return'>) {
  const { reference } = route.params;
  const { api } = useSession();
  const toast = useToast();
  const q = useQuery(`order:${reference}`, () => api.order(reference), { private: true });
  const [type, setType] = useState<'retour' | 'echange'>('retour');
  const [qty, setQty] = useState<Record<string, number>>({});
  const [reason, setReason] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const items = Object.entries(qty).filter(([, n]) => n > 0);
  const envoyer = async () => {
    if (!items.length) { setError('Choisissez au moins un article.'); return; }
    if (!reason) { setError('Indiquez le motif du retour.'); return; }
    setBusy(true); setError('');
    try {
      const r = await api.returnItems(reference, { type, message: message.trim(), items: items.map(([sku, quantity]) => ({ sku, quantity, reason })) });
      invalidate('order'); haptic.success(); toast(`Demande ${r.number} enregistrée`); navigation.goBack();
    } catch (e) { setError(errorMessage(e)); haptic.error(); } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void envoyer()}>Envoyer ma demande</Action>}>
    <T v="h1" header>Retour ou échange</T>
    <Query q={q}>
      {d => <>
        <View style={{ flexDirection: 'row', gap: 8 }}><Chip label="Retour" selected={type === 'retour'} onPress={() => setType('retour')} /><Chip label="Échange" selected={type === 'echange'} onPress={() => setType('echange')} /></View>
        <Section title="Articles concernés">{d.lines.filter(l => l.returnableQuantity > 0).map(l => <Card key={l.sku}>
          <T v="h3">{l.name}</T><T v="small">{l.label} · {l.returnableQuantity} retournable{l.returnableQuantity > 1 ? 's' : ''}</T>
          <Stepper value={qty[l.sku] ?? 0} min={0} max={l.returnableQuantity} label={l.name} onChange={n => setQty(s => ({ ...s, [l.sku]: n }))} /></Card>)}
          {!d.lines.some(l => l.returnableQuantity > 0) ? <T>Tous les articles de cette commande ont déjà fait l’objet d’une demande.</T> : null}</Section>
        <Section title="Motif"><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
          {d.returnReasons.map(m => <Chip key={m.code} label={m.label} selected={reason === m.code} onPress={() => setReason(m.code)} />)}</View></Section>
        <Field label="Commentaire (facultatif)" value={message} onChangeText={setMessage} multiline maxLength={1000} />
        {error ? <T color={colors.error} accessibilityLiveRegion="polite">{error}</T> : null}
        <T v="small">Notre équipe vous répond sous 24 heures ouvrées. Aucun remboursement n’est déclenché automatiquement.</T>
      </>}
    </Query>
  </Screen>;
}

export function SupportScreen({ route, navigation }: Props<'Support'>) {
  const { reference } = route.params;
  const { api } = useSession();
  const toast = useToast();
  const [type, setType] = useState<SupportType>('livraison');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const types: { key: SupportType; label: string }[] = [{ key: 'livraison', label: 'Problème de livraison' }, { key: 'produit', label: 'Produit endommagé ou non conforme' }, { key: 'autre', label: 'Autre question' }];
  const envoyer = async () => {
    if (message.trim().length < 5) { setError('Expliquez brièvement votre demande.'); return; }
    setBusy(true); setError('');
    try { const r = await api.support(reference, type, message.trim()); invalidate('order'); toast(`Demande ${r.number} enregistrée`); navigation.goBack(); }
    catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  const demandeRemboursement = async () => {
    if (message.trim().length < 5) { setError('Expliquez brièvement votre demande de remboursement.'); return; }
    setBusy(true); setError('');
    try { const r = await api.requestRefund(reference, message.trim()); invalidate('order'); toast(`Demande ${r.number} enregistrée`); navigation.goBack(); }
    catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  return <Screen footer={<><Action busy={busy} onPress={() => void envoyer()}>Envoyer</Action><Action quiet disabled={busy} onPress={() => void demandeRemboursement()}>Demander un remboursement</Action></>}>
    <T v="h1" header>Besoin d’aide ?</T>
    <T>Commande {reference}. Choisissez le sujet puis décrivez la situation.</T>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{types.map(t => <Chip key={t.key} label={t.label} selected={type === t.key} onPress={() => setType(t.key)} />)}</View>
    <Field label="Votre message" value={message} onChangeText={setMessage} multiline maxLength={1000} error={error} />
    <T v="small">Réponse sous 24 heures ouvrées. Les remboursements sont traités manuellement et tracés.</T>
  </Screen>;
}

export function ReviewScreen({ route, navigation }: Props<'Review'>) {
  const { reference, sku, name } = route.params;
  const { api } = useSession();
  const toast = useToast();
  const [rating, setRating] = useState(0);
  const [title, setTitle] = useState('');
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const envoyer = async () => {
    if (!rating) { setError('Choisissez une note de 1 à 5.'); return; }
    setBusy(true); setError('');
    try { await api.review(reference, sku, rating, title.trim(), text.trim()); invalidate('order'); invalidate('product:'); haptic.success(); toast('Merci ! Votre avis sera publié après modération.'); navigation.goBack(); }
    catch (e) { setError(errorMessage(e)); haptic.error(); } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void envoyer()}>Publier mon avis</Action>}>
    <T v="h1" header>Votre avis</T><T>{name}</T>
    <View style={{ flexDirection: 'row', gap: 4 }} accessibilityRole="radiogroup">
      {[1, 2, 3, 4, 5].map(n => <Pressable key={n} accessibilityRole="radio" accessibilityState={{ selected: rating === n }} accessibilityLabel={`${n} étoile${n > 1 ? 's' : ''}`}
        hitSlop={4} onPress={() => { setRating(n); haptic.select(); }} style={{ width: 52, height: 52, alignItems: 'center', justifyContent: 'center' }}>
        <Icon name="star" size={34} color={colors.gold} filled={n <= rating} /></Pressable>)}</View>
    <Field label="Titre (facultatif)" value={title} onChangeText={setTitle} maxLength={80} />
    <Field label="Votre avis" value={text} onChangeText={setText} multiline maxLength={1500} />
    {error ? <T color={colors.error} accessibilityLiveRegion="polite">{error}</T> : null}
    <T v="small">Votre avis est lié à un achat vérifié et publié sous « Prénom N. » après modération.</T>
  </Screen>;
}
