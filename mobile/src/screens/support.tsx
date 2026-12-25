// Assistance : messagerie, notifications internes, aide (FAQ), conseils et articles.
import { useState } from 'react';
import { Linking, View } from 'react-native';
import { siteUrl } from '../config';
import { errorMessage } from '../errors';
import { dateFr } from '../format';
import { haptic } from '../haptics';
import type { Props } from '../navigation/types';
import { invalidate, useQuery } from '../state/query';
import { useSession } from '../state/session';
import { useNav } from '../navigation/auth';
import { parseDeepLink } from '../deepLinks';
import { routesForLink } from '../navigation/linking';
import { Action, colors, rayons } from '../theme';
import { EmptyState, Query, SkeletonList, useToast } from '../ui/feedback';
import { Badge, Card, Chip, Field, Group, Photo, Row, Screen, T } from '../ui/kit';

function Guest({ title, text }: { title: string; text: string }) {
  const nav = useNav();
  return <Screen><EmptyState icon="user" title={title} text={text} action="Se connecter" onAction={() => nav.navigate('Login', { reason: text })} /></Screen>;
}
const STATUT: Record<string, { label: string; tone: 'gold' | 'ok' | 'muted' }> = {
  ouverte: { label: 'Ouverte', tone: 'gold' }, attente_client: { label: 'À vous de répondre', tone: 'gold' }, resolue: { label: 'Résolue', tone: 'ok' }, fermee: { label: 'Fermée', tone: 'muted' },
};

export function MessagesScreen({ navigation }: Props<'Messages'>) {
  const { api, status } = useSession();
  const q = useQuery('messages', () => api.conversations(), { private: true, enabled: status === 'member', ttlMs: 10_000 });
  if (status !== 'member') return <Guest title="Messagerie" text="Connectez-vous pour écrire à notre équipe et suivre vos échanges." />;
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing} footer={<Action onPress={() => navigation.navigate('NewMessage')}>Nouveau message</Action>}>
    <T v="h1" header>Messagerie</T><T v="small">Réponse sous 24 heures ouvrées (lundi–vendredi, heure de Douala).</T>
    <Query q={q} skeleton={<SkeletonList n={3} />} empty={d => d.conversations.length === 0 && <EmptyState icon="message" title="Aucun message" text="Posez-nous une question : nous vous répondons ici." />}>
      {d => <View style={{ gap: 12 }}>{d.conversations.map(c => <Card key={c.id} onPress={() => navigation.navigate('Thread', { id: c.id })} label={c.subject}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 8 }}><T v="h3" style={{ flex: 1 }} numberOfLines={2}>{c.subject}</T><Badge tone={STATUT[c.status]?.tone ?? 'muted'}>{STATUT[c.status]?.label ?? c.status}</Badge></View>
        <T v="small">Mis à jour le {dateFr(c.updatedAt, true)}</T></Card>)}</View>}
    </Query>
  </Screen>;
}

export function ThreadScreen({ route }: Props<'Thread'>) {
  const { id } = route.params;
  const { api } = useSession();
  const toast = useToast();
  const q = useQuery(`thread:${id}`, () => api.conversation(id), { private: true, ttlMs: 5_000 });
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const envoyer = async () => {
    if (!text.trim()) return;
    setBusy(true);
    try { const r = await api.reply(id, text.trim()); q.setData(() => r); setText(''); invalidate('messages'); haptic.success(); }
    catch (e) { toast(errorMessage(e), 'error'); } finally { setBusy(false); }
  };
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing} footer={<>
    <Field label="Votre réponse" value={text} onChangeText={setText} multiline maxLength={2000} /><Action busy={busy} disabled={!text.trim()} onPress={() => void envoyer()}>Envoyer</Action></>}>
    <Query q={q}>{c => <>
      <T v="h1" header>{c.subject}</T>
      {c.messages.map((m, i) => { const moi = m.from === 'client'; return <View key={i} style={{ alignSelf: moi ? 'flex-end' : 'flex-start', maxWidth: '88%', gap: 4 }}>
        <View style={{ backgroundColor: moi ? colors.imperial : colors.card, borderColor: moi ? colors.borderStrong : colors.border, borderWidth: 1, borderRadius: rayons.l, padding: 14 }}><T color={colors.text}>{m.text}</T></View>
        <T v="small" style={{ alignSelf: moi ? 'flex-end' : 'flex-start' }}>{moi ? 'Vous' : 'NÉVARYS'} · {dateFr(m.date, true)}</T></View>; })}
    </>}</Query>
  </Screen>;
}

export function NewMessageScreen({ route, navigation }: Props<'NewMessage'>) {
  const { api } = useSession();
  const toast = useToast();
  const [subject, setSubject] = useState(route.params?.subject ?? '');
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const envoyer = async () => {
    if (subject.trim().length < 3 || text.trim().length < 5) { setError('Indiquez un objet et votre message.'); return; }
    setBusy(true); setError('');
    try { const c = await api.openConversation(subject.trim(), text.trim()); invalidate('messages'); haptic.success(); toast('Message envoyé'); navigation.replace('Thread', { id: c.id }); }
    catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void envoyer()}>Envoyer</Action>}>
    <T v="h1" header>Nouveau message</T>
    <Field label="Objet" value={subject} onChangeText={setSubject} maxLength={120} />
    <Field label="Votre message" value={text} onChangeText={setText} multiline maxLength={2000} error={error} />
  </Screen>;
}

export function NotificationsScreen() {
  const { api, status } = useSession();
  const nav = useNav();
  const q = useQuery('notifications', () => api.notifications(), { private: true, enabled: status === 'member', ttlMs: 10_000 });
  if (status !== 'member') return <Guest title="Notifications" text="Connectez-vous pour suivre vos commandes et vos messages." />;
  const ouvrir = (lien: string) => {
    const link = parseDeepLink(lien.startsWith('http') ? lien : `${siteUrl}${lien}`, [new URL(siteUrl || 'https://x.invalid').hostname]);
    if (!link) return;
    const cible = routesForLink(link).at(-1);
    if (cible) (nav.navigate as (n: string, p?: object) => void)(cible.name, cible.params);
  };
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}
    footer={q.data?.unread ? <Action quiet onPress={() => { void api.markNotificationsRead().then(() => { invalidate('notifications'); void q.refetch(); }); }}>Tout marquer comme lu</Action> : undefined}>
    <T v="h1" header>Notifications</T>
    <Query q={q} skeleton={<SkeletonList n={4} height={72} />} empty={d => d.items.length === 0 && <EmptyState icon="bell" title="Aucune notification" text="Les mises à jour de vos commandes et de vos messages apparaissent ici." />}>
      {d => <Group>{d.items.map((n, i) => <Row key={n.id} icon="bell" title={n.title} subtitle={n.text} value={dateFr(n.date)} label={`${n.read ? '' : 'Non lue, '}${n.title}, ${n.text}, ${dateFr(n.date)}`} badge={n.read ? undefined : '•'} onPress={n.link ? () => ouvrir(n.link) : undefined} last={i === d.items.length - 1} />)}</Group>}
    </Query>
  </Screen>;
}

export function HelpScreen({ navigation }: Props<'Help'>) {
  const { api } = useSession();
  const q = useQuery('faq', () => api.faq(), { ttlMs: 600_000 });
  const [open, setOpen] = useState<number | null>(null);
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <T v="h1" header>Aide</T>
    <Query q={q} empty={d => d.items.length === 0 && <EmptyState icon="help" title="Aucune question pour le moment" />}>
      {d => <Group>{d.items.map((f, i) => <View key={i}>
        <Row title={f.question} subtitle={open === i ? undefined : f.category} expanded={open === i} onPress={() => setOpen(open === i ? null : i)} last={i === d.items.length - 1 && open !== i} />
        {open === i ? <View style={{ paddingHorizontal: 16, paddingBottom: 14 }}><T>{f.answer}</T></View> : null}</View>)}</Group>}
    </Query>
    <Action quiet onPress={() => navigation.navigate('NewMessage', { subject: 'Question' })}>Écrire à notre équipe</Action>
    <Action quiet onPress={() => navigation.navigate('Articles')}>Conseils et tutoriels</Action>
  </Screen>;
}

export function ArticlesScreen({ navigation }: Props<'Articles'>) {
  const { api } = useSession();
  const q = useQuery('articles', () => api.articles(), { ttlMs: 300_000 });
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <T v="h1" header>Conseils et tutoriels</T>
    <Query q={q} skeleton={<SkeletonList n={3} />} empty={d => d.items.length === 0 && <EmptyState icon="info" title="Aucun contenu pour le moment" />}>
      {d => <View style={{ gap: 12 }}>{d.items.map(a => <Card key={a.slug} onPress={() => navigation.navigate('Article', { slug: a.slug })} label={a.title}>
        <Badge tone="muted">{a.type === 'video' ? 'Vidéo' : a.type === 'tutoriel' ? 'Tutoriel' : 'Article'}</Badge><T v="h3">{a.title}</T>{a.summary ? <T>{a.summary}</T> : null}</Card>)}</View>}
    </Query>
  </Screen>;
}

export function ArticleScreen({ route }: Props<'Article'>) {
  const { slug } = route.params;
  const { api } = useSession();
  const q = useQuery(`article:${slug}`, () => api.article(slug), { ttlMs: 300_000 });
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing}>
    <Query q={q}>{a => <>
      <Photo uri={a.imageUrl} style={{ width: '100%', height: 200, borderRadius: rayons.l }} />
      <T v="h1" header>{a.title}</T>{a.summary ? <T v="body" color={colors.text}>{a.summary}</T> : null}
      {a.body.split(/\n{2,}/).map((p, i) => <T key={i}>{p.trim()}</T>)}
      {a.hasVideo ? <Chip icon="arrow" label="Voir la vidéo sur le site" onPress={() => void Linking.openURL(`${siteUrl}${a.webPath}`)} /> : null}
    </>}</Query>
  </Screen>;
}


