// Types de l'API commune NÉVARYS (miroir des réponses de core/api_*.py). Module pur, sans React Native.
// Montants en FCFA entiers, dates ISO 8601, clés en camelCase.

export type Customer = {
  displayName: string; email: string; firstName: string; lastName: string; phone: string;
  emailVerified: boolean; marketing: boolean;
};
export type AuthSuccess = { token: string; tokenType: 'Bearer'; expiresInDays: number; customer: Customer };

export type AppConfig = {
  apiVersion: number; minAppVersion: string; latestAppVersion: string; updateRequired: boolean;
  market: { country: string; currency: string; operators: string[] } | null;
  termsVersion: string; privacyVersion: string; otpMinutes: number;
};

export type Address = {
  id: number; label: string; fullName: string; phone: string; zoneId: string; zone: string; area: string;
  landmark: string; default: boolean;
};
export type AddressInput = {
  label: string; fullName: string; phone: string; zoneId: string; area: string; landmark?: string; default?: boolean;
};

export type ProductCard = {
  slug: string; name: string; category: string; brand: string | null; olfactiveFamily: string | null; tagline: string;
  imageUrl: string | null; priceFrom: number | null; promoPrice: number | null; currency: string; available: boolean;
  rating: number | null; reviewCount: number; nature: 'simple' | 'coffret' | 'box'; demo: boolean;
};
export type TaxonomyItem = { slug: string; name: string };
export type CollectionCard = { slug: string; name: string; tagline: string; imageUrl: string | null };
export type Home = {
  opening: { title: string; imageUrl: string | null; demo: boolean; collectionSlug?: string; productSlug?: string } | null;
  newArrivals: ProductCard[]; bestSellers: ProductCard[]; collections: CollectionCard[];
  categories: TaxonomyItem[]; brands: TaxonomyItem[]; olfactiveFamilies: TaxonomyItem[];
};
export type Filters = {
  sorts: { key: SortKey; label: string }[]; categories: TaxonomyItem[]; brands: TaxonomyItem[]; olfactiveFamilies: TaxonomyItem[];
};
export type SortKey = 'selection' | 'nouveautes' | 'meilleures-ventes' | 'prix-asc' | 'prix-desc';
export type ProductQuery = {
  q?: string; category?: string; brand?: string; family?: string; sort?: SortKey; minPrice?: number; maxPrice?: number;
  inStock?: boolean; page?: number; perPage?: number;
};
export type ProductPage = { items: ProductCard[]; page: number; pages: number; total: number; sort: SortKey };
export type ProductVariant = { sku: string; label: string; amount: number; available: boolean; lowStock: boolean; promoAmount: number | null };
export type Review = { author: string; rating: number; title: string; text: string; date: string; reply: string | null };
export type ProductDetail = ProductCard & {
  description: string; usage: string; ingredients: string; precautions: string; images: string[]; variants: ProductVariant[];
  deliveryZones: { id: string; label: string; fee: number; delay: string }[];
  reviews: { average: number | null; count: number; minimumForAverage: number; items: Review[] };
  related: (ProductCard & { reasons: string[] })[]; isBundle: boolean;
};

export type BundlePart = { sku: string; name: string; label: string; quantity: number; available: boolean };
export type BundleCard = {
  slug: string; name: string; tagline: string; description: string; imageUrl: string | null; sku: string;
  price: number | null; currency: string; available: boolean; fixed: BundlePart[]; options: BundlePart[]; choose: number;
};
export type Formula = { id: number; label: string; period: string; months: number; reminderDays: number };
export type BoxDetail = BundleCard & { formulas: Formula[] };
export type Subscription = {
  id: number; box: { slug: string; name: string }; formula: Formula; status: 'en_attente' | 'actif' | 'suspendu' | 'resilie';
  statusLabel: string; nextDueDate: string | null; payable: boolean; payableFrom: string | null; selection: string[];
  operator: string; address: { name: string; phone: string; zone: string; area: string; landmark: string };
  canSuspend: boolean; canResume: boolean; canCancel: boolean; manualRenewal: true;
  installments?: { number: number; dueDate: string; paid: boolean; cancelled: boolean; orderReference: string | null }[];
};

export type PaymentStatus = 'pending' | 'paid' | 'failed' | 'expired' | 'review';
export type OrderRef = {
  id: string; reference: string; token: string; status: PaymentStatus; amount: number; currency: 'XAF';
  paymentUrl?: string; fulfillment?: 'preparing' | 'shipped' | 'delivered' | 'returned';
};
export type QuoteLineInput = { sku: string; quantity: number; selection?: string[]; personalization?: { message?: string; destinataire?: string } };
export type QuoteInput = { lines: QuoteLineInput[]; zoneId?: string; promoCode?: string; giftCardCode?: string; email?: string };
export type Quote = {
  currency: string;
  lines: { sku: string; quantity: number; error: string | null; productSlug?: string; name?: string; label?: string; unitPrice: number;
    total: number; available: boolean; maxQuantity?: number }[];
  subtotal: number; discount: number; promotions: { name: string; amount: number }[]; promoError: string | null;
  deliveryFee: number | null; deliveryDelay: string | null;
  giftCard: { applied: number; balance: number; error: string | null } | null;
  total: number; paidInFull: boolean; blocking: boolean;
};
export type OrderSummary = {
  reference: string; date: string; status: PaymentStatus; fulfillment: string; cancelled: boolean; total: number;
  currency: string; itemCount: number; digital: boolean;
};
export type OrderLine = {
  sku: string; name: string; label: string; quantity: number; unitPrice: number; total: number; selection: string[];
  personalization: { message?: string; destinataire?: string } | null; returnableQuantity: number;
  review: { rating: number; status: string } | null; canReview: boolean;
};
export type OrderDetail = OrderSummary & {
  delivery: { name: string; phone: string; zone: string; area: string; landmark: string; fee: number; delay: string | null;
    carrier: string | null; trackingNumber: string | null; shippedAt: string | null; deliveredAt: string | null };
  amounts: { subtotal: number; discount: number; promoCode: string | null; deliveryFee: number; giftCard: number;
    paidByMobileMoney: number; taxIncluded: number };
  paymentOperator: string; lines: OrderLine[]; timeline: { type: string; label: string; date: string }[];
  canCancel: boolean; cancelReason: string | null; canReturn: boolean; returnReason: string | null; refundDue: number;
  refunds: { amount: number; status: string; date: string; mode: string }[];
  requests: { number: string; type: string; status: string; date: string; resolution: string }[];
  giftCards: { reference: string; balance: number; codeEnd: string }[]; receiptAvailable: boolean;
  paymentUrl: string | null; returnReasons: { code: string; label: string }[];
};
export type ReturnInput = {
  type: 'retour' | 'echange'; message?: string; items: { sku: string; quantity: number; reason: string; wish?: string }[];
};
export type SupportType = 'livraison' | 'produit' | 'autre';
export type SavTicket = { number: string; type: string; status: string };

export type Level = { key: string; label: string; spent12m: number; next: string | null; remaining: number; progress: number };
export type Loyalty = {
  open: boolean; balance: number; balanceValue: number; level: Level;
  levels: { key: string; label: string; threshold: number; current: boolean }[];
  expiringSoon: { points: number; date: string | null };
  rules: { fcfaPerPoint: number; pointValue: number; validityMonths: number; minimumRedeem: number };
  rewards: { id: number; name: string; cost: number; value: number; minLevel: string }[];
  history: { type: string; points: number; note: string; date: string }[];
};
export type Referral = {
  open: boolean; code: string; link: string;
  reward: { sponsor: number; referee: number; maxPerYear: number };
  stats: { invited: number; converted: number; pending: number; pointsEarned: number; remainingThisYear: number };
};
export type GiftCard = { reference: string; status: string; balance: number; initial: number; expiresAt: string | null; codeEnd: string };
export type GiftCardDetail = GiftCard & {
  usable: boolean; unusableReason: string | null; movements: { type: string; amount: number; date: string }[];
};
export type AppNotification = { id: number; type: string; title: string; text: string; link: string; read: boolean; date: string };
export type Conversation = { id: number; subject: string; category: string; status: string; updatedAt: string };
export type ConversationDetail = Conversation & { messages: { from: string; text: string; date: string }[] };
export type Promotion = { slug: string; name: string; description: string; type: string; discount: string; endsAt: string | null; code: string | null };
export type FaqItem = { category: string; question: string; answer: string };
export type Article = { slug: string; title: string; summary: string; type: string; publishedAt: string | null };
export type ArticleDetail = Article & { body: string; imageUrl: string | null; hasVideo: boolean; webPath: string };
export type PushCategory = 'orders' | 'delivery' | 'messages' | 'promotions' | 'loyalty';
export type DeviceRegistration = { platform: string; categories: PushCategory[]; pushActive: boolean };

export type Zone = { id: string; label: string; fee: number; delay?: string; areas: string[] };
export type ZonesCatalog = { currency: string; zones: Zone[] };
export type Operator = 'mtn' | 'orange';
export type CheckoutRequest = {
  lines: { sku: string; quantity: number; expectedUnitAmount: number; selection?: string[]; personalization?: { message?: string; destinataire?: string } }[];
  customer: { name: string; phone: string; area: string; landmark: string; email: string };
  country: 'CM'; currency: 'XAF'; zoneId: string; operator: Operator; expectedAmount: number; acceptedTerms: true;
  promoCode?: string; giftCardCode?: string;
};
