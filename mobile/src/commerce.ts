import type { ImageSourcePropType } from 'react-native';

export type Variant = { sku: string; label: string; amount: number; available: boolean };
export type Product = {
  id: string; name: string; category: string; description: string;
  image: ImageSourcePropType; variants: Variant[];
};
export type Cart = Record<string, number>;
export type Zone = { id: string; label: string; fee: number };
export type Catalog = { products: Product[]; zones: Zone[] };
export type Operator = 'mtn' | 'orange';
export type CheckoutInput = {
  lines: { sku: string; quantity: number; expectedUnitAmount: number }[];
  customer: { name: string; phone: string; area: string; landmark: string; email: string };
  country: 'CM'; currency: 'XAF'; zoneId: string; operator: Operator; expectedAmount: number;
};
export type OrderStatus = 'pending' | 'paid' | 'failed' | 'expired' | 'review';
export type Order = {
  id: string; reference: string; token: string; amount: number; status: OrderStatus;
  paymentUrl?: string; fulfillment?: 'preparing' | 'shipped' | 'delivered';
};

const apiBase = process.env.EXPO_PUBLIC_API_URL?.replace(/\/$/, '');
export const demo = !apiBase;
export const privacyUrl = process.env.EXPO_PUBLIC_PRIVACY_URL;
const paymentHostList: string = process.env.EXPO_PUBLIC_PAYMENT_HOSTS ?? '';
const paymentHosts = paymentHostList.split(',')
  .map(host => host.trim().toLowerCase()).filter(Boolean);

const demoCatalog: Catalog = {
  products: [
    {
      id: 'eclat', name: 'Sérum Éclat', category: 'Soins',
      description: 'Un sérum visage présenté dans un flacon compte-gouttes en verre prune.',
      image: require('../assets/serum.jpg'),
      variants: [{ sku: 'ECLAT-30', label: '30 ml', amount: 14500, available: true }],
    },
    {
      id: 'ambre', name: 'Ambre de Nuit', category: 'Parfums',
      description: 'Une eau de parfum aux notes ambrées, dans un flacon en verre fumé.',
      image: require('../assets/parfum.jpg'),
      variants: [
        { sku: 'AMBRE-30', label: '30 ml', amount: 22000, available: true },
        { sku: 'AMBRE-50', label: '50 ml', amount: 32000, available: true },
      ],
    },
    {
      id: 'velours', name: 'Crème Velours', category: 'Soins',
      description: 'Une crème visage à la texture enveloppante, présentée en pot.',
      image: require('../assets/creme.jpg'),
      variants: [{ sku: 'VELOURS-50', label: '50 ml', amount: 12500, available: true }],
    },
  ],
  zones: [{ id: 'douala-pilote', label: 'Douala', fee: 1500 }, { id: 'yaounde-pilote', label: 'Yaoundé', fee: 2000 }],
};

export function price(amount: number) {
  return `${String(amount).replace(/\B(?=(\d{3})+(?!\d))/g, '\u202f')} FCFA`;
}

export function selectedLines(catalog: Catalog | undefined, cart: Cart) {
  return (catalog?.products ?? []).flatMap(product => product.variants
    .filter(variant => Number.isInteger(cart[variant.sku]) && cart[variant.sku] > 0)
    .map(variant => ({ product, variant, quantity: cart[variant.sku] })));
}

export function phoneNumber(value: string) {
  const digits = value.replace(/[ .-]/g, '').replace(/^(?:\+237|00237)/, '');
  return /^6\d{8}$/.test(digits) ? `+237${digits}` : undefined;
}

async function request(path: string, init: RequestInit = {}) {
  if (!apiBase || !apiBase.startsWith('https://')) throw new Error('La boutique est momentanément indisponible.');
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), 12000);
  try {
    const response = await fetch(`${apiBase}${path}`, {
      ...init, signal: abort.signal, headers: { Accept: 'application/json', ...init.headers },
    });
    if (response.status === 409 && path === '/checkouts') {
      throw new CheckoutRejected('Le prix ou le stock a changé. Vérifiez votre panier.');
    }
    if (response.status === 422 && path === '/checkouts') {
      throw new CheckoutRejected('La commande a été refusée. Vérifiez vos coordonnées et la zone de livraison.');
    }
    if (!response.ok) throw new Error('Le service ne répond pas. Réessayez dans quelques instants.');
    return await response.json();
  } finally {
    clearTimeout(timer);
  }
}

export class CheckoutRejected extends Error {}

function isAmount(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

export function paymentUrl(value?: string) {
  if (!value) return undefined;
  try {
    const url = new URL(value);
    if (url.protocol === 'https:' && !url.username && !url.password && !url.port && paymentHosts.includes(url.hostname.toLowerCase())) {
      return url.toString();
    }
  } catch {
    // Une URL mal formée ne doit jamais être ouverte.
  }
  return undefined;
}

export async function loadCatalog(): Promise<Catalog> {
  if (demo) return demoCatalog;
  const payload = await request('/catalog');
  if (!Array.isArray(payload.products) || !Array.isArray(payload.zones) || payload.currency !== 'XAF') {
    throw new Error('Le catalogue est momentanément indisponible.');
  }
  const products = payload.products.map((item: Omit<Product, 'image'> & { imageUrl: string }) => {
    if (!item.name || !item.id || !Array.isArray(item.variants) || !item.variants.length ||
        item.variants.some(variant => !variant.sku || !isAmount(variant.amount))) {
      throw new Error('Le catalogue est momentanément indisponible.');
    }
    const image = item.imageUrl?.startsWith('https://') ? { uri: item.imageUrl } : require('../assets/brand.png');
    return { ...item, image };
  });
  const zones = payload.zones.filter((zone: Zone) => zone.id && zone.label && isAmount(zone.fee));
  return { products, zones };
}

function parseOrder(payload: Order & { currency?: string }): Order {
  if (!payload.id || !payload.reference || payload.currency !== 'XAF' || !isAmount(payload.amount) ||
      !['pending', 'paid', 'failed', 'expired', 'review'].includes(payload.status)) {
    throw new Error('Le statut du paiement est indisponible.');
  }
  return { id: payload.id, reference: payload.reference, token: payload.token, amount: payload.amount,
    status: payload.status, paymentUrl: paymentUrl(payload.paymentUrl), fulfillment: payload.fulfillment };
}

export async function createCheckout(input: CheckoutInput, key: string): Promise<Order> {
  if (demo) {
    const id = key.slice(0, 8).toUpperCase();
    return { id, reference: `DÉMO-${id}`, token: '', amount: input.expectedAmount, status: 'pending' };
  }
  const payload = await request('/checkouts', {
    method: 'POST', body: JSON.stringify(input),
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
  });
  const order = parseOrder(payload);
  if (!order.token) throw new Error('La référence de suivi est indisponible.');
  return order;
}

export async function refreshOrder(order: Order): Promise<Order> {
  if (demo) return order;
  const payload = await request(`/checkouts/${encodeURIComponent(order.id)}`, {
    headers: { Authorization: `Bearer ${order.token}` },
  });
  const verified = parseOrder(payload);
  if (verified.id !== order.id || verified.amount !== order.amount || verified.reference !== order.reference) {
    throw new Error('Le statut du paiement doit être vérifié par le service client.');
  }
  return { ...verified, token: order.token };
}
