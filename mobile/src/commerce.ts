import type { ImageSourcePropType } from 'react-native';
import {
  approvedPaymentUrl, createClient, parseHosts, type ApiProduct, type CheckoutInput, type Order, type Zone,
} from './api';

export { CheckoutRejected, deliverableZones, Uncertain } from './api';
export type { CheckoutInput, Delivery, Operator, Order, OrderStatus, Variant, Zone } from './api';

export type Product = Omit<ApiProduct, 'imageUrl'> & { image: ImageSourcePropType };
export type Cart = Record<string, number>;
export type Catalog = {
  products: Product[]; zones: Zone[];
  featured?: { title: string; eyebrow: string; image?: ImageSourcePropType; demo: boolean };
};

const apiBase = process.env.EXPO_PUBLIC_API_URL?.replace(/\/$/, '');
export const demo = !apiBase;
/** Recette dans un navigateur (tests automatisés) : jamais en production (app.config.js). */
export const webRecette = process.env.EXPO_PUBLIC_RECETTE_WEB === '1';
export const privacyUrl = process.env.EXPO_PUBLIC_PRIVACY_URL;
/** Conditions de vente et de retour : page d'aide de la boutique, sur le même hôte que l'API. */
export const termsUrl = apiBase?.startsWith('https://') ? `${apiBase.replace(/\/api$/, '')}/aide/` : undefined;
const paymentHosts = parseHosts(process.env.EXPO_PUBLIC_PAYMENT_HOSTS);
const client = createClient({ baseUrl: apiBase, paymentHosts });

const demoCatalog: Catalog = {
  products: [
    {
      id: 'eclat', name: 'Sérum Éclat', category: 'Soins', demo: true,
      description: 'Un sérum visage présenté dans un flacon compte-gouttes en verre prune.',
      image: require('../assets/serum.jpg'),
      variants: [{ sku: 'ECLAT-30', label: '30 ml', amount: 14500, available: true }],
    },
    {
      id: 'ambre', name: 'Ambre de Nuit', category: 'Parfums', demo: true,
      description: 'Une eau de parfum aux notes ambrées, dans un flacon en verre fumé.',
      image: require('../assets/parfum.jpg'),
      variants: [
        { sku: 'AMBRE-30', label: '30 ml', amount: 22000, available: true },
        { sku: 'AMBRE-50', label: '50 ml', amount: 32000, available: true },
      ],
    },
    {
      id: 'velours', name: 'Crème Velours', category: 'Soins', demo: true,
      description: 'Une crème visage à la texture enveloppante, présentée en pot.',
      image: require('../assets/creme.jpg'),
      variants: [{ sku: 'VELOURS-50', label: '50 ml', amount: 12500, available: true }],
    },
  ],
  zones: [
    { id: 'douala-pilote', label: 'Douala', fee: 1500, delay: '24 à 48 h', areas: ['Akwa', 'Bonapriso', 'Bonamoussadi'] },
    { id: 'yaounde-pilote', label: 'Yaoundé', fee: 2000, delay: '48 à 72 h', areas: ['Bastos', 'Essos'] },
  ],
};

export function price(amount: number) {
  return `${String(amount).replace(/\B(?=(\d{3})+(?!\d))/g, ' ')} FCFA`;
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

export function paymentUrl(value?: string) {
  return approvedPaymentUrl(value, paymentHosts);
}

export async function loadCatalog(): Promise<Catalog> {
  if (demo) return demoCatalog;
  const { products, zones, featured } = await client.catalog();
  return {
    zones,
    featured: featured && { ...featured, image: featured.imageUrl ? { uri: featured.imageUrl } : undefined },
    products: products.map(({ imageUrl, ...product }) => ({
      ...product, image: imageUrl ? { uri: imageUrl } : require('../assets/brand.png'),
    })),
  };
}

export async function createCheckout(input: CheckoutInput, key: string): Promise<Order> {
  if (demo) {
    const id = key.slice(0, 8).toUpperCase();
    const zone = demoCatalog.zones.find(z => z.id === input.zoneId);
    return {
      id, reference: `DÉMO-${id}`, token: '', amount: input.expectedAmount, status: 'pending',
      delivery: zone && { zone: zone.label, area: input.customer.area, fee: zone.fee, delay: zone.delay },
    };
  }
  return client.checkout(input, key);
}

export async function refreshOrder(order: Order): Promise<Order> {
  if (demo) return order;
  return client.order(order);
}
