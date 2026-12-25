// Client typé de l'API mobile v1 : un point d'entrée par fonction. Module pur, testé sous Node avec un faux fetch.
// L'identité vient du jeton ; aucune donnée d'un autre client n'est atteignable. Voir core/api_*.py côté serveur.
import { withQuery, type Http } from './http.ts';
import type {
  Address, AddressInput, AppConfig, AppNotification, Article, ArticleDetail, AuthSuccess, BoxDetail, BundleCard, CollectionCard,
  Conversation, ConversationDetail, Customer, DeviceRegistration, FaqItem, Filters, GiftCard, GiftCardDetail, Home,
  Loyalty, OrderDetail, OrderRef, OrderSummary, ProductCard, ProductDetail, ProductPage, ProductQuery, Promotion,
  PushCategory, Quote, QuoteInput, Referral, ReturnInput, SavTicket, Subscription, SupportType, CheckoutRequest, ZonesCatalog,
} from './types';

export type RegisterInput = {
  email: string; password: string; firstName?: string; lastName?: string; phone?: string; newsletter?: boolean; acceptedTerms: true;
};
export type SubscribeInput = {
  formulaId: number; selection: string[]; operator: string; addressId?: number; address?: Omit<AddressInput, 'label' | 'default'>;
  personalization?: { message?: string; destinataire?: string };
};

export function createApi(http: Http) {
  const taxo = (q: ProductQuery) => ({ ...q, inStock: q.inStock ? true : undefined });
  return {
    // --- Configuration et compte ---
    config: () => http.get<AppConfig>('/app/config', undefined, { anonymous: true }),
    register: (input: RegisterInput) => http.post<{ status: string; email: string }>('/account/register', input, { anonymous: true }),
    verify: (email: string, code: string, device = '') => http.post<AuthSuccess>('/account/verify', { email, code, device }, { anonymous: true }),
    resend: (email: string) => http.post<{ status: string }>('/account/resend', { email }, { anonymous: true }),
    login: (email: string, password: string, device = '') => http.post<AuthSuccess>('/account/token', { email, password, device }, { anonymous: true }),
    logout: () => http.del('/account/token'),
    forgotPassword: (email: string) => http.post<{ status: string }>('/account/password/forgot', { email }, { anonymous: true }),
    resetPassword: (email: string, code: string, password: string) =>
      http.post<{ status: string }>('/account/password/reset', { email, code, password }, { anonymous: true }),
    changePassword: (current: string, next: string, device = '') => http.post<AuthSuccess>('/account/password', { current, new: next, device }),
    profile: () => http.get<Customer>('/account/profile'),
    updateProfile: (patch: Partial<Pick<Customer, 'firstName' | 'lastName' | 'phone' | 'marketing'>>) => http.patch<Customer>('/account/profile', patch),
    addresses: () => http.get<{ items: Address[] }>('/account/addresses'),
    addAddress: (a: AddressInput) => http.post<Address>('/account/addresses', a),
    updateAddress: (id: number, a: AddressInput) => http.put<Address>(`/account/addresses/${id}`, a),
    deleteAddress: (id: number) => http.del(`/account/addresses/${id}`),
    exportData: () => http.get<Record<string, unknown>>('/account/export'),
    requestDeletion: () => http.post<{ status: string }>('/account/delete/request', {}),
    confirmDeletion: (password: string, code: string) => http.post<void>('/account/delete', { password, code }),

    // --- Catalogue ---
    home: () => http.get<Home>('/home', undefined, { anonymous: true }),
    filters: () => http.get<Filters>('/filters', undefined, { anonymous: true }),
    products: (q: ProductQuery = {}) => http.get<ProductPage>('/products', taxo(q) as Record<string, string | number | boolean | undefined>, { anonymous: true }),
    product: (slug: string) => http.get<ProductDetail>(`/products/${encodeURIComponent(slug)}`, undefined, { anonymous: true }),
    collections: () => http.get<{ items: CollectionCard[] }>('/collections', undefined, { anonymous: true }),
    collection: (slug: string) => http.get<CollectionCard & { items: ProductCard[] }>(`/collections/${encodeURIComponent(slug)}`, undefined, { anonymous: true }),
    recommendations: () => http.get<{ items: (ProductCard & { reasons: string[] })[] }>('/recommendations'),
    favorites: () => http.get<{ items: { slug: string; name: string; category: string; brand: string | null; priceFrom: number | null; available: boolean }[]; count: number }>('/favorites'),
    setFavorite: (slug: string, on: boolean) => on ? http.put<{ favorite: boolean }>(`/favorites/${encodeURIComponent(slug)}`, {}) : http.del(`/favorites/${encodeURIComponent(slug)}`),

    // --- Coffrets, Box et abonnements ---
    coffrets: () => http.get<{ items: BundleCard[] }>('/coffrets', undefined, { anonymous: true }),
    coffret: (slug: string) => http.get<BundleCard>(`/coffrets/${encodeURIComponent(slug)}`, undefined, { anonymous: true }),
    boxes: () => http.get<{ items: BundleCard[] }>('/boxes', undefined, { anonymous: true }),
    box: (slug: string) => http.get<BoxDetail>(`/boxes/${encodeURIComponent(slug)}`, undefined, { anonymous: true }),
    validateBox: (slug: string, selection: string[]) => http.post<{ valid: boolean; message: string }>(`/boxes/${encodeURIComponent(slug)}/validate`, { selection }, { anonymous: true }),
    subscriptions: () => http.get<{ items: Subscription[] }>('/subscriptions'),
    subscription: (id: number) => http.get<Subscription>(`/subscriptions/${id}`),
    subscribe: (input: SubscribeInput) => http.post<{ subscription: Subscription; order: OrderRef }>('/subscriptions', input),
    suspendSubscription: (id: number) => http.post<Subscription>(`/subscriptions/${id}/suspend`, {}),
    resumeSubscription: (id: number) => http.post<Subscription>(`/subscriptions/${id}/resume`, {}),
    cancelSubscription: (id: number) => http.post<Subscription>(`/subscriptions/${id}/cancel`, {}),
    paySubscription: (id: number) => http.post<OrderRef>(`/subscriptions/${id}/pay`, {}),

    // --- Panier, paiement, commandes ---
    zones: () => http.get<ZonesCatalog>('/catalog', undefined, { anonymous: true }),
    /** Même clé et mêmes données : le serveur renvoie la même commande (aucun second paiement). Le jeton membre, s'il existe, rattache la commande au compte. */
    checkout: (input: CheckoutRequest, key: string) => http.post<OrderRef>('/checkouts', input, { headers: { 'Idempotency-Key': key } }),
    /** Statut d'une commande par son jeton de suivi (invité ou non) : le jeton ne donne accès qu'à cette commande. */
    trackOrder: (id: string, orderToken: string) => http.get<OrderRef>(`/checkouts/${encodeURIComponent(id)}`, undefined, { anonymous: true, headers: { Authorization: `Bearer ${orderToken}` } }),
    quote: (input: QuoteInput) => http.post<Quote>('/cart/quote', input, { anonymous: true }),
    orders: (before?: string) => http.get<{ items: OrderSummary[]; hasMore: boolean }>('/orders', { before }),
    order: (reference: string) => http.get<OrderDetail>(`/orders/${encodeURIComponent(reference)}`),
    cancelOrder: (reference: string, reason = '') => http.post<OrderDetail>(`/orders/${encodeURIComponent(reference)}/cancel`, { reason }),
    returnItems: (reference: string, input: ReturnInput) => http.post<SavTicket>(`/orders/${encodeURIComponent(reference)}/return`, input),
    requestRefund: (reference: string, message: string) => http.post<SavTicket>(`/orders/${encodeURIComponent(reference)}/refund-request`, { message }),
    support: (reference: string, type: SupportType, message: string) => http.post<SavTicket>(`/orders/${encodeURIComponent(reference)}/support`, { type, message }),
    review: (reference: string, sku: string, rating: number, title = '', text = '') =>
      http.post<{ rating: number; status: string }>(`/orders/${encodeURIComponent(reference)}/reviews`, { sku, rating, title, text }),
    receipt: (reference: string) => http.blob(`/orders/${encodeURIComponent(reference)}/receipt`),

    // --- PRIVILÈGE, parrainage, cartes cadeaux ---
    loyalty: () => http.get<Loyalty>('/loyalty'),
    redeemPoints: (points: number) => http.post<{ code: string; value: number; expiresAt: string | null }>('/loyalty/redeem', { points }),
    redeemReward: (rewardId: number) => http.post<{ code: string; value: number; expiresAt: string | null }>('/loyalty/redeem', { rewardId }),
    referral: () => http.get<Referral>('/referral'),
    giftCards: () => http.get<{ cards: GiftCard[]; amounts: number[] }>('/gift-cards'),
    giftCard: (reference: string) => http.get<GiftCardDetail>(`/gift-cards/${encodeURIComponent(reference)}`),
    addGiftCard: (code: string) => http.post<GiftCard>('/gift-cards/add', { code }),
    giftCardOffers: () => http.get<{ amounts: number[]; validityMonths: number }>('/gift-cards/offers', undefined, { anonymous: true }),
    buyGiftCard: (input: { amount: number; operator: string; phone: string; recipientName?: string; recipientEmail?: string; message?: string }, key: string) =>
      http.post<OrderRef>('/gift-cards/purchase', { ...input, acceptedTerms: true }, { headers: { 'Idempotency-Key': key } }),
    promotions: () => http.get<{ promotions: Promotion[] }>('/promotions', undefined, { anonymous: true }),

    // --- Assistance, contenus, notifications ---
    notifications: () => http.get<{ unread: number; items: AppNotification[] }>('/notifications'),
    markNotificationsRead: () => http.post<void>('/notifications', {}),
    conversations: () => http.get<{ conversations: Conversation[]; unread: number }>('/messages'),
    openConversation: (subject: string, text: string) => http.post<Conversation>('/messages', { subject, text }),
    conversation: (id: number) => http.get<ConversationDetail>(`/messages/${id}`),
    reply: (id: number, text: string) => http.post<ConversationDetail>(`/messages/${id}`, { text }),
    faq: () => http.get<{ items: FaqItem[] }>('/content/faq', undefined, { anonymous: true }),
    articles: () => http.get<{ items: Article[] }>('/content/articles', undefined, { anonymous: true }),
    article: (slug: string) => http.get<ArticleDetail>(`/content/articles/${encodeURIComponent(slug)}`, undefined, { anonymous: true }),
    devices: () => http.get<{ items: { platform: string; categories: PushCategory[]; appVersion: string }[]; pushActive: boolean }>('/devices'),
    registerDevice: (token: string, platform: 'android' | 'ios', appVersion: string, categories: PushCategory[]) =>
      http.post<DeviceRegistration>('/devices', { token, platform, appVersion, categories }),
    unregisterDevice: (token: string) => http.del(`/devices/${encodeURIComponent(token)}`),
  };
}
export type Api = ReturnType<typeof createApi>;
export { withQuery };
