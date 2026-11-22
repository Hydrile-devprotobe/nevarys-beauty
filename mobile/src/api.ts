// Client de l'API commune NÉVARYS (même serveur, même stock que la boutique web).
// Module pur, sans dépendance React Native : testé sous Node contre le serveur
// de recette (mobile/tests). Les clés de paiement restent côté serveur.

export type Variant = { sku: string; label: string; amount: number; available: boolean };
export type ApiProduct = {
  id: string; name: string; category: string; description: string; imageUrl?: string;
  variants: Variant[]; zoneIds?: string[]; demo: boolean;
};
export type Zone = { id: string; label: string; fee: number; delay?: string; areas: string[] };
export type Featured = { title: string; eyebrow: string; imageUrl?: string; demo: boolean };
export type ApiCatalog = { products: ApiProduct[]; zones: Zone[]; featured?: Featured };
export type Operator = 'mtn' | 'orange';
export type CheckoutInput = {
  lines: { sku: string; quantity: number; expectedUnitAmount: number }[];
  customer: { name: string; phone: string; area: string; landmark: string; email: string };
  country: 'CM'; currency: 'XAF'; zoneId: string; operator: Operator; expectedAmount: number;
  acceptedTerms: true;
};
export type OrderStatus = 'pending' | 'paid' | 'failed' | 'expired' | 'review';
export type Fulfillment = 'preparing' | 'shipped' | 'delivered';
export type Delivery = { zone: string; area: string; fee: number; delay?: string; carrier?: string; trackingNumber?: string };
export type Order = {
  id: string; reference: string; token: string; amount: number; status: OrderStatus;
  paymentUrl?: string; fulfillment?: Fulfillment; delivery?: Delivery;
};

export const statuses: OrderStatus[] = ['pending', 'paid', 'failed', 'expired', 'review'];

/** Refus métier sans opération financière (409 prix ou stock, 422 coordonnées) : le panier peut être corrigé. */
export class CheckoutRejected extends Error {
  readonly kind: 'changed' | 'invalid';
  readonly fields: string[];
  constructor(kind: 'changed' | 'invalid', message: string, fields: string[] = []) {
    super(message);
    this.kind = kind;
    this.fields = fields;
  }
}

/** Réponse absente ou illisible : la tentative est conservée et rejouée avec la même clé. */
export class Uncertain extends Error {}

export type ClientOptions = {
  baseUrl?: string;
  paymentHosts?: string[];
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
};

function isAmount(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

function text(value: unknown, max = 200) {
  return typeof value === 'string' ? value.slice(0, max) : '';
}

export function parseHosts(list: string | undefined) {
  return (list ?? '').split(',').map(host => host.trim().toLowerCase()).filter(Boolean);
}

/** Seules les pages HTTPS des hôtes approuvés s'ouvrent (sans port ni identifiants). */
export function approvedPaymentUrl(value: unknown, hosts: string[]) {
  if (typeof value !== 'string' || !value) return undefined;
  try {
    const url = new URL(value);
    if (url.protocol === 'https:' && !url.username && !url.password && !url.port && hosts.includes(url.hostname.toLowerCase())) {
      return url.toString();
    }
  } catch {
    // Une URL mal formée ne doit jamais être ouverte.
  }
  return undefined;
}

export function parseCatalog(payload: unknown): ApiCatalog {
  const data = payload as { currency?: unknown; products?: unknown; zones?: unknown };
  if (!data || data.currency !== 'XAF' || !Array.isArray(data.products) || !Array.isArray(data.zones)) {
    throw new Error('Le catalogue est momentanément indisponible.');
  }
  const products = data.products.map((raw: Record<string, unknown>) => {
    const variants = Array.isArray(raw.variants) ? raw.variants as Record<string, unknown>[] : [];
    if (!text(raw.id) || !text(raw.name) || !variants.length ||
        variants.some(v => !text(v.sku) || !isAmount(v.amount) || typeof v.available !== 'boolean')) {
      throw new Error('Le catalogue est momentanément indisponible.');
    }
    const imageUrl = text(raw.imageUrl, 500);
    return {
      id: text(raw.id), name: text(raw.name), category: text(raw.category), description: text(raw.description, 600),
      imageUrl: imageUrl.startsWith('https://') ? imageUrl : undefined,
      variants: variants.map(v => ({ sku: text(v.sku), label: text(v.label), amount: v.amount as number, available: v.available as boolean })),
      zoneIds: Array.isArray(raw.zoneIds) ? raw.zoneIds.map(id => text(id)).filter(Boolean) : undefined,
      demo: raw.demo === true,
    };
  });
  const zones = (data.zones as Record<string, unknown>[])
    .filter(zone => text(zone.id) && text(zone.label) && isAmount(zone.fee))
    .map(zone => ({
      id: text(zone.id), label: text(zone.label), fee: zone.fee as number, delay: text(zone.delay) || undefined,
      areas: Array.isArray(zone.areas) ? zone.areas.map(area => text(area, 80)).filter(Boolean) : [],
    }));
  const raw = data as { featured?: Record<string, unknown> };
  const image = text(raw.featured?.imageUrl, 500);
  const featured = raw.featured ? {
    title: text(raw.featured.title, 80), eyebrow: text(raw.featured.eyebrow, 80),
    imageUrl: image.startsWith('https://') ? image : undefined, demo: raw.featured.demo === true,
  } : undefined;
  return { products, zones, featured };
}

export function parseOrder(payload: unknown, hosts: string[]): Order {
  const data = payload as Record<string, unknown>;
  if (!data || !text(data.id) || !text(data.reference) || data.currency !== 'XAF' || !isAmount(data.amount) ||
      !statuses.includes(data.status as OrderStatus)) {
    throw new Uncertain('Le statut du paiement est indisponible.');
  }
  const raw = data.delivery as Record<string, unknown> | undefined;
  const delivery = raw && isAmount(raw.fee) ? {
    zone: text(raw.zone), area: text(raw.area), fee: raw.fee as number, delay: text(raw.delay) || undefined,
    carrier: text(raw.carrier) || undefined, trackingNumber: text(raw.trackingNumber) || undefined,
  } : undefined;
  const fulfillment = ['preparing', 'shipped', 'delivered'].includes(data.fulfillment as string) ? data.fulfillment as Fulfillment : undefined;
  return {
    id: text(data.id), reference: text(data.reference), token: text(data.token, 300), amount: data.amount as number,
    status: data.status as OrderStatus, paymentUrl: approvedPaymentUrl(data.paymentUrl, hosts), fulfillment, delivery,
  };
}

/** Zones où tout le panier peut être livré (les parfums peuvent être limités à certaines zones). */
export function deliverableZones(zones: Zone[], products: { zoneIds?: string[] }[]) {
  return zones.filter(zone => products.every(product => !product.zoneIds || product.zoneIds.includes(zone.id)));
}

export function createClient(options: ClientOptions) {
  const base = options.baseUrl?.replace(/\/$/, '') ?? '';
  const hosts = options.paymentHosts ?? [];
  const fetchImpl = options.fetchImpl ?? fetch;
  const secure = base.startsWith('https://');

  async function request(path: string, init: RequestInit = {}) {
    if (!secure) throw new Error('La boutique est momentanément indisponible.');
    const abort = new AbortController();
    const timer = setTimeout(() => abort.abort(), options.timeoutMs ?? 12000);
    let response: Response;
    try {
      response = await fetchImpl(`${base}${path}`, {
        ...init, signal: abort.signal, headers: { Accept: 'application/json', ...init.headers },
      });
    } catch {
      throw new Uncertain('Connexion interrompue.');
    } finally {
      clearTimeout(timer);
    }
    let payload: Record<string, unknown> = {};
    try { payload = await response.json(); } catch { /* corps vide ou illisible */ }
    return { status: response.status, payload };
  }

  return {
    async catalog() {
      const { status, payload } = await request('/catalog');
      if (status !== 200) throw new Error('Le catalogue est momentanément indisponible.');
      return parseCatalog(payload);
    },

    /** Même clé et mêmes données : le serveur renvoie la même commande (aucun second paiement). */
    async checkout(input: CheckoutInput, idempotencyKey: string) {
      if (idempotencyKey.length < 8 || idempotencyKey.length > 100) throw new Error('Clé d’idempotence invalide.');
      const { status, payload } = await request('/checkouts', {
        method: 'POST', body: JSON.stringify(input),
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': idempotencyKey },
      });
      const message = text(payload.message, 300);
      const fields = Array.isArray(payload.fields) ? payload.fields.map(f => text(f)) : [];
      if (status === 409) {
        throw new CheckoutRejected('changed', message || 'Le prix ou le stock a changé. Vérifiez votre panier.', fields);
      }
      if (status === 422) {
        throw new CheckoutRejected('invalid', message || 'Vérifiez vos coordonnées et la zone de livraison.', fields);
      }
      if (status !== 200 && status !== 201) throw new Uncertain('Le service ne répond pas.');
      const order = parseOrder(payload, hosts);
      if (!order.token) throw new Uncertain('La référence de suivi est indisponible.');
      return order;
    },

    /** Statut vérifié par le serveur ; le jeton ne donne accès qu'à cette commande. */
    async order(current: Order) {
      const { status, payload } = await request(`/checkouts/${encodeURIComponent(current.id)}`, {
        headers: { Authorization: `Bearer ${current.token}` },
      });
      if (status === 404) throw new Error('Commande introuvable avec ce lien de suivi.');
      if (status !== 200) throw new Uncertain('Le service ne répond pas.');
      const verified = parseOrder(payload, hosts);
      if (verified.id !== current.id || verified.amount !== current.amount || verified.reference !== current.reference) {
        throw new Error('Le statut du paiement doit être vérifié par le service client.');
      }
      return { ...verified, token: current.token };
    },
  };
}
