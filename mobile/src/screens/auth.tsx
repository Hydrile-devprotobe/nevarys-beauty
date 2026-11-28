// Authentification : connexion, inscription, code à 6 chiffres (OTP e-mail), mot de passe oublié et réinitialisation.
import { useEffect, useRef, useState } from 'react';
import { Linking, Switch, View } from 'react-native';
import { errorMessage, fieldErrors } from '../errors';
import { emailValide, MOT_DE_PASSE_MIN, motDePasseAcceptable, phoneE164 } from '../format';
import { ApiError } from '../http';
import { useCompleteAuth } from '../navigation/auth';
import type { Props } from '../navigation/types';
import { deviceLabel, useSession } from '../state/session';
import { termsUrl } from '../commerce';
import { Action, colors } from '../theme';
import { useToast } from '../ui/feedback';
import { Card, Field, Screen, T } from '../ui/kit';

function Notice({ text }: { text: string }) {
  return <Card style={{ borderColor: colors.error }}><T color={colors.error} accessibilityLiveRegion="polite">{text}</T></Card>;
}

export function LoginScreen({ navigation, route }: Props<'Login'>) {
  const { api, signIn } = useSession();
  const complete = useCompleteAuth();
  const redirect = route.params?.redirect;
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const submit = async () => {
    setError('');
    if (!emailValide(email) || !password) { setError('Saisissez votre e-mail et votre mot de passe.'); return; }
    setBusy(true);
    try {
      await signIn(await api.login(email.trim().toLowerCase(), password, deviceLabel()));
      complete(redirect);
    } catch (e) {
      if (e instanceof ApiError && e.code === 'email_not_verified') {
        await api.resend(email.trim().toLowerCase()).catch(() => undefined);
        navigation.navigate('Verify', { email: email.trim().toLowerCase(), redirect });
      } else setError(errorMessage(e));
    } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void submit()}>Se connecter</Action>}>
    <T v="h1" header>Bon retour</T>
    <T>{route.params?.reason ?? 'Connectez-vous pour retrouver vos commandes, vos favoris et vos avantages NÉVARYS PRIVILÈGE.'}</T>
    {error ? <Notice text={error} /> : null}
    <Field label="Adresse e-mail" value={email} onChangeText={setEmail} autoCapitalize="none" autoCorrect={false}
      keyboardType="email-address" textContentType="username" autoComplete="email" returnKeyType="next" />
    <Field label="Mot de passe" value={password} onChangeText={setPassword} secret textContentType="password" autoComplete="current-password"
      returnKeyType="go" onSubmitEditing={() => void submit()} />
    <Action quiet onPress={() => navigation.navigate('Forgot')}>Mot de passe oublié</Action>
    <Action quiet onPress={() => navigation.navigate('Register', { redirect })}>Créer un compte</Action>
  </Screen>;
}

export function RegisterScreen({ navigation, route }: Props<'Register'>) {
  const { api } = useSession();
  const [form, setForm] = useState({ firstName: '', lastName: '', email: '', phone: '', password: '' });
  const [newsletter, setNewsletter] = useState(false);
  const [terms, setTerms] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [general, setGeneral] = useState('');
  const set = (k: keyof typeof form) => (v: string) => setForm(f => ({ ...f, [k]: v }));
  const submit = async () => {
    const e: Record<string, string> = {};
    if (!form.firstName.trim()) e.firstName = 'Indiquez votre prénom.';
    if (!emailValide(form.email)) e.email = 'Saisissez une adresse e-mail valide.';
    if (form.phone && !phoneE164(form.phone)) e.phone = 'Numéro camerounais attendu, par exemple 6 99 00 00 00.';
    if (!motDePasseAcceptable(form.password)) e.password = `Au moins ${MOT_DE_PASSE_MIN} caractères, sans uniquement des chiffres.`;
    if (!terms) e.terms = 'Acceptez les conditions de vente pour créer votre compte.';
    setErrors(e); setGeneral('');
    if (Object.keys(e).length) return;
    setBusy(true);
    try {
      await api.register({
        email: form.email.trim().toLowerCase(), password: form.password, firstName: form.firstName.trim(), lastName: form.lastName.trim(),
        phone: form.phone ? phoneE164(form.phone) : undefined, newsletter, acceptedTerms: true,
      });
      navigation.navigate('Verify', { email: form.email.trim().toLowerCase(), redirect: route.params?.redirect });
    } catch (err) {
      const f = fieldErrors(err, {});
      if (Object.keys(f).length) setErrors(f); else setGeneral(errorMessage(err));
    } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void submit()}>Créer mon compte</Action>}>
    <T v="h1" header>Créer votre compte</T>
    <T>Un code à 6 chiffres vous sera envoyé par e-mail pour confirmer votre adresse.</T>
    {general ? <Notice text={general} /> : null}
    <Field label="Prénom" value={form.firstName} onChangeText={set('firstName')} autoComplete="given-name" textContentType="givenName" error={errors.firstName} />
    <Field label="Nom" value={form.lastName} onChangeText={set('lastName')} autoComplete="family-name" textContentType="familyName" />
    <Field label="Adresse e-mail" value={form.email} onChangeText={set('email')} autoCapitalize="none" autoCorrect={false} keyboardType="email-address"
      textContentType="username" autoComplete="email" error={errors.email} />
    <Field label="Téléphone (facultatif)" value={form.phone} onChangeText={set('phone')} keyboardType="phone-pad" autoComplete="tel" textContentType="telephoneNumber"
      hint="Pour la livraison et le Mobile Money." error={errors.phone} />
    <Field label="Mot de passe" value={form.password} onChangeText={set('password')} secret textContentType="newPassword" autoComplete="new-password"
      hint={`Au moins ${MOT_DE_PASSE_MIN} caractères.`} error={errors.password} />
    <Card>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <Switch accessibilityLabel="Recevoir les actualités et offres par e-mail" value={newsletter} onValueChange={setNewsletter}
          trackColor={{ true: colors.gold, false: colors.surface3 }} thumbColor={colors.text} />
        <T style={{ flex: 1 }}>Recevoir les actualités et offres par e-mail (facultatif).</T>
      </View>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <Switch accessibilityLabel="Accepter les conditions de vente" value={terms} onValueChange={setTerms}
          trackColor={{ true: colors.gold, false: colors.surface3 }} thumbColor={colors.text} />
        <T style={{ flex: 1 }}>J’accepte les conditions de vente et la politique de confidentialité.</T>
      </View>
      {errors.terms ? <T v="small" color={colors.error}>{errors.terms}</T> : null}
      {termsUrl ? <Action quiet onPress={() => void Linking.openURL(termsUrl as string)}>Lire les conditions</Action> : null}
    </Card>
  </Screen>;
}

export function VerifyScreen({ route }: Props<'Verify'>) {
  const { email, redirect } = route.params;
  const { api, signIn } = useSession();
  const complete = useCompleteAuth();
  const toast = useToast();
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [wait, setWait] = useState(30);
  const envoyé = useRef(false);

  useEffect(() => {
    if (wait <= 0) return;
    const t = setTimeout(() => setWait(w => w - 1), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  const verify = async (value: string) => {
    if (envoyé.current || value.length !== 6) return;
    envoyé.current = true; setBusy(true); setError('');
    try {
      await signIn(await api.verify(email, value, deviceLabel()));
      toast('Adresse confirmée. Bienvenue chez NÉVARYS !');
      complete(redirect);
    } catch (e) { setError(errorMessage(e)); setCode(''); } finally { setBusy(false); envoyé.current = false; }
  };
  const resend = async () => {
    try { await api.resend(email); toast('Un nouveau code vient d’être envoyé.', 'info'); setWait(30); }
    catch (e) { setError(errorMessage(e)); }
  };
  return <Screen footer={<Action busy={busy} disabled={code.length !== 6} onPress={() => void verify(code)}>Confirmer</Action>}>
    <T v="h1" header>Saisissez votre code</T>
    <T>Nous avons envoyé un code à 6 chiffres à {email}. Il reste valable quelques minutes.</T>
    {error ? <Notice text={error} /> : null}
    <Field label="Code de vérification" value={code} onChangeText={t => { const c = t.replace(/\D/g, '').slice(0, 6); setCode(c); if (c.length === 6) void verify(c); }}
      keyboardType="number-pad" inputMode="numeric" autoComplete="sms-otp" textContentType="oneTimeCode" maxLength={6} autoFocus />
    <Action quiet disabled={wait > 0} onPress={() => void resend()}>{wait > 0 ? `Renvoyer le code (${wait} s)` : 'Renvoyer le code'}</Action>
  </Screen>;
}

export function ForgotScreen({ navigation }: Props<'Forgot'>) {
  const { api } = useSession();
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const submit = async () => {
    if (!emailValide(email)) { setError('Saisissez une adresse e-mail valide.'); return; }
    setBusy(true); setError('');
    try { await api.forgotPassword(email.trim().toLowerCase()); navigation.navigate('Reset', { email: email.trim().toLowerCase() }); }
    catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void submit()}>Recevoir un code</Action>}>
    <T v="h1" header>Mot de passe oublié</T>
    <T>Indiquez l’adresse de votre compte : si elle existe, un code de réinitialisation vous sera envoyé. Par sécurité, la réponse est identique dans tous les cas.</T>
    {error ? <Notice text={error} /> : null}
    <Field label="Adresse e-mail" value={email} onChangeText={setEmail} autoCapitalize="none" autoCorrect={false} keyboardType="email-address" autoComplete="email" textContentType="username" />
  </Screen>;
}

export function ResetScreen({ navigation, route }: Props<'Reset'>) {
  const { api } = useSession();
  const toast = useToast();
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const submit = async () => {
    if (code.length !== 6) { setError('Saisissez le code à 6 chiffres reçu par e-mail.'); return; }
    if (!motDePasseAcceptable(password)) { setError(`Choisissez un mot de passe d’au moins ${MOT_DE_PASSE_MIN} caractères, sans uniquement des chiffres.`); return; }
    setBusy(true); setError('');
    try {
      await api.resetPassword(route.params.email, code, password);
      toast('Mot de passe modifié. Connectez-vous avec le nouveau mot de passe.');
      navigation.popTo('Login');
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  return <Screen footer={<Action busy={busy} onPress={() => void submit()}>Modifier le mot de passe</Action>}>
    <T v="h1" header>Nouveau mot de passe</T>
    <T>Saisissez le code reçu à {route.params.email} puis votre nouveau mot de passe.</T>
    {error ? <Notice text={error} /> : null}
    <Field label="Code de vérification" value={code} onChangeText={t => setCode(t.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" inputMode="numeric" autoComplete="sms-otp" textContentType="oneTimeCode" maxLength={6} />
    <Field label="Nouveau mot de passe" value={password} onChangeText={setPassword} secret textContentType="newPassword" autoComplete="new-password" hint={`Au moins ${MOT_DE_PASSE_MIN} caractères.`} />
  </Screen>;
}
