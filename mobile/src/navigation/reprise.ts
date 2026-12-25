// Reprise au dernier écran (module pur, testé) : quand le système a fermé l'application, on retrouve sa place.
// Seuls des écrans publics sont mémorisés, avec des paramètres vérifiés ; jamais une commande, un paiement, un compte ou un jeton.
import { ONGLETS } from './onglets.ts';

export type Route = { name: string; params?: Record<string, unknown> };
export type Place = { a: number; routes: Route[] };

const DUREE_MS = 30 * 60_000;
const SLUG = /^[a-z0-9][a-z0-9-]{0,139}$/;
const TITRE = (v: unknown) => typeof v === 'string' && v.length <= 80;
type Regle = Record<string, (v: unknown) => boolean>;
const slug = (v: unknown) => typeof v === 'string' && SLUG.test(v);
const PUBLICS: Record<string, Regle> = {
  Tabs: { screen: v => ONGLETS.some(o => o.nom === v) },
  Catalog: { category: slug, brand: slug, family: slug, title: TITRE, sort: v => typeof v === 'string' && /^[a-z-]{1,30}$/.test(v) },
  Product: { slug }, Collection: { slug }, Collections: {}, Taxonomy: { kind: v => v === 'brands' || v === 'families' },
  Promotions: {}, Articles: {}, Article: { slug }, Coffrets: {}, Coffret: { slug }, Boxes: {}, Box: { slug }, Help: {}, About: {},
};
const EXIGES: Record<string, string> = { Product: 'slug', Collection: 'slug', Article: 'slug', Coffret: 'slug', Box: 'slug', Taxonomy: 'kind' };

function propre(r: Route): Route | null {
  const regle = PUBLICS[r.name];
  if (!regle) return null;
  const params = Object.fromEntries(Object.entries(r.params ?? {}).filter(([k, v]) => regle[k]?.(v)));
  const exige = EXIGES[r.name];
  if (exige && !(exige in params)) return null;
  return Object.keys(params).length ? { name: r.name, params } : { name: r.name };
}
function garder(routes: Route[]): Route[] {
  const suite: Route[] = [];
  for (const r of routes) { const p = propre(r); if (!p) break; suite.push(p); } // on s'arrête au premier écran privé
  return suite[0]?.name === 'Tabs' ? suite : [];
}

type Etat = { index?: number; routes: { name: string; params?: object; state?: { index?: number; routes: { name: string }[] } }[] };
/** État de navigation → place à mémoriser (onglet actif et écrans publics ouverts au-dessus). */
export function placeActuelle(etat: Etat | undefined, maintenant: number): Place | null {
  if (!etat) return null;
  const routes = garder(etat.routes.slice(0, (etat.index ?? etat.routes.length - 1) + 1).map(r => {
    const onglet = r.state?.routes[r.state.index ?? 0]?.name ?? (r.params as { screen?: string } | undefined)?.screen;
    return { name: r.name, params: (r.name === 'Tabs' ? (onglet ? { screen: onglet } : undefined) : r.params) as Record<string, unknown> | undefined };
  }));
  return routes.length ? { a: maintenant, routes } : null;
}
/** Place mémorisée → état initial, ou undefined si elle est absente, trop ancienne ou altérée. */
export function placeARendre(brut: string | null, maintenant: number): { routes: Route[] } | undefined {
  try {
    const p = brut ? JSON.parse(brut) as Place : null;
    if (!p || !Array.isArray(p.routes) || !(maintenant - p.a >= 0 && maintenant - p.a < DUREE_MS)) return undefined;
    const routes = garder(p.routes.slice(0, 12));
    return routes.length === p.routes.length ? { routes } : undefined;
  } catch { return undefined; }
}
