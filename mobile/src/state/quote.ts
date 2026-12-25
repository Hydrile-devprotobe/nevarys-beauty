// Devis serveur du panier (remises, carte cadeau, livraison, total) : recalculé quand le panier, les codes ou la zone changent.
// Le total affiché vient toujours du serveur ; sans réseau on n'affiche qu'un sous-total indicatif.
import { useEffect, useRef, useState } from 'react';
import { toQuoteLines } from '../cartLogic';
import { ApiError } from '../http';
import type { Quote } from '../types';
import { delais } from '../delais';
import { useCart } from './cart';
import { useReprise } from './reprise';
import { useSession } from './session';

export function useQuote(zoneId?: string, email?: string) {
  const { api } = useSession();
  const { cart } = useCart();
  const [quote, setQuote] = useState<Quote | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [tick, setTick] = useState(0);
  const id = useRef(0);
  const signature = JSON.stringify([toQuoteLines(cart), cart.promoCode, cart.giftCardCode, zoneId, email]);

  useEffect(() => {
    if (!cart.lines.length) { setQuote(null); setError(null); return; }
    const mine = ++id.current;
    setLoading(true);
    const t = setTimeout(() => {
      api.quote({ lines: toQuoteLines(cart), zoneId, promoCode: cart.promoCode || undefined, giftCardCode: cart.giftCardCode || undefined, email: email || undefined })
        .then(q => { if (mine === id.current) { setQuote(q); setError(null); } })
        .catch(e => { if (mine === id.current) setError(e instanceof ApiError ? e : new ApiError(0, 'offline', '', { offline: true })); })
        .finally(() => { if (mine === id.current) setLoading(false); });
    }, delais.devis);
    return () => clearTimeout(t);
    // La signature résume tout ce qui influence le devis.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature, tick, api]);

  const refresh = () => setTick(n => n + 1);
  useReprise(() => { if (error || !quote) refresh(); });
  return { quote, loading, error, refresh };
}
