// Achat : sac (codes promo et carte cadeau, devis serveur), commande (adresse, opérateur Mobile Money), suivi du paiement.
import { randomUUID } from 'expo-crypto';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Linking, View } from 'react-native';
import { termsUrl } from '../config';
import { toQuoteLines } from '../cartLogic';
import { delais } from '../delais';
import { errorMessage } from '../errors';
import { emailValide, fcfa, phoneE164 } from '../format';
import { haptic } from '../haptics';
import { ApiError } from '../http';
import { useNav } from '../navigation/auth';
import type { Props } from '../navigation/types';
import { openPayment, safePaymentUrl } from '../payment';
import { useCart } from '../state/cart';
import { invalidate } from '../state/query';
import { clearAttempt, readAttempt, track, writeAttempt, type Attempt } from '../state/checkoutStore';
import { useQuery } from '../state/query';
import { useQuote } from '../state/quote';
import { useSession } from '../state/session';
import { Action, colors, Icon, rayons } from '../theme';
import type { CheckoutRequest, Operator, OrderRef, PaymentStatus, Quote } from '../types';
import { EmptyState, ErrorLine, Skeleton, useToast } from '../ui/feedback';
import { Bascule, Card, Chip, Choix, Field, Group, Line, Photo, Row, Screen, Section, T } from '../ui/kit';
import { Stepper } from '../ui/product';

// --- Sac -------------------------------------------------------------------------------------------------------------
function QuoteSummary({ quote, indicative }: { quote: Quote | null; indicative: number }) {
  return <Card style={{ gap: 10 }}>
    <Line label="Sous-total" value={fcfa(quote?.subtotal ?? indicative)} />
    {quote?.promotions.map((p, i) => <Line key={i} label={p.name} value={`− ${fcfa(p.amount)}`} tone="ok" />)}
    {quote && quote.giftCard && quote.giftCard.applied > 0 ? <Line label="Carte cadeau" value={`− ${fcfa(quote.giftCard.applied)}`} tone="ok" /> : null}
    {quote && quote.deliveryFee !== null ? <Line label="Livraison" sub={quote.deliveryDelay ?? undefined} value={fcfa(quote.deliveryFee)} /> : null}
    <View style={{ height: 1, backgroundColor: colors.border }} />
    <Line strong label={quote?.deliveryFee !== null && quote?.deliveryFee !== undefined ? 'Total à payer' : 'Total (hors livraison)'} value={fcfa(quote ? quote.total : indicative)} />
    {quote?.paidInFull ? <T v="small" color={colors.ok}>Intégralement réglé par votre carte cadeau : aucun paiement Mobile Money.</T> : null}
  </Card>;
}

export function CartScreen() {
  const nav = useNav();
  const cart = useCart();
  const { quote, loading, error, refresh } = useQuote();
  const [promo, setPromo] = useState(cart.cart.promoCode);
  const [card, setCard] = useState('');
  const empty = cart.cart.lines.length === 0;
  const promoApplied = !!cart.cart.promoCode && promo === cart.cart.promoCode && !!quote && !quote.promoError && quote.discount > 0;

  if (empty) return <Screen><EmptyState icon="bag" title="Votre sac est vide" text="Parfums, brumes et déodorants vous attendent en boutique."
    action="Découvrir la boutique" onAction={() => nav.navigate('Tabs', { screen: 'Shop' })} /></Screen>;

  const erreurs = new Map((quote?.lines ?? []).map(l => [l.sku, l.error]));
  const libelle = (e: string | null | undefined) => e === 'insufficient_stock' ? 'Stock insuffisant pour cette quantité.' : e === 'unavailable' ? 'Cet article n’est plus en vente.'
    : e === 'selection' ? 'Sélection de la Box invalide.' : e ? 'Cet article ne peut pas être commandé.' : '';
  return <Screen onRefresh={refresh} refreshing={loading}
    footer={<>{error ? <ErrorLine error={error} onRetry={refresh} /> : null}
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline' }}><T v="h3">{quote ? 'Total hors livraison' : 'Sous-total indicatif'}</T>
        <T v="total" accessibilityLiveRegion="polite">{fcfa(quote ? quote.total : cart.subtotal)}</T></View>
      <Action disabled={!quote || quote.blocking} onPress={() => nav.navigate('Checkout')}>Passer à la livraison</Action></>}>
    <T v="h1" header>Votre sac</T>
    {cart.cart.lines.map(l => <Card key={l.key}>
      <View style={{ flexDirection: 'row', gap: 12 }}>
        <Photo uri={l.imageUrl} style={{ width: 72, height: 72, borderRadius: rayons.m }} />
        <View style={{ flex: 1, gap: 2 }}>
          <T v="h3" numberOfLines={2}>{l.name}</T>
          <T v="small">{l.label}{l.selection.length ? ` · ${l.selection.length} article${l.selection.length > 1 ? 's' : ''} choisi${l.selection.length > 1 ? 's' : ''}` : ''}</T>
          <T v="price">{fcfa(l.unitPrice * l.quantity)}</T>
        </View>
      </View>
      {erreurs.get(l.sku) ? <T v="small" color={colors.error} accessibilityLiveRegion="polite">{libelle(erreurs.get(l.sku))}</T> : null}
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
        {l.selection.length ? <T v="small">Quantité : 1 (Box configurée)</T> : <Stepper value={l.quantity} min={0} max={10} label={l.name} onChange={n => cart.setQty(l.key, n)} />}
        <Action quiet label={`Retirer ${l.name} du sac`} onPress={() => { cart.remove(l.key); haptic.select(); }}>Retirer</Action>
      </View>
    </Card>)}

    <Section title="Code promotionnel">
      <Field label="Code" value={promo} onChangeText={setPromo} autoCapitalize="characters" autoCorrect={false} returnKeyType="done" onSubmitEditing={() => cart.setPromo(promo)}
        action={{ label: promoApplied ? 'Appliqué' : 'Appliquer', onPress: () => cart.setPromo(promo), disabled: promoApplied }}
        error={quote?.promoError ?? undefined} hint={promoApplied ? `Remise appliquée : − ${fcfa(quote?.discount ?? 0)}` : undefined} />
    </Section>
    <Section title="Carte cadeau">
      <Field label="Code de la carte" value={card} onChangeText={setCard} autoCapitalize="characters" autoCorrect={false} secret returnKeyType="done" onSubmitEditing={() => cart.setGiftCard(card)}
        action={{ label: cart.cart.giftCardCode && card === cart.cart.giftCardCode ? 'Retirer' : 'Appliquer', onPress: () => { if (cart.cart.giftCardCode && card === cart.cart.giftCardCode) { setCard(''); cart.setGiftCard(''); } else cart.setGiftCard(card); } }}
        error={quote?.giftCard?.error ?? undefined} hint={quote?.giftCard && !quote.giftCard.error ? `Solde utilisable : ${fcfa(quote.giftCard.balance)}` : 'Le code n’est pas conservé sur cet appareil.'} />
    </Section>
    <QuoteSummary quote={quote} indicative={cart.subtotal} />
    {quote && quote.blocking ? <T color={colors.error}>Corrigez les articles signalés pour continuer.</T> : null}
  </Screen>;
}

// --- Commande -----------------------------------------------------------------------------------------------------------
export function CheckoutScreen({ navigation }: Props<'Checkout'>) {
  const { api, status, customer } = useSession();
  const cart = useCart();
  const zones = useQuery('zones', () => api.zones(), { ttlMs: 300_000 });
  const addresses = useQuery('addresses', () => api.addresses(), { private: true, enabled: status === 'member', ttlMs: 30_000 });
  const [zoneId, setZoneId] = useState('');
  const [operator, setOperator] = useState<Operator>('mtn');
  const [form, setForm] = useState({ name: customer?.displayName ?? '', phone: customer?.phone ?? '', area: '', landmark: '', email: customer?.email ?? '' });
  const [terms, setTerms] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [pending, setPending] = useState<Attempt | null>(null);
  const { quote, error: devisErreur, refresh } = useQuote(zoneId || undefined, form.email);
  const set = (k: keyof typeof form) => (v: string) => setForm(f => ({ ...f, [k]: v }));
  const zone = zones.data?.zones.find(z => z.id === zoneId);

  useEffect(() => { void readAttempt().then(setPending); }, []);
  useEffect(() => { if (!cart.cart.lines.length && !pending && !busy) navigation.goBack(); }, [cart.cart.lines.length, pending, busy, navigation]);

  const choisirAdresse = (id: number) => {
    const a = addresses.data?.items.find(x => x.id === id);
    if (!a) return;
    setZoneId(a.zoneId);
    setForm(f => ({ ...f, name: a.fullName, phone: a.phone, area: a.area, landmark: a.landmark }));
    haptic.select();
  };

  const envoyer = useCallback(async (attempt: Attempt) => {
    setBusy(true); setError('');
    try {
      const order = await api.checkout(attempt.request, attempt.key);
      await clearAttempt(); setPending(null);
      if (status !== 'member') await track(order);
      cart.stash();
      invalidate('orders');
      haptic.success();
      navigation.replace('Payment', { order, kind: 'order' });
    } catch (e) {
      if (e instanceof ApiError && (e.status === 409 || e.status === 422)) {
        // Refus métier : rien n'a été débité ; on libère la clé et on laisse corriger.
        await clearAttempt(); setPending(null);
        if (e.code === 'promo') cart.setPromo('');
        if (e.code === 'carte') cart.setGiftCard('');
        if (quote) cart.syncPrices(quote.lines);
        setError(errorMessage(e)); refresh(); haptic.error();
        const fields = Object.fromEntries(e.fields.map(f => [f, errorMessage(e)]));
        setErrors(fields);
      } else {
        // Réponse incertaine : la tentative est conservée, le rejeu retrouvera la même commande (aucun second paiement).
        setPending(attempt);
        setError('La connexion a été interrompue pendant l’envoi. Touchez « Vérifier la tentative » : rien ne sera débité deux fois.');
      }
    } finally { setBusy(false); }
  }, [api, cart, navigation, refresh, status]);

  const payer = async () => {
    const e: Record<string, string> = {};
    const tel = phoneE164(form.phone);
    if (!zone) e.zone = 'Choisissez votre ville de livraison.';
    if (form.name.trim().length < 2) e.name = 'Indiquez le nom du destinataire.';
    if (!tel) e.phone = 'Numéro camerounais attendu, par exemple 6 99 00 00 00.';
    if (!form.area.trim()) e.area = 'Indiquez votre quartier.';
    if (!emailValide(form.email)) e.email = 'Saisissez une adresse e-mail valide pour le reçu.';
    if (!terms) e.terms = 'Acceptez les conditions de vente.';
    setErrors(e); setError('');
    if (Object.keys(e).length || !zone || !tel || !quote) return;
    if (quote.blocking) { setError('Un article de votre sac n’est plus disponible pour cette livraison.'); return; }
    const request: CheckoutRequest = {
      lines: toQuoteLines(cart.cart).map((l, i) => ({ ...l, expectedUnitAmount: cart.cart.lines[i].unitPrice })),
      customer: { name: form.name.trim(), phone: tel, area: form.area.trim(), landmark: form.landmark.trim(), email: form.email.trim().toLowerCase() },
      country: 'CM', currency: 'XAF', zoneId: zone.id, operator, expectedAmount: quote.total, acceptedTerms: true,
      promoCode: cart.cart.promoCode && !quote.promoError ? cart.cart.promoCode : undefined, giftCardCode: cart.cart.giftCardCode && !quote.giftCard?.error ? cart.cart.giftCardCode : undefined,
    };
    const attempt: Attempt = { key: randomUUID(), request, savedAt: Date.now() };
    await writeAttempt(attempt).catch(() => undefined);
    await envoyer(attempt);
  };

  return <Screen footer={<>
      {devisErreur ? <ErrorLine error={devisErreur} onRetry={refresh} /> : null}
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline' }}>
        <T v="h3">Total</T><T v="total" accessibilityLiveRegion="polite">{quote ? fcfa(quote.total) : '—'}</T></View>
      <Action busy={busy} disabled={!quote} onPress={() => void payer()}>{quote?.paidInFull ? 'Valider avec ma carte cadeau' : 'Payer par Mobile Money'}</Action></>}>
    <T v="h1" header>Livraison et paiement</T>
    {pending ? <Card style={{ borderColor: colors.gold }}>
      <T v="h3">Une tentative est en cours de vérification</T>
      <T>Votre dernière demande n’a pas reçu de réponse. Vérifiez-la avant d’en refaire une autre : aucun second paiement ne sera créé.</T>
      <Action busy={busy} onPress={() => void envoyer(pending)}>Vérifier la tentative</Action></Card> : null}
    {error ? <Card style={{ borderColor: colors.error }}><T color={colors.error} accessibilityLiveRegion="polite">{error}</T></Card> : null}

    {addresses.data?.items.length ? <Section title="Mes adresses"><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      {addresses.data.items.map(a => <Chip key={a.id} icon="pin" label={`${a.label} · ${a.area}`} onPress={() => choisirAdresse(a.id)} />)}</View></Section> : null}

    <Section title="Ville de livraison">
      {zones.data ? <Choix label="Ville de livraison">
        {zones.data.zones.map(z => <Chip key={z.id} label={`${z.label} · ${fcfa(z.fee)}`} selected={z.id === zoneId} onPress={() => { setZoneId(z.id); setForm(f => ({ ...f, area: '' })); }} />)}</Choix>
        : zones.error ? <ErrorLine error={zones.error} onRetry={() => void zones.refetch()} /> : <Skeleton height={44} />}
      {zone?.delay ? <T v="small">Délai estimé : {zone.delay}</T> : null}
      {errors.zone ? <T v="small" color={colors.error}>{errors.zone}</T> : null}
    </Section>
    {zone?.areas.length ? <Section title="Quartier"><Choix label="Quartier">
      {zone.areas.map(a => <Chip key={a} label={a} selected={form.area === a} onPress={() => set('area')(a)} />)}</Choix>
      {errors.area ? <T v="small" color={colors.error}>{errors.area}</T> : null}</Section>
      : <Field label="Quartier" value={form.area} onChangeText={set('area')} error={errors.area} />}
    <Field label="Repère (facultatif)" value={form.landmark} onChangeText={set('landmark')} hint="Par exemple : près de la pharmacie." />
    <Field label="Nom du destinataire" value={form.name} onChangeText={set('name')} autoComplete="name" textContentType="name" error={errors.name} />
    <Field label="Téléphone de livraison" value={form.phone} onChangeText={set('phone')} keyboardType="phone-pad" autoComplete="tel" textContentType="telephoneNumber" error={errors.phone} />
    <Field label="E-mail pour le reçu" value={form.email} onChangeText={set('email')} autoCapitalize="none" keyboardType="email-address" autoComplete="email" textContentType="emailAddress" error={errors.email} />

    {!quote?.paidInFull ? <Section title="Mobile Money"><Choix label="Opérateur Mobile Money">
      <Chip label="MTN MoMo" selected={operator === 'mtn'} onPress={() => setOperator('mtn')} />
      <Chip label="Orange Money" selected={operator === 'orange'} onPress={() => setOperator('orange')} /></Choix>
      <T v="small">Vous validez la demande sur votre téléphone. NÉVARYS ne vous demande jamais votre code secret.</T></Section> : null}

    <Card>
      <Bascule label="J’accepte les conditions de vente et de retour." value={terms} onChange={setTerms} />
      {errors.terms ? <T v="small" color={colors.error}>{errors.terms}</T> : null}
      {termsUrl ? <Action quiet onPress={() => void Linking.openURL(termsUrl as string)}>Lire les conditions</Action> : null}
    </Card>
    {quote || devisErreur ? <QuoteSummary quote={quote} indicative={cart.subtotal} /> : <Skeleton height={140} />}
  </Screen>;
}

// --- Suivi du paiement -------------------------------------------------------------------------------------------------
const LIVRAISON: Record<string, string | undefined> = { preparing: 'En préparation', shipped: 'Expédiée', delivered: 'Livrée', returned: 'Retournée au dépôt' };
const LABELS: Record<PaymentStatus, { title: string; help: string; tone: 'gold' | 'ok' | 'error' | 'muted' }> = {
  pending: { title: 'Paiement en attente', help: 'Validez la demande sur votre téléphone. Vos articles restent réservés pendant la vérification.', tone: 'gold' },
  paid: { title: 'Paiement confirmé', help: 'Le paiement a été vérifié par NÉVARYS. Un reçu vous est envoyé par e-mail.', tone: 'ok' },
  failed: { title: 'Paiement refusé', help: 'L’opérateur n’a pas validé le paiement. Vos articles ne sont plus réservés.', tone: 'error' },
  expired: { title: 'Paiement expiré', help: 'Le délai de validation est dépassé. Aucun paiement n’a été confirmé.', tone: 'error' },
  review: { title: 'Paiement en cours de vérification', help: 'Notre équipe vérifie ce paiement avec le prestataire. Ne refaites pas de paiement.', tone: 'muted' },
};
const POLL_MAX = 12;

export function PaymentScreen({ route, navigation }: Props<'Payment'>) {
  const { api, status: session } = useSession();
  const cart = useCart();
  const toast = useToast();
  const [order, setOrder] = useState<OrderRef>(route.params.order);
  const [checking, setChecking] = useState(false);
  const [message, setMessage] = useState('');
  const essais = useRef(0);
  const dernier = useRef<PaymentStatus>(order.status);

  const verifier = useCallback(async () => {
    setChecking(true); setMessage('');
    try {
      const frais = order.token ? await api.trackOrder(order.id, order.token) : order;
      setOrder(o => ({ ...frais, token: o.token }));
    } catch (e) { setMessage(errorMessage(e, 'Le statut n’a pas pu être vérifié. Réessayez.')); } finally { setChecking(false); }
  }, [api, order]);

  useEffect(() => {
    if (dernier.current === order.status) return;
    dernier.current = order.status;
    invalidate('order');
    if (order.status === 'paid') { haptic.success(); toast('Paiement confirmé. Merci !'); } else if (order.status === 'failed' || order.status === 'expired') { haptic.error(); void cart.restoreStash(); }
  }, [order.status, toast, cart]);

  useEffect(() => {
    if (order.status !== 'pending' && order.status !== 'review') return;
    const t = setInterval(() => { if (essais.current++ < POLL_MAX) void verifier(); }, delais.verification);
    const s = AppState.addEventListener('change', e => { if (e === 'active') void verifier(); });
    return () => { clearInterval(t); s.remove(); };
  }, [order.status, verifier]);

  const info = LABELS[order.status];
  const reprendre = async () => {
    if (!(await openPayment(order.paymentUrl).catch(() => false))) setMessage('La page de paiement n’est pas disponible. Vérifiez le statut ou contactez le service client.');
    else void verifier();
  };
  const livraison = LIVRAISON[order.fulfillment ?? ''];
  const sansPaiement = order.amount === 0 && order.status === 'paid';
  return <Screen footer={<>
    {order.status === 'pending' && safePaymentUrl(order.paymentUrl) ? <Action onPress={() => void reprendre()}>Payer par Mobile Money</Action> : null}
    {order.status === 'failed' || order.status === 'expired' ? <Action onPress={() => navigation.replace('Checkout')}>Réessayer ma commande</Action> : null}
    {order.status === 'paid' && session === 'member' ? <Action onPress={() => navigation.replace('Order', { reference: order.reference })}>Voir ma commande</Action> : null}
    {order.status === 'paid' ? null : <Action quiet busy={checking} onPress={() => void verifier()}>Vérifier le paiement</Action>}
    <Action quiet onPress={() => navigation.popTo('Tabs')}>Retour à l’accueil</Action></>}>
    <View style={{ alignItems: 'center', gap: 10, paddingVertical: 12 }} accessibilityLiveRegion="polite">
      <View style={{ width: 72, height: 72, borderRadius: 36, backgroundColor: colors.imperial, borderWidth: 1, borderColor: colors.border, alignItems: 'center', justifyContent: 'center' }}>
        <Icon name={order.status === 'paid' ? 'check' : order.status === 'failed' || order.status === 'expired' ? 'close' : 'clock'} size={32} color={info.tone === 'ok' ? colors.ok : info.tone === 'error' ? colors.error : colors.gold} /></View>
      <T v="h1" header style={{ textAlign: 'center' }}>{sansPaiement ? 'Commande réglée par carte cadeau' : info.title}</T>
      <T style={{ textAlign: 'center' }}>{info.help}</T>
    </View>
    <Group>
      <Row title="Référence" value={order.reference} /><Row title="Montant" value={fcfa(order.amount)} last={!livraison} />
      {livraison ? <Row title="Livraison" value={livraison} last /> : null}
    </Group>
    {message ? <T color={colors.error} accessibilityLiveRegion="polite">{message}</T> : null}
    <T v="small">Le paiement est confirmé uniquement lorsque NÉVARYS l’a vérifié auprès du prestataire. Conservez la référence {order.reference}.</T>
  </Screen>;
}
