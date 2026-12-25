// NÉVARYS PRIVILÈGE : points, niveaux VIP, récompenses, historique, parrainage, cartes cadeaux.
import * as Clipboard from 'expo-clipboard';
import { randomUUID } from 'expo-crypto';
import { useRef, useState } from 'react';
import { Share, View } from 'react-native';
import { errorMessage } from '../errors';
import { dateFr, fcfa, pluriel } from '../format';
import { haptic } from '../haptics';
import type { Props } from '../navigation/types';
import { invalidate, useQuery } from '../state/query';
import { useSession } from '../state/session';
import { useNav } from '../navigation/auth';
import { Action, Appear, colors } from '../theme';
import { EmptyState, Query, SkeletonList, useToast } from '../ui/feedback';
import { Badge, Card, Chip, Choix, Field, Group, Row, Screen, Section, T } from '../ui/kit';

function Guest({ icon, title, text }: { icon: 'crown' | 'gift' | 'user'; title: string; text: string }) {
  const nav = useNav();
  return <Screen><EmptyState icon={icon} title={title} text={text} action="Se connecter ou créer un compte" onAction={() => nav.navigate('Login', { reason: text })} /></Screen>;
}

function Progress({ value, label }: { value: number; label: string }) {
  return <View accessible accessibilityRole="progressbar" accessibilityLabel={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(value)}
    style={{ height: 10, borderRadius: 5, backgroundColor: colors.surface3, overflow: 'hidden' }}>
    <View style={{ width: `${Math.max(2, Math.min(100, value))}%`, height: '100%', backgroundColor: colors.gold }} /></View>;
}

export function ClubScreen() {
  const nav = useNav();
  const { api, status } = useSession();
  const q = useQuery('loyalty', () => api.loyalty(), { private: true, enabled: status === 'member', ttlMs: 20_000 });
  if (status !== 'member') return <Guest icon="crown" title="NÉVARYS PRIVILÈGE" text="Cumulez des points à chaque achat, montez de niveau et débloquez des récompenses." />;
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing} gap={20}>
    <Query q={q} skeleton={<SkeletonList n={3} height={140} />}>
      {l => !l.open ? <EmptyState icon="crown" title="Le programme ouvre bientôt" text="NÉVARYS PRIVILÈGE n’est pas encore ouvert. Vos achats seront pris en compte dès son lancement." /> : <>
        <Appear><Card style={{ borderColor: colors.borderStrong, gap: 10 }}>
          <T v="label">Niveau {l.level.label}</T>
          <T v="display" accessibilityLabel={`${l.balance} points`}>{l.balance} <T v="h3">points</T></T>
          <T>Valeur : {fcfa(l.balanceValue)}</T>
          {l.level.next ? <><Progress value={l.level.progress} label={`Progression vers le niveau ${l.level.next}`} />
            <T v="small">Encore {fcfa(l.level.remaining)} d’achats sur 12 mois pour atteindre le niveau suivant.</T></> : <T v="small">Vous avez atteint le plus haut niveau. Merci de votre fidélité.</T>}
          {l.expiringSoon.points > 0 ? <Badge tone="error">{pluriel(l.expiringSoon.points, 'point')} expire{l.expiringSoon.points > 1 ? 'nt' : ''} le {dateFr(l.expiringSoon.date)}</Badge> : null}
        </Card></Appear>
        <Group>
          <Row icon="gift" title="Récompenses" subtitle={`${l.rewards.length} disponible${l.rewards.length > 1 ? 's' : ''}`} onPress={() => nav.navigate('Rewards')} />
          <Row icon="crown" title="Niveaux VIP" subtitle="Seuils et avantages" onPress={() => nav.navigate('Levels')} />
          <Row icon="clock" title="Historique des points" onPress={() => nav.navigate('LoyaltyHistory')} />
          <Row icon="user" title="Parrainage" subtitle="Invitez vos proches" onPress={() => nav.navigate('Referral')} />
          <Row icon="gift" title="Cartes cadeaux" onPress={() => nav.navigate('GiftCards')} last />
        </Group>
        <Section title="Comment ça marche"><Card>
          <T>1 point pour {fcfa(l.rules.fcfaPerPoint)} d’achats. 1 point = {fcfa(l.rules.pointValue)}.</T>
          <T v="small">Les points sont valables {l.rules.validityMonths} mois. Échange à partir de {l.rules.minimumRedeem} points.</T></Card></Section>
      </>}
    </Query>
  </Screen>;
}

export function RewardsScreen() {
  const { api } = useSession();
  const toast = useToast();
  const q = useQuery('loyalty', () => api.loyalty(), { private: true, ttlMs: 20_000 });
  const [busy, setBusy] = useState<number | null>(null);
  const [bon, setBon] = useState<{ code: string; value: number } | null>(null);
  const échanger = async (id: number) => {
    setBusy(id);
    try { const r = await api.redeemReward(id); setBon(r); invalidate('loyalty'); void q.refetch(); haptic.success(); toast('Récompense obtenue'); }
    catch (e) { toast(errorMessage(e), 'error'); } finally { setBusy(null); }
  };
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <T v="h1" header>Récompenses</T>
    {bon ? <Card style={{ borderColor: colors.gold }}><T v="label">Votre bon d’achat</T><T v="display" selectable>{bon.code}</T><T>Valeur {fcfa(bon.value)} — saisissez ce code dans votre sac.</T>
      <Action quiet onPress={() => void Clipboard.setStringAsync(bon.code).then(() => toast('Code copié', 'info'))}>Copier le code</Action></Card> : null}
    <Query q={q} empty={d => d.rewards.length === 0 && <EmptyState icon="gift" title="Aucune récompense disponible" />}>
      {l => <View style={{ gap: 12 }}>{l.rewards.map(r => { const assez = l.balance >= r.cost; return <Card key={r.id}>
        <T v="h3">{r.name}</T><T>{r.cost} points · valeur {fcfa(r.value)}</T>{r.minLevel && r.minLevel !== 'essentiel' ? <Badge>Niveau {r.minLevel}</Badge> : null}
        <Action disabled={!assez || !l.open} busy={busy === r.id} onPress={() => void échanger(r.id)}>{assez ? 'Échanger' : `Il vous manque ${r.cost - l.balance} points`}</Action></Card>; })}</View>}
    </Query>
  </Screen>;
}

export function LevelsScreen() {
  const { api } = useSession();
  const q = useQuery('loyalty', () => api.loyalty(), { private: true });
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <T v="h1" header>Niveaux VIP</T><T>Votre niveau dépend de vos achats des 12 derniers mois.</T>
    <Query q={q}>{l => <Group>{l.levels.map((n, i) => <Row key={n.key} icon="crown" title={n.label} subtitle={n.threshold ? `À partir de ${fcfa(n.threshold)} d’achats sur 12 mois` : 'Niveau de départ'}
      value={n.current ? 'Votre niveau' : undefined} last={i === l.levels.length - 1} />)}</Group>}</Query>
  </Screen>;
}

export function LoyaltyHistoryScreen() {
  const { api } = useSession();
  const q = useQuery('loyalty', () => api.loyalty(), { private: true });
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <T v="h1" header>Historique des points</T>
    <Query q={q} empty={d => d.history.length === 0 && <EmptyState icon="clock" title="Aucun mouvement" text="Vos points apparaîtront ici après vos achats." />}>
      {l => <Group>{l.history.map((h, i) => <Row key={i} title={h.note || h.type} subtitle={dateFr(h.date)} value={`${h.points > 0 ? '+' : ''}${h.points} pts`} last={i === l.history.length - 1} />)}</Group>}
    </Query>
  </Screen>;
}

export function ReferralScreen({ route }: Props<'Referral'>) {
  const { api, status } = useSession();
  const toast = useToast();
  const q = useQuery('referral', () => api.referral(), { private: true, enabled: status === 'member' });
  if (status !== 'member') return <Guest icon="user" title="Parrainage" text={route.params?.code ? `Vous avez été invité avec le code ${route.params.code}. Créez un compte pour en profiter.` : 'Connectez-vous pour inviter vos proches et gagner des points.'} />;
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <T v="h1" header>Parrainage</T>
    <Query q={q}>
      {r => !r.open ? <EmptyState icon="user" title="Le parrainage ouvre bientôt" /> : <>
        <Card style={{ borderColor: colors.borderStrong }}><T v="label">Votre code</T><T v="display" selectable>{r.code}</T>
          <T>Vous gagnez {r.reward.sponsor} points, votre filleul {r.reward.referee} points sur sa première commande payée.</T>
          <View style={{ gap: 10 }}>
            <Action onPress={() => { haptic.tap(); void Share.share({ message: `Rejoignez-moi chez NÉVARYS avec mon code ${r.code} : ${r.link}`, url: r.link }); }}>Inviter un proche</Action>
            <Action quiet onPress={() => void Clipboard.setStringAsync(r.link).then(() => toast('Lien copié', 'info'))}>Copier mon lien</Action></View></Card>
        <Group><Row title="Invités" value={String(r.stats.invited)} /><Row title="Commandes validées" value={String(r.stats.converted)} /><Row title="En attente" value={String(r.stats.pending)} />
          <Row title="Points gagnés" value={String(r.stats.pointsEarned)} last /></Group>
        <T v="small">Plafond annuel : {r.reward.maxPerYear} parrainages ; il vous en reste {r.stats.remainingThisYear} cette année.</T>
      </>}
    </Query>
  </Screen>;
}

// --- Cartes cadeaux ----------------------------------------------------------------------------------------------------
const STATUT_CARTE: Record<string, string> = { active: 'Active', epuisee: 'Utilisée', expiree: 'Expirée', bloquee: 'Bloquée', annulee: 'Annulée', en_attente: 'En attente' };

export function GiftCardsScreen({ navigation }: Props<'GiftCards'>) {
  const { api, status } = useSession();
  const q = useQuery('giftcards', () => api.giftCards(), { private: true, enabled: status === 'member', ttlMs: 15_000 });
  if (status !== 'member') return <Guest icon="gift" title="Mes cartes cadeaux" text="Connectez-vous pour retrouver vos cartes, leur solde et leur historique." />;
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}
    footer={<><Action onPress={() => navigation.navigate('GiftCardBuy')}>Offrir une carte cadeau</Action><Action quiet onPress={() => navigation.navigate('GiftCardAdd')}>Ajouter une carte reçue</Action></>}>
    <T v="h1" header>Mes cartes cadeaux</T>
    <Query q={q} skeleton={<SkeletonList n={2} />} empty={d => d.cards.length === 0 && <EmptyState icon="gift" title="Aucune carte pour le moment" text="Ajoutez le code d’une carte reçue ou offrez-en une." />}>
      {d => <View style={{ gap: 12 }}>{d.cards.map(c => <Card key={c.reference} onPress={() => navigation.navigate('GiftCard', { reference: c.reference })} label={`Carte ${c.reference}`}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}><T v="h3">{c.reference}</T><Badge tone={c.status === 'active' ? 'ok' : 'muted'}>{STATUT_CARTE[c.status] ?? c.status}</Badge></View>
        <T v="price">{fcfa(c.balance)} <T v="small">sur {fcfa(c.initial)}</T></T>{c.expiresAt ? <T v="small">Valable jusqu’au {dateFr(c.expiresAt)}</T> : null}</Card>)}</View>}
    </Query>
  </Screen>;
}

export function GiftCardScreen({ route, navigation }: Props<'GiftCard'>) {
  const { api } = useSession();
  const q = useQuery(`giftcard:${route.params.reference}`, () => api.giftCard(route.params.reference), { private: true, ttlMs: 10_000 });
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q}>
      {c => <>
        <Badge tone={c.usable ? 'ok' : 'muted'}>{STATUT_CARTE[c.status] ?? c.status}</Badge>
        <T v="h1" header>{c.reference}</T><T v="display">{fcfa(c.balance)}</T>
        <T>Montant initial {fcfa(c.initial)} · code se terminant par {c.codeEnd}{c.expiresAt ? ` · valable jusqu’au ${dateFr(c.expiresAt)}` : ''}</T>
        {!c.usable && c.unusableReason ? <T color={colors.gold}>{c.unusableReason}</T> : null}
        {c.usable ? <Action onPress={() => navigation.navigate('Tabs', { screen: 'Cart' })}>Utiliser dans mon sac</Action> : null}
        <Section title="Mouvements">{c.movements.length ? <Group>{c.movements.map((m, i) => <Row key={i} title={m.type} subtitle={dateFr(m.date)} value={fcfa(m.amount)} last={i === c.movements.length - 1} />)}</Group> : <T>Aucun mouvement.</T>}</Section>
      </>}
    </Query>
  </Screen>;
}

export function GiftCardAddScreen({ navigation }: Props<'GiftCardAdd'>) {
  const { api } = useSession();
  const toast = useToast();
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const envoyer = async () => {
    if (code.trim().length < 8) { setError('Saisissez le code complet de la carte.'); return; }
    setBusy(true); setError('');
    try { const c = await api.addGiftCard(code.trim()); invalidate('giftcards'); haptic.success(); toast(`Carte ${c.reference} ajoutée`); navigation.goBack(); }
    catch (e) { setError(errorMessage(e)); haptic.error(); } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void envoyer()}>Ajouter la carte</Action>}>
    <T v="h1" header>Ajouter une carte</T><T>Saisissez le code reçu. Il n’est jamais conservé sur cet appareil.</T>
    <Field label="Code de la carte" value={code} onChangeText={setCode} autoCapitalize="characters" autoCorrect={false} secret error={error} />
  </Screen>;
}

export function GiftCardBuyScreen({ navigation }: Props<'GiftCardBuy'>) {
  const { api, status, customer } = useSession();
  const offers = useQuery('gift-offers', () => api.giftCardOffers(), { ttlMs: 600_000 });
  const [amount, setAmount] = useState(0);
  const [operator, setOperator] = useState<'mtn' | 'orange'>('mtn');
  const [form, setForm] = useState({ phone: customer?.phone ?? '', recipientName: '', recipientEmail: '', message: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const set = (k: keyof typeof form) => (v: string) => setForm(f => ({ ...f, [k]: v }));
  // Même demande renvoyée (réseau, 503) = même clé : le serveur rend la commande déjà créée.
  const envoi = useRef({ demande: '', cle: '' });
  if (status !== 'member') return <Guest icon="gift" title="Offrir une carte cadeau" text="Connectez-vous pour offrir une carte : elle sera rattachée à votre compte et vous pourrez suivre son utilisation." />;
  const acheter = async () => {
    if (!amount) { setError('Choisissez un montant.'); return; }
    setBusy(true); setError('');
    try {
      const input = { amount, operator, phone: form.phone, recipientName: form.recipientName, recipientEmail: form.recipientEmail, message: form.message };
      const demande = JSON.stringify(input);
      if (envoi.current.demande !== demande) envoi.current = { demande, cle: randomUUID() };
      const order = await api.buyGiftCard(input, envoi.current.cle);
      envoi.current = { demande: '', cle: '' };
      invalidate('giftcards'); navigation.replace('Payment', { order, kind: 'giftcard' });
    } catch (e) { setError(errorMessage(e)); haptic.error(); } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void acheter()}>Payer par Mobile Money{amount ? ` · ${fcfa(amount)}` : ''}</Action>}>
    <T v="h1" header>Offrir une carte cadeau</T>
    <Query q={offers}>{o => <>
      <Section title="Montant"><Choix label="Montant">{o.amounts.map(a => <Chip key={a} label={fcfa(a)} selected={amount === a} onPress={() => setAmount(a)} />)}</Choix></Section>
      <T v="small">Valable {o.validityMonths} mois après activation. Une carte cadeau ne donne ni points ni parrainage.</T></>}</Query>
    <Field label="Prénom du destinataire (facultatif)" value={form.recipientName} onChangeText={set('recipientName')} />
    <Field label="E-mail du destinataire (facultatif)" value={form.recipientEmail} onChangeText={set('recipientEmail')} autoCapitalize="none" keyboardType="email-address" />
    <Field label="Message personnel (facultatif)" value={form.message} onChangeText={set('message')} multiline maxLength={300} />
    <Field label="Votre téléphone Mobile Money" value={form.phone} onChangeText={set('phone')} keyboardType="phone-pad" />
    <Choix label="Opérateur Mobile Money"><Chip label="MTN MoMo" selected={operator === 'mtn'} onPress={() => setOperator('mtn')} /><Chip label="Orange Money" selected={operator === 'orange'} onPress={() => setOperator('orange')} /></Choix>
    {error ? <T color={colors.error} accessibilityLiveRegion="polite">{error}</T> : null}
  </Screen>;
}
