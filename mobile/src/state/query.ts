// Lecture de données avec cache hors connexion : on affiche tout de suite la dernière réponse connue (même ancienne),
// on la rafraîchit en arrière-plan, et on signale clairement quand elle n'a pas pu être mise à jour.
// Les données privées sont cloisonnées par compte et effacées à la déconnexion (voir session.tsx).
import { useIsFocused } from '@react-navigation/native';
import { useCallback, useEffect, useRef, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { ApiError } from '../http';
import { useReprise } from './reprise';
import { CACHE_PREFIX, useSession } from './session';

type Entry<T> = { at: number; data: T };
const memory = new Map<string, Entry<unknown>>();
const inflight = new Map<string, Promise<unknown>>();

export type QueryState<T> = {
  data: T | undefined; error: ApiError | null; loading: boolean; refreshing: boolean;
  /** Réponse issue du cache alors que le serveur n'a pas pu être joint. */
  stale: boolean; refetch: () => Promise<void>; setData: (updater: (old: T | undefined) => T | undefined) => void;
};

export function useQuery<T>(key: string, fetcher: () => Promise<T>, options: { ttlMs?: number; enabled?: boolean; private?: boolean } = {}): QueryState<T> {
  const { scope } = useSession();
  const privé = options.private ?? false;
  const fullKey = `${CACHE_PREFIX}${privé ? scope : 'anon'}:${key}`;
  const ttl = options.ttlMs ?? 60_000;
  const enabled = options.enabled ?? true;
  const initial = memory.get(fullKey) as Entry<T> | undefined;
  const [data, setDataState] = useState<T | undefined>(initial?.data);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(enabled && !initial);
  const [refreshing, setRefreshing] = useState(false);
  const [stale, setStale] = useState(false);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const montée = useRef(true);
  useEffect(() => { montée.current = true; return () => { montée.current = false; }; }, []);

  const load = useCallback(async (force: boolean, fromPull = false) => {
    const known = memory.get(fullKey) as Entry<T> | undefined;
    if (!force && known && Date.now() - known.at < ttl) { setDataState(known.data); setError(null); setStale(false); setLoading(false); return; }
    if (fromPull) setRefreshing(true); else if (!known) setLoading(true);
    let promise = inflight.get(fullKey) as Promise<T> | undefined;
    if (!promise) {
      promise = fetcherRef.current().finally(() => inflight.delete(fullKey));
      inflight.set(fullKey, promise);
    }
    try {
      const fresh = await promise;
      const entry = { at: Date.now(), data: fresh };
      memory.set(fullKey, entry);
      void AsyncStorage.setItem(fullKey, JSON.stringify(entry)).catch(() => undefined);
      if (!montée.current) return;
      setDataState(fresh); setError(null); setStale(false);
    } catch (e) {
      if (!montée.current) return;
      const err = e instanceof ApiError ? e : new ApiError(0, 'offline', 'Connexion interrompue.', { offline: true });
      setError(err);
      if (memory.get(fullKey) || data !== undefined) setStale(true);
    } finally {
      if (montée.current) { setLoading(false); setRefreshing(false); }
    }
  }, [fullKey, ttl, data]);

  useEffect(() => {
    if (!enabled) return;
    let actif = true;
    void (async () => {
      if (!memory.get(fullKey)) {
        try {
          const raw = await AsyncStorage.getItem(fullKey);
          if (raw && actif) {
            const entry = JSON.parse(raw) as Entry<T>;
            memory.set(fullKey, entry);
            setDataState(entry.data);
          }
        } catch { /* cache illisible : ignoré */ }
      }
      if (actif) await load(false);
    })();
    return () => { actif = false; };
    // `load` change avec `data` : on ne relance pas la lecture à chaque mise à jour des données.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fullKey, enabled]);

  // Retour sur l'écran (après une écriture ailleurs) : relecture si l'entrée a été invalidée ou a dépassé sa durée de validité.
  const focused = useIsFocused();
  const premier = useRef(true);
  useEffect(() => {
    if (premier.current) { premier.current = false; return; }
    if (focused && enabled) void load(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focused]);

  // Reprise : retour du réseau ou de l'application au premier plan. Une lecture en échec est relancée sans attendre un geste.
  useReprise(() => { if (focused && enabled) void load(error !== null || stale); });

  const setData = useCallback((updater: (old: T | undefined) => T | undefined) => {
    setDataState(old => {
      const next = updater(old);
      if (next !== undefined) memory.set(fullKey, { at: Date.now(), data: next });
      return next;
    });
  }, [fullKey]);

  return { data, error, loading, refreshing, stale, refetch: () => load(true, true), setData };
}

/** Invalide une entrée (après une écriture : avis déposé, commande annulée…). */
export function invalidate(prefix: string) {
  for (const k of [...memory.keys()]) if (k.includes(prefix)) memory.delete(k);
}
