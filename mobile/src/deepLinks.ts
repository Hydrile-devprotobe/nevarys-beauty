// Liens profonds (module pur, testé) : schéma `nevarys://` et liens https de la boutique → écran de l'application.
// Les URL inconnues ou mal formées sont ignorées (jamais d'écran arbitraire ni de redirection ouverte).
export type DeepLink =
  | { screen: 'Product'; slug: string } | { screen: 'Collection'; slug: string } | { screen: 'Order'; reference: string }
  | { screen: 'Subscription'; id: number } | { screen: 'Box'; slug: string } | { screen: 'Coffret'; slug: string }
  | { screen: 'Promotions' } | { screen: 'Referral'; code?: string } | { screen: 'Shop' } | { screen: 'Loyalty' }
  | { screen: 'Messages' } | { screen: 'Notifications' } | { screen: 'GiftCards' }
  | { screen: 'Universe' } | { screen: 'Cart' } | { screen: 'Concierge' } | { screen: 'Account' } | { screen: 'Orders' }
  | { screen: 'Articles' } | { screen: 'Article'; slug: string };

const SLUG = /^[a-z0-9][a-z0-9-]{0,139}$/;
const REFERENCE = /^[A-Za-z0-9-]{4,16}$/;

export function parseDeepLink(url: string, allowedHosts: string[] = []): DeepLink | null {
  let path = '';
  try {
    const parsed = new URL(url);
    if (parsed.protocol === 'nevarys:') path = `${parsed.hostname}${parsed.pathname}`;
    else if (parsed.protocol === 'https:' && allowedHosts.includes(parsed.hostname.toLowerCase()) && !parsed.username && !parsed.port) path = parsed.pathname;
    else return null;
  } catch { return null; }
  let parts: string[];
  try { parts = path.split('/').filter(Boolean).map(p => decodeURIComponent(p)); } catch { return null; } // « %E0%A4%A » : adresse mal formée
  const [a, b, c] = parts;
  const slug = (v?: string) => (v && SLUG.test(v) ? v : null);
  if (a === 'produit' || a === 'product') { const s = slug(b); return s ? { screen: 'Product', slug: s } : null; }
  if (a === 'collection' || a === 'collections') { const s = slug(b); return s ? { screen: 'Collection', slug: s } : null; }
  if (a === 'box') { const s = slug(b); return s ? { screen: 'Box', slug: s } : null; }
  if (a === 'coffrets' || a === 'coffret') { const s = slug(b); return s ? { screen: 'Coffret', slug: s } : null; }
  if (a === 'commande' || a === 'order' || (a === 'compte' && b === 'commandes')) {
    const ref = a === 'compte' ? c : b;
    return ref && REFERENCE.test(ref) ? { screen: 'Order', reference: ref } : null;
  }
  if (a === 'compte' && b === 'abonnements' && c && /^\d{1,9}$/.test(c)) return { screen: 'Subscription', id: Number(c) };
  if (a === 'promotions') return { screen: 'Promotions' };
  if (a === 'parrainage') return { screen: 'Referral', code: b && /^[A-Za-z0-9]{4,20}$/.test(b) ? b.toUpperCase() : undefined };
  if (a === 'boutique') return { screen: 'Shop' };
  if (a === 'compte' && b === 'fidelite') return { screen: 'Loyalty' };
  if (a === 'compte' && (b === 'messagerie' || b === 'messages')) return { screen: 'Messages' };
  if (a === 'compte' && b === 'notifications') return { screen: 'Notifications' };
  if (a === 'compte' && (b === 'cartes-cadeaux' || b === 'cartes')) return { screen: 'GiftCards' };
  if (a === 'univers') return { screen: 'Universe' };
  if (a === 'panier') return { screen: 'Cart' };
  if (a === 'assistant') return { screen: 'Concierge' };
  if (a === 'suivi') return { screen: 'Orders' };
  if (a === 'conseils') { if (!b) return { screen: 'Articles' }; const s = slug(b); return s ? { screen: 'Article', slug: s } : null; }
  if (a === 'compte' && !b) return { screen: 'Account' };
  return null;
}

/** Lien de partage public d'un produit (page de la boutique, ouvrable sans l'application). */
export function productShareUrl(siteUrl: string, slug: string) {
  return `${siteUrl.replace(/\/+$/, '')}/produit/${encodeURIComponent(slug)}/`;
}
