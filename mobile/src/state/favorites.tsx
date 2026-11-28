// Favoris synchronisés avec le compte (même liste que le web). Mise à jour optimiste, annulée si le serveur refuse.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useToast } from '../ui/feedback';
import { invalidate } from './query';
import { useSession } from './session';

type Ctx = { has: (slug: string) => boolean; toggle: (slug: string) => Promise<boolean | 'auth'>; ready: boolean };
const FavoritesContext = createContext<Ctx | null>(null);

export function FavoritesProvider({ children }: { children: ReactNode }) {
  const { status, api } = useSession();
  const toast = useToast();
  const [slugs, setSlugs] = useState<Set<string>>(new Set());
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let actif = true;
    if (status !== 'member') { setSlugs(new Set()); setReady(status === 'visitor'); return; }
    api.favorites().then(r => { if (actif) { setSlugs(new Set(r.items.map(i => i.slug))); setReady(true); } }).catch(() => { if (actif) setReady(true); });
    return () => { actif = false; };
  }, [status, api]);

  const toggle = useCallback(async (slug: string): Promise<boolean | 'auth'> => {
    if (status !== 'member') return 'auth';
    const voulu = !slugs.has(slug);
    setSlugs(s => { const n = new Set(s); if (voulu) n.add(slug); else n.delete(slug); return n; });
    try {
      await api.setFavorite(slug, voulu);
      invalidate('favorites');
      toast(voulu ? 'Ajouté à vos favoris' : 'Retiré de vos favoris', 'ok');
      return voulu;
    } catch {
      setSlugs(s => { const n = new Set(s); if (voulu) n.delete(slug); else n.add(slug); return n; });
      toast('Impossible de mettre à jour vos favoris. Réessayez.', 'error');
      return !voulu;
    }
  }, [status, slugs, api, toast]);

  const value = useMemo<Ctx>(() => ({ has: s => slugs.has(s), toggle, ready }), [slugs, toggle, ready]);
  return <FavoritesContext.Provider value={value}>{children}</FavoritesContext.Provider>;
}

export function useFavorites() {
  const ctx = useContext(FavoritesContext);
  if (!ctx) throw new Error('FavoritesProvider manquant');
  return ctx;
}
