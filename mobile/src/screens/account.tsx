// Compte : accueil du compte, profil, adresses, paramètres, mot de passe, confidentialité (consentements, export, suppression),
// préférences de notifications et à propos.
import * as Application from 'expo-application';
import { useEffect, useState } from 'react';
import { Linking, Platform, Share, View } from 'react-native';
import { appVersion, privacyUrl, pushEnabled, siteUrl, termsUrl } from '../config';
import { errorMessage } from '../errors';
import { fcfa, MOT_DE_PASSE_MIN, motDePasseAcceptable, phoneE164, pluriel } from '../format';
import { haptic } from '../haptics';
import { CHOIX_MOUVEMENT, reglageMouvement } from '../mouvement';
import { useNav } from '../navigation/auth';
import type { Props } from '../navigation/types';
import { PUSH_CATEGORIES, readPushCategories, registerForPush, writePushCategories } from '../push';
import { invalidate, useQuery } from '../state/query';
import { deviceLabel, SESSION_EXPIREE, useSession } from '../state/session';
import { cleMouvement, plain } from '../storage';
import { Action, colors, Icon, useChoixMouvement } from '../theme';
import type { AddressInput, PushCategory } from '../types';
import { EmptyState, ErrorState, Query, SkeletonList, useConfirm, useToast } from '../ui/feedback';
import { Badge, Bascule, Card, Chip, Choix, Field, Group, Row, Screen, Section, T } from '../ui/kit';

export function AccountScreen() {
  const nav = useNav();
  const { status, customer, signOut, api, expired } = useSession();
  const confirm = useConfirm();
  const notifications = useQuery('notifications', () => api.notifications(), { private: true, enabled: status === 'member', ttlMs: 30_000 });
  const messages = useQuery('messages', () => api.conversations(), { private: true, enabled: status === 'member', ttlMs: 30_000 });
  const club = useQuery('loyalty', () => api.loyalty(), { private: true, enabled: status === 'member', ttlMs: 60_000 });
  if (status !== 'member') return <Screen gap={20}>
    <EmptyState icon="user" title={expired ? 'Session expirée' : 'Votre espace NÉVARYS'} text={expired ? SESSION_EXPIREE : 'Connectez-vous pour retrouver vos commandes, favoris, adresses, points et messages.'} action="Se connecter" onAction={() => nav.navigate('Login')} />
    <Action quiet onPress={() => nav.navigate('Register')}>Créer un compte</Action>
    <Group><Row icon="receipt" title="Suivre une commande" onPress={() => nav.navigate('Orders')} />
      <Row icon="crown" title="NÉVARYS PRIVILÈGE" subtitle="Points, niveaux et récompenses" onPress={() => nav.navigate('Club')} />
      <Row icon="help" title="Aide" onPress={() => nav.navigate('Help')} />
      <Row icon="sliders" title="Réglages" onPress={() => nav.navigate('Settings')} last /></Group>
  </Screen>;
  const l = club.data;
  return <Screen onRefresh={() => { void notifications.refetch(); void messages.refetch(); void club.refetch(); }} refreshing={club.refreshing} gap={20}>
    <View style={{ gap: 2 }}><T v="small">Bonjour</T><T v="h1" header>{customer?.displayName}</T><T v="small">{customer?.email}</T></View>
    <Card onPress={() => nav.navigate('Club')} style={{ borderColor: colors.borderStrong, backgroundColor: colors.plum }}
      label={`NÉVARYS PRIVILÈGE${l?.open ? `, niveau ${l.level.label}, ${pluriel(l.balance, 'point')}` : ''}`}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 14 }}><Icon name="crown" size={30} color={colors.goldLight} />
        <View style={{ flex: 1 }}><T v="h2" color={colors.goldLight}>PRIVILÈGE</T>
          <T v="small" color={colors.text}>{l ? l.open ? `Niveau ${l.level.label}, ${pluriel(l.balance, 'point')}` : 'Le programme ouvre bientôt' : 'Points, niveaux et récompenses'}</T></View>
        <Icon name="chevron" size={18} color={colors.goldLight} /></View>
    </Card>
    <Group>
      <Row icon="receipt" title="Mes commandes" onPress={() => nav.navigate('Orders')} />
      <Row icon="heart" title="Mes favoris" onPress={() => nav.navigate('Favorites')} />
      <Row icon="refresh" title="Mes abonnements" onPress={() => nav.navigate('Subscriptions')} />
      <Row icon="gift" title="Cartes cadeaux" onPress={() => nav.navigate('GiftCards')} last />
    </Group>
    <Group>
      <Row icon="message" title="Messagerie" badge={messages.data?.unread || undefined} onPress={() => nav.navigate('Messages')} />
      <Row icon="bell" title="Notifications" badge={notifications.data?.unread || undefined} onPress={() => nav.navigate('Notifications')} />
      <Row icon="help" title="Aide" onPress={() => nav.navigate('Help')} last />
    </Group>
    <Group>
      <Row icon="user" title="Mon profil" onPress={() => nav.navigate('Profile')} />
      <Row icon="pin" title="Mes adresses" onPress={() => nav.navigate('Addresses')} />
      <Row icon="sliders" title="Réglages" onPress={() => nav.navigate('Settings')} last />
    </Group>
    <Action quiet onPress={async () => { if (await confirm({ title: 'Se déconnecter ?', message: 'Votre sac reste sur cet appareil.', confirm: 'Se déconnecter' })) await signOut(); }}>Se déconnecter</Action>
  </Screen>;
}

export function ProfileScreen({ navigation }: Props<'Profile'>) {
  const { api, customer, setCustomer } = useSession();
  const toast = useToast();
  const [form, setForm] = useState({ firstName: customer?.firstName ?? '', lastName: customer?.lastName ?? '', phone: customer?.phone ?? '' });
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const enregistrer = async () => {
    const e: Record<string, string> = {};
    if (!form.firstName.trim()) e.firstName = 'Indiquez votre prénom.';
    if (form.phone && !phoneE164(form.phone)) e.phone = 'Numéro camerounais attendu, par exemple 6 99 00 00 00.';
    setErrors(e); if (Object.keys(e).length) return;
    setBusy(true);
    try { setCustomer(await api.updateProfile({ firstName: form.firstName.trim(), lastName: form.lastName.trim(), phone: form.phone ? phoneE164(form.phone) ?? '' : '' })); haptic.success(); toast('Profil enregistré'); navigation.goBack(); }
    catch (err) { setErrors({ phone: errorMessage(err) }); } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void enregistrer()}>Enregistrer</Action>}>
    <T v="h1" header>Mon profil</T>
    <Field label="Adresse e-mail" value={customer?.email ?? ''} editable={false} hint="Pour changer d’adresse, contactez notre équipe." onChangeText={() => undefined} />
    <Field label="Prénom" value={form.firstName} onChangeText={v => setForm(f => ({ ...f, firstName: v }))} error={errors.firstName} autoComplete="given-name" />
    <Field label="Nom" value={form.lastName} onChangeText={v => setForm(f => ({ ...f, lastName: v }))} autoComplete="family-name" />
    <Field label="Téléphone" value={form.phone} onChangeText={v => setForm(f => ({ ...f, phone: v }))} keyboardType="phone-pad" error={errors.phone} />
  </Screen>;
}

export function AddressesScreen({ navigation }: Props<'Addresses'>) {
  const { api, status } = useSession();
  const confirm = useConfirm();
  const toast = useToast();
  const q = useQuery('addresses', () => api.addresses(), { private: true, enabled: status === 'member', ttlMs: 10_000 });
  const supprimer = async (id: number) => {
    if (!(await confirm({ title: 'Supprimer cette adresse ?', confirm: 'Supprimer', cancel: 'Garder', destructive: true }))) return;
    try { await api.deleteAddress(id); invalidate('addresses'); void q.refetch(); toast('Adresse supprimée'); } catch (e) { toast(errorMessage(e), 'error'); }
  };
  if (status !== 'member') return <Screen><EmptyState icon="pin" title="Vos adresses" text="Connectez-vous pour enregistrer vos adresses de livraison." action="Se connecter" onAction={() => navigation.navigate('Login')} /></Screen>;
  return <Screen onRefresh={() => void q.refetch()} refreshing={q.refreshing} footer={<Action onPress={() => navigation.navigate('AddressEdit')}>Ajouter une adresse</Action>}>
    <T v="h1" header>Mes adresses</T>
    <Query q={q} skeleton={<SkeletonList n={2} />} empty={d => d.items.length === 0 && <EmptyState icon="pin" title="Aucune adresse" text="Ajoutez une adresse pour commander plus vite." />}>
      {d => <View style={{ gap: 12 }}>{d.items.map(a => <Card key={a.id}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 8 }}><T v="h3">{a.label}</T>{a.default ? <Badge tone="ok">Par défaut</Badge> : null}</View>
        <T>{a.fullName} · {a.phone}</T><T>{a.area}, {a.zone}</T>{a.landmark ? <T v="small">{a.landmark}</T> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}><View style={{ flexGrow: 1 }}><Action quiet onPress={() => navigation.navigate('AddressEdit', { id: a.id })}>Modifier</Action></View><View style={{ flexGrow: 1 }}><Action quiet onPress={() => void supprimer(a.id)}>Supprimer</Action></View></View>
      </Card>)}</View>}
    </Query>
  </Screen>;
}

export function AddressEditScreen({ route, navigation }: Props<'AddressEdit'>) {
  const id = route.params?.id;
  const { api } = useSession();
  const toast = useToast();
  const zones = useQuery('zones', () => api.zones(), { ttlMs: 300_000 });
  const addresses = useQuery('addresses', () => api.addresses(), { private: true });
  const [form, setForm] = useState<AddressInput>({ label: '', fullName: '', phone: '', zoneId: '', area: '', landmark: '', default: false });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [chargé, setChargé] = useState(!id);
  useEffect(() => {
    const a = addresses.data?.items.find(x => x.id === id);
    if (a && !chargé) { setForm({ label: a.label, fullName: a.fullName, phone: a.phone, zoneId: a.zoneId, area: a.area, landmark: a.landmark, default: a.default }); setChargé(true); }
  }, [addresses.data, id, chargé]);
  useEffect(() => { navigation.setOptions({ title: id ? 'Modifier l’adresse' : 'Nouvelle adresse' }); }, [navigation, id]);
  const zone = zones.data?.zones.find(z => z.id === form.zoneId);
  const set = (k: keyof AddressInput) => (v: string) => setForm(f => ({ ...f, [k]: v }));
  const enregistrer = async () => {
    const e: Record<string, string> = {};
    if (!form.label.trim()) e.label = 'Donnez un nom à cette adresse (ex. Domicile).';
    if (!form.fullName.trim()) e.fullName = 'Indiquez le destinataire.';
    if (!phoneE164(form.phone)) e.phone = 'Numéro camerounais attendu, par exemple 6 99 00 00 00.';
    if (!form.zoneId) e.zoneId = 'Choisissez une ville.';
    if (!form.area.trim()) e.area = 'Indiquez le quartier.';
    setErrors(e); if (Object.keys(e).length) return;
    setBusy(true);
    try {
      const body = { ...form, phone: phoneE164(form.phone) ?? form.phone };
      if (id) await api.updateAddress(id, body); else await api.addAddress(body);
      invalidate('addresses'); haptic.success(); toast('Adresse enregistrée'); navigation.goBack();
    } catch (err) { const m = errorMessage(err); setErrors({ area: m }); haptic.error(); } finally { setBusy(false); }
  };
  if (!chargé && addresses.error) return <Screen><ErrorState error={addresses.error} onRetry={() => void addresses.refetch()} /></Screen>;
  return <Screen footer={<Action busy={busy} onPress={() => void enregistrer()}>Enregistrer</Action>}>
    <Field label="Nom de l’adresse" value={form.label} onChangeText={set('label')} error={errors.label} maxLength={40} />
    <Field label="Destinataire" value={form.fullName} onChangeText={set('fullName')} error={errors.fullName} autoComplete="name" />
    <Field label="Téléphone de livraison" value={form.phone} onChangeText={set('phone')} keyboardType="phone-pad" error={errors.phone} />
    <Section title="Ville"><Choix label="Ville">{zones.data?.zones.map(z => <Chip key={z.id} label={z.label} selected={form.zoneId === z.id} onPress={() => setForm(f => ({ ...f, zoneId: z.id, area: '' }))} />)}</Choix>
      {errors.zoneId ? <T v="small" color={colors.error}>{errors.zoneId}</T> : null}</Section>
    {zone?.areas.length ? <Section title="Quartier"><Choix label="Quartier">{zone.areas.map(a => <Chip key={a} label={a} selected={form.area === a} onPress={() => set('area')(a)} />)}</Choix>
      {errors.area ? <T v="small" color={colors.error}>{errors.area}</T> : null}</Section> : <Field label="Quartier" value={form.area} onChangeText={set('area')} error={errors.area} />}
    <Field label="Repère (facultatif)" value={form.landmark ?? ''} onChangeText={set('landmark')} maxLength={96} />
    <Bascule label="Utiliser comme adresse par défaut" value={!!form.default} onChange={v => setForm(f => ({ ...f, default: v }))} />
  </Screen>;
}

export function SettingsScreen({ navigation }: Props<'Settings'>) {
  const { status } = useSession();
  const mouvement = useChoixMouvement();
  return <Screen gap={20}>
    <T v="h1" header>Réglages</T>
    <Group>
      {status === 'member' ? <><Row icon="lock" title="Changer le mot de passe" onPress={() => navigation.navigate('ChangePassword')} />
        <Row icon="shield" title="Confidentialité et données" onPress={() => navigation.navigate('Privacy')} /></> : null}
      <Row icon="bell" title="Notifications" onPress={() => navigation.navigate('NotificationPrefs')} />
      <Row icon="info" title="À propos et mentions légales" onPress={() => navigation.navigate('About')} last />
    </Group>
    <Section title="Mouvement">
      <Choix label="Niveau de mouvement">{CHOIX_MOUVEMENT.map(c => <Chip key={c.valeur} label={c.nom} selected={mouvement === c.valeur}
        onPress={() => { reglageMouvement.changer(c.valeur); void plain.setJson(cleMouvement, c.valeur); }} />)}</Choix>
      <T v="small">{CHOIX_MOUVEMENT.find(c => c.valeur === mouvement)?.note} Le réglage « réduire les animations » de votre téléphone passe toujours en premier.</T>
    </Section>
  </Screen>;
}

export function ChangePasswordScreen({ navigation }: Props<'ChangePassword'>) {
  const { api, signIn } = useSession();
  const toast = useToast();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const changer = async () => {
    if (!current) { setError('Saisissez votre mot de passe actuel.'); return; }
    if (!motDePasseAcceptable(next)) { setError(`Choisissez un mot de passe d’au moins ${MOT_DE_PASSE_MIN} caractères, sans uniquement des chiffres.`); return; }
    setBusy(true); setError('');
    try { await signIn(await api.changePassword(current, next, deviceLabel())); haptic.success(); toast('Mot de passe modifié. Vos autres appareils sont déconnectés.'); navigation.goBack(); }
    catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void changer()}>Modifier le mot de passe</Action>}>
    <T v="h1" header>Mot de passe</T>
    <Field label="Mot de passe actuel" value={current} onChangeText={setCurrent} secret textContentType="password" autoComplete="current-password" />
    <Field label="Nouveau mot de passe" value={next} onChangeText={setNext} secret textContentType="newPassword" autoComplete="new-password" hint={`Au moins ${MOT_DE_PASSE_MIN} caractères.`} error={error} />
  </Screen>;
}

export function PrivacyScreen() {
  const { api, customer, setCustomer, signOut } = useSession();
  const toast = useToast();
  const confirm = useConfirm();
  const [busy, setBusy] = useState('');
  const [deleting, setDeleting] = useState(false);
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const marketing = async (v: boolean) => {
    try { setCustomer(await api.updateProfile({ marketing: v })); toast(v ? 'Vous recevrez nos actualités.' : 'Vous ne recevrez plus nos actualités.', 'info'); } catch (e) { toast(errorMessage(e), 'error'); }
  };
  const exporter = async () => {
    setBusy('export');
    try { const d = await api.exportData(); await Share.share({ title: 'Mes données NÉVARYS', message: JSON.stringify(d, null, 2) }); } catch (e) { toast(errorMessage(e), 'error'); } finally { setBusy(''); }
  };
  const demander = async () => {
    if (!(await confirm({ title: 'Supprimer mon compte ?', message: 'Un code vous sera envoyé par e-mail. La suppression est définitive : vos favoris, adresses et points sont effacés. Les commandes sont conservées de façon anonyme (obligations comptables).', confirm: 'Recevoir le code', destructive: true }))) return;
    setBusy('delete');
    try { await api.requestDeletion(); setDeleting(true); } catch (e) { toast(errorMessage(e), 'error'); } finally { setBusy(''); }
  };
  const confirmer = async () => {
    setBusy('confirm'); setError('');
    try { await api.confirmDeletion(password, code); toast('Votre compte est supprimé.', 'info'); await signOut(false); } catch (e) { setError(errorMessage(e)); haptic.error(); } finally { setBusy(''); }
  };
  return <Screen gap={20}>
    <T v="h1" header>Confidentialité</T>
    <Card><Bascule label="Recevoir les actualités et offres par e-mail" value={!!customer?.marketing} onChange={v => void marketing(v)} /><T v="small">Vous pouvez changer d’avis à tout moment.</T></Card>
    <Group>
      {privacyUrl ? <Row icon="shield" title="Politique de confidentialité" onPress={() => void Linking.openURL(privacyUrl)} /> : null}
      {termsUrl ? <Row icon="info" title="Conditions de vente" onPress={() => void Linking.openURL(termsUrl as string)} /> : null}
      <Row icon="download" title="Exporter mes données" subtitle="Copie de vos informations de compte" onPress={() => void exporter()} last />
    </Group>
    <Section title="Supprimer mon compte">
      {!deleting ? <Action quiet busy={busy === 'delete'} onPress={() => void demander()}>Supprimer mon compte</Action> : <Card>
        <T>Saisissez le code reçu par e-mail et votre mot de passe pour confirmer.</T>
        <Field label="Code reçu par e-mail" value={code} onChangeText={t => setCode(t.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" maxLength={6} />
        <Field label="Mot de passe" value={password} onChangeText={setPassword} secret error={error} />
        <Action busy={busy === 'confirm'} disabled={code.length !== 6 || !password} onPress={() => void confirmer()}>Supprimer définitivement</Action></Card>}
    </Section>
  </Screen>;
}

export function NotificationPrefsScreen() {
  const { api, status } = useSession();
  const toast = useToast();
  const [selected, setSelected] = useState<PushCategory[]>([]);
  useEffect(() => { void readPushCategories().then(setSelected); }, []);
  const bascule = async (k: PushCategory, on: boolean) => {
    const next = on ? [...selected, k] : selected.filter(x => x !== k);
    setSelected(next); await writePushCategories(next);
    if (pushEnabled && status === 'member') {
      const r = await registerForPush(api, next).catch(() => 'denied' as const);
      if (r === 'denied') toast('Autorisez les notifications dans les réglages du téléphone.', 'error');
    }
  };
  return <Screen gap={16}>
    <T v="h1" header>Notifications</T>
    <Card style={{ borderColor: pushEnabled ? colors.border : colors.gold }}>
      <T v="h3">{pushEnabled ? 'Notifications push activées' : 'Notifications push : bientôt disponibles'}</T>
      <T>{pushEnabled ? 'Choisissez ce que vous souhaitez recevoir.' : 'Les alertes sur votre téléphone ne sont pas encore actives. Vos choix sont conservés sur cet appareil et s’appliqueront à l’activation. En attendant, retrouvez tout dans Notifications, depuis Mon espace.'}</T></Card>
    <Group>{PUSH_CATEGORIES.map((c, i) => <View key={c.key} style={{ paddingHorizontal: 16, paddingVertical: 10, borderBottomWidth: i === PUSH_CATEGORIES.length - 1 ? 0 : 1, borderBottomColor: colors.border }}>
      <Bascule label={c.label} value={selected.includes(c.key)} onChange={v => void bascule(c.key, v)} /><T v="small" style={{ paddingLeft: 62 }}>{c.hint}</T></View>)}</Group>
  </Screen>;
}

export function AboutScreen() {
  const { api } = useSession();
  const config = useQuery('app-config', () => api.config(), { ttlMs: 300_000 });
  const build = Application.nativeBuildVersion ?? '—';
  return <Screen gap={20}>
    <T v="h1" header>À propos</T>
    <Group><Row title="Version de l’application" value={`${appVersion} (${build})`} /><Row title="Plateforme" value={`${Platform.OS} ${Platform.Version}`} />
      {config.data ? <Row title="Version minimale prise en charge" value={config.data.minAppVersion} last /> : <Row title="Service" value={config.error ? 'Hors connexion' : '…'} last />}</Group>
    {config.data?.updateRequired ? <Card style={{ borderColor: colors.gold }}><T v="h3">Mise à jour disponible</T><T>Votre version n’est plus prise en charge : mettez l’application à jour.</T></Card> : null}
    <Group>
      {termsUrl ? <Row icon="info" title="Conditions de vente" onPress={() => void Linking.openURL(termsUrl as string)} /> : null}
      {privacyUrl ? <Row icon="shield" title="Politique de confidentialité" onPress={() => void Linking.openURL(privacyUrl)} /> : null}
      {siteUrl ? <><Row icon="info" title="Mentions légales" onPress={() => void Linking.openURL(`${siteUrl}/legal/`)} />
        <Row icon="shield" title="Cookies" onPress={() => void Linking.openURL(`${siteUrl}/legal/cookies/`)} last /></> : null}
    </Group>
    <T v="small" style={{ textAlign: 'center' }}>NÉVARYS BEAUTY · prix en FCFA ({fcfa(1000)}) · Cameroun</T>
  </Screen>;
}
