// Client typé de l'espace client (API mobile v1). Module pur (aucune dépendance React Native), testé sous Node.
// Disponible ≠ interface terminée : les écrans correspondants relèvent du lot L8 et ne sont pas encore réalisés.

export type Level = { key: string; label: string; spent12m: number; next: string | null; remaining: number; progress: number };
export type Loyalty = {
  open: boolean; balance: number; balanceValue: number; level: Level;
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
export type AppNotification = { id: number; type: string; title: string; text: string; link: string; read: boolean; date: string };
export type Conversation = { id: number; subject: string; category: string; status: string; updatedAt: string };

export class AccountError extends Error {
  readonly status: number;
  readonly code: string;
  constructor(status: number, code: string, message = '') {
    super(message || code);
    this.status = status;
    this.code = code;
  }
  get unauthorized() { return this.status === 401; }
}

export type AccountClient = ReturnType<typeof createAccountClient>;

export function createAccountClient(baseUrl: string, token: () => string | null, fetchImpl: typeof fetch = fetch) {
  const base = baseUrl.replace(/\/+$/, '');
  async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
    const jeton = token();
    const reponse = await fetchImpl(`${base}${path}`, {
      ...init,
      headers: { Accept: 'application/json', ...(init.body ? { 'Content-Type': 'application/json' } : {}), ...(jeton ? { Authorization: `Bearer ${jeton}` } : {}) },
    });
    if (reponse.status === 204) return undefined as T;
    let corps: any = null;
    try { corps = await reponse.json(); } catch { /* corps absent ou illisible */ }
    if (!reponse.ok) throw new AccountError(reponse.status, typeof corps?.error === 'string' ? corps.error : 'error', typeof corps?.message === 'string' ? corps.message : '');
    return corps as T;
  }
  const post = <T>(path: string, body: unknown) => call<T>(path, { method: 'POST', body: JSON.stringify(body) });
  return {
    loyalty: () => call<Loyalty>('/api/loyalty'),
    redeemPoints: (points: number) => post<{ code: string; value: number; expiresAt: string | null }>('/api/loyalty/redeem', { points }),
    redeemReward: (rewardId: number) => post<{ code: string; value: number; expiresAt: string | null }>('/api/loyalty/redeem', { rewardId }),
    referral: () => call<Referral>('/api/referral'),
    giftCards: () => call<{ cards: GiftCard[]; amounts: number[] }>('/api/gift-cards'),
    addGiftCard: (code: string) => post<GiftCard>('/api/gift-cards/add', { code }),
    notifications: () => call<{ unread: number; items: AppNotification[] }>('/api/notifications'),
    markNotificationsRead: () => post<void>('/api/notifications', {}),
    conversations: () => call<{ conversations: Conversation[]; unread: number }>('/api/messages'),
    openConversation: (subject: string, text: string) => post<Conversation>('/api/messages', { subject, text }),
    conversation: (id: number) => call<Conversation & { messages: { from: string; text: string; date: string }[] }>(`/api/messages/${id}`),
    reply: (id: number, text: string) => post<Conversation>(`/api/messages/${id}`, { text }),
    promotions: () => call<{ promotions: { slug: string; name: string; description: string; type: string; discount: string; endsAt: string | null; code: string | null }[] }>('/api/promotions'),
    faq: () => call<{ items: { category: string; question: string; answer: string }[] }>('/api/content/faq'),
  };
}
