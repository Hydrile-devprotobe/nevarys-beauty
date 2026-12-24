// Session client : jeton conservé dans le magasin sécurisé, profil en mémoire, API partagée.
// Un 401 (jeton expiré, révoqué, mot de passe changé) ramène proprement à l'état « visiteur ».
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';
import { createApi, type Api } from '../client';
import { appVersion, apiRoot } from '../config';
import { createHttp } from '../http';
import { secure } from '../storage';
import type { AuthSuccess, Customer } from '../types';

const SESSION_KEY = 'nevarys.session.v1';
export const CACHE_PREFIX = 'nevarys.cache.v1:';

type Status = 'loading' | 'visitor' | 'member';
type Ctx = {
  status: Status; customer: Customer | null; api: Api; connected: boolean;
  signIn: (auth: AuthSuccess) => Promise<void>; signOut: (remote?: boolean) => Promise<void>;
  setCustomer: (c: Customer) => void; scope: string;
  /** Vrai quand le serveur a refusé un jeton : l'écran l'explique au lieu de montrer un visiteur sans raison. */
  expired: boolean;
};
export const SESSION_EXPIREE = 'Votre session a expiré. Reconnectez-vous pour continuer.';
const SessionContext = createContext<Ctx | null>(null);

/** Identifiant de périmètre du cache : les données privées d'un compte ne sont jamais relues par un autre. */
export function cacheScope(customer: Customer | null) {
  if (!customer?.email) return 'anon';
  let h = 5381;
  for (const c of customer.email) h = ((h << 5) + h + c.charCodeAt(0)) >>> 0;
  return `u${h.toString(36)}`;
}

export async function clearPrivateCache() {
  try {
    const keys = await AsyncStorage.getAllKeys();
    const privees = keys.filter(k => k.startsWith(`${CACHE_PREFIX}u`));
    if (privees.length) await AsyncStorage.multiRemove(privees);
  } catch { /* stockage indisponible */ }
}

export function SessionProvider({ children, onSignedOut }: { children: ReactNode; onSignedOut?: () => void }) {
  const [status, setStatus] = useState<Status>('loading');
  const [customer, setCustomerState] = useState<Customer | null>(null);
  const [expired, setExpired] = useState(false);
  const tokenRef = useRef<string | null>(null);
  const signOutRef = useRef<(remote?: boolean) => Promise<void>>(async () => undefined);

  const api = useMemo(() => createApi(createHttp({
    baseUrl: apiRoot || 'https://invalide.invalid', token: () => tokenRef.current, appVersion,
    onUnauthorized: () => { if (tokenRef.current) setExpired(true); void signOutRef.current(false); },
  })), []);

  const signOut = useCallback(async (remote = true) => {
    const hadToken = tokenRef.current;
    if (remote && hadToken) await api.logout().catch(() => undefined); // révocation côté serveur, best effort
    tokenRef.current = null;
    setCustomerState(null);
    setStatus('visitor');
    await secure.remove(SESSION_KEY);
    await clearPrivateCache();
    if (hadToken) onSignedOut?.();
  }, [api, onSignedOut]);
  signOutRef.current = signOut;

  const signIn = useCallback(async (auth: AuthSuccess) => {
    tokenRef.current = auth.token;
    setCustomerState(auth.customer);
    setStatus('member');
    setExpired(false);
    await secure.set(SESSION_KEY, JSON.stringify({ token: auth.token, customer: auth.customer })).catch(() => undefined);
  }, []);

  useEffect(() => {
    let actif = true;
    void (async () => {
      const raw = await secure.get(SESSION_KEY);
      if (!actif) return;
      try {
        const saved = raw ? JSON.parse(raw) as { token: string; customer: Customer } : null;
        if (saved?.token && apiRoot) {
          tokenRef.current = saved.token;
          setCustomerState(saved.customer);
          setStatus('member');
          // Revalidation silencieuse : un jeton révoqué ramène à l'état visiteur (onUnauthorized).
          api.profile().then(p => { if (actif) setCustomerState(p); }).catch(() => undefined);
          return;
        }
      } catch { /* session illisible : visiteur */ }
      setStatus('visitor');
    })();
    return () => { actif = false; };
  }, [api]);

  const value = useMemo<Ctx>(() => ({
    status, customer, api, connected: apiRoot.length > 0, signIn, signOut, setCustomer: setCustomerState, scope: cacheScope(customer), expired,
  }), [status, customer, api, signIn, signOut, expired]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error('SessionProvider manquant');
  return ctx;
}
export const useApi = () => useSession().api;
/** Nom d'appareil transmis à la connexion (identifie le jeton dans les réglages de sécurité). */
export const deviceLabel = () => `${Platform.OS} ${Platform.Version ?? ''}`.trim().slice(0, 60);
