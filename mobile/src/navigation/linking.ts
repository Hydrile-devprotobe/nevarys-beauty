// Liens profonds → pile d'écrans (module pur, testé). L'écran cible est toujours précédé de l'accueil pour que « retour » ait un sens.
import { parseDeepLink, type DeepLink } from '../deepLinks.ts';

export type RouteSpec = { name: string; params?: object };

export function routesForLink(link: DeepLink): RouteSpec[] {
  const tabs = (screen?: string): RouteSpec => ({ name: 'Tabs', params: screen ? { screen } : undefined });
  switch (link.screen) {
    case 'Product': return [tabs(), { name: 'Product', params: { slug: link.slug } }];
    case 'Collection': return [tabs('Universe'), { name: 'Collection', params: { slug: link.slug } }];
    case 'Order': return [tabs('Account'), { name: 'Orders' }, { name: 'Order', params: { reference: link.reference } }];
    case 'Subscription': return [tabs('Account'), { name: 'Subscriptions' }, { name: 'Subscription', params: { id: link.id } }];
    case 'Box': return [tabs('Universe'), { name: 'Boxes' }, { name: 'Box', params: { slug: link.slug } }];
    case 'Coffret': return [tabs('Universe'), { name: 'Coffrets' }, { name: 'Coffret', params: { slug: link.slug } }];
    case 'Promotions': return [tabs('Universe'), { name: 'Promotions' }];
    case 'Referral': return [tabs('Account'), { name: 'Club' }, { name: 'Referral', params: link.code ? { code: link.code } : undefined }];
    case 'Shop': return [tabs('Shop')];
    case 'Loyalty': return [tabs('Account'), { name: 'Club' }];
    case 'Messages': return [tabs('Account'), { name: 'Messages' }];
    case 'Notifications': return [tabs('Account'), { name: 'Notifications' }];
    case 'GiftCards': return [tabs('Account'), { name: 'GiftCards' }];
    case 'Universe': return [tabs('Universe')];
    case 'Cart': return [tabs('Cart')];
    case 'Account': return [tabs('Account')];
    case 'Orders': return [tabs('Account'), { name: 'Orders' }];
    case 'Concierge': return [tabs(), { name: 'Concierge' }];
    case 'Articles': return [tabs('Universe'), { name: 'Articles' }];
    case 'Article': return [tabs('Universe'), { name: 'Articles' }, { name: 'Article', params: { slug: link.slug } }];
  }
}

/** URL entrante → pile d'écrans, ou null si l'adresse n'est pas reconnue (elle est alors ignorée). */
export function stateForUrl(url: string, hosts: string[]): { routes: RouteSpec[] } | null {
  const link = parseDeepLink(url, hosts);
  return link ? { routes: routesForLink(link) } : null;
}
