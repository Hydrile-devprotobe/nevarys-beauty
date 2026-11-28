// Logique pure du panier (testée sous Node) : lignes, quantités, sélection de Box, sérialisation sûre.
// Le serveur reste seul juge des prix, du stock et des remises : le panier ne mémorise que des intentions
// d'achat (sku, quantité) et des libellés d'affichage ; le montant affiché vient toujours du devis serveur.
export const QUANTITE_MAX = 10;
export const LIGNES_MAX = 30;

export type CartLine = {
  key: string; sku: string; productSlug: string; name: string; label: string; imageUrl: string | null;
  unitPrice: number; quantity: number; selection: string[]; personalization?: { message?: string; destinataire?: string };
};
export type CartState = { lines: CartLine[]; promoCode: string; giftCardCode: string };
export const emptyCart: CartState = { lines: [], promoCode: '', giftCardCode: '' };

export function lineKey(sku: string, selection: string[] = []) {
  return selection.length ? `${sku}|${[...selection].sort().join(',')}` : sku;
}

export type NewLine = Omit<CartLine, 'key' | 'quantity' | 'selection'> & { quantity?: number; selection?: string[] };

export function addLine(state: CartState, input: NewLine): CartState {
  const selection = [...new Set(input.selection ?? [])];
  const key = lineKey(input.sku, selection);
  const quantity = Math.max(1, Math.min(QUANTITE_MAX, input.quantity ?? 1));
  const found = state.lines.find(l => l.key === key);
  if (found) {
    // Une Box configurée se commande à l'unité ; sinon la quantité s'additionne jusqu'au plafond.
    const next = selection.length ? 1 : Math.min(QUANTITE_MAX, found.quantity + quantity);
    return { ...state, lines: state.lines.map(l => l.key === key ? { ...l, quantity: next, unitPrice: input.unitPrice, personalization: input.personalization ?? l.personalization } : l) };
  }
  if (state.lines.length >= LIGNES_MAX) return state;
  const line: CartLine = { key, sku: input.sku, productSlug: input.productSlug, name: input.name, label: input.label,
    imageUrl: input.imageUrl, unitPrice: input.unitPrice, quantity: selection.length ? 1 : quantity, selection, personalization: input.personalization };
  return { ...state, lines: [...state.lines, line] };
}

export function setQuantity(state: CartState, key: string, quantity: number): CartState {
  if (!Number.isFinite(quantity) || quantity <= 0) return removeLine(state, key);
  const line = state.lines.find(l => l.key === key);
  if (!line) return state;
  const max = line.selection.length ? 1 : QUANTITE_MAX;
  return { ...state, lines: state.lines.map(l => l.key === key ? { ...l, quantity: Math.min(max, Math.floor(quantity)) } : l) };
}

export function removeLine(state: CartState, key: string): CartState {
  return { ...state, lines: state.lines.filter(l => l.key !== key) };
}

export function itemCount(state: CartState) {
  return state.lines.reduce((n, l) => n + l.quantity, 0);
}

/** Total indicatif (hors remise, hors livraison) : le total payable vient du devis serveur. */
export function indicativeSubtotal(state: CartState) {
  return state.lines.reduce((n, l) => n + l.unitPrice * l.quantity, 0);
}

export function toQuoteLines(state: CartState) {
  return state.lines.map(l => ({
    sku: l.sku, quantity: l.quantity,
    ...(l.selection.length ? { selection: l.selection } : {}),
    ...(l.personalization && (l.personalization.message || l.personalization.destinataire) ? { personalization: l.personalization } : {}),
  }));
}

/** Relecture d'un panier stocké : tout ce qui est invalide est ignoré (jamais d'exception au démarrage). */
export function restoreCart(raw: unknown): CartState {
  if (!raw || typeof raw !== 'object') return emptyCart;
  const data = raw as Partial<CartState>;
  const lines = Array.isArray(data.lines) ? data.lines.flatMap((l): CartLine[] => {
    if (!l || typeof l.sku !== 'string' || typeof l.name !== 'string' || !Number.isSafeInteger(l.unitPrice) || !Number.isInteger(l.quantity)) return [];
    const selection = Array.isArray(l.selection) ? l.selection.filter((s): s is string => typeof s === 'string') : [];
    return [{
      key: lineKey(l.sku, selection), sku: l.sku, productSlug: String(l.productSlug ?? ''), name: l.name, label: String(l.label ?? ''),
      imageUrl: typeof l.imageUrl === 'string' && l.imageUrl.startsWith('https://') ? l.imageUrl : null,
      unitPrice: Math.max(0, l.unitPrice), quantity: Math.max(1, Math.min(QUANTITE_MAX, l.quantity)), selection,
      personalization: l.personalization && typeof l.personalization === 'object' ? l.personalization : undefined,
    }];
  }).slice(0, LIGNES_MAX) : [];
  return {
    lines,
    promoCode: typeof data.promoCode === 'string' ? data.promoCode.slice(0, 30) : '',
    giftCardCode: '', // le code d'une carte cadeau n'est jamais conservé sur l'appareil
  };
}

/** Aligne les prix affichés sur ceux du serveur (après un refus « prix modifié ») ; les lignes indisponibles sont conservées. */
export function applyQuotePrices(state: CartState, lines: { sku: string; unitPrice: number; available: boolean }[]): CartState {
  const prix = new Map(lines.filter(l => l.available).map(l => [l.sku, l.unitPrice]));
  return { ...state, lines: state.lines.map(l => prix.has(l.sku) ? { ...l, unitPrice: prix.get(l.sku) as number } : l) };
}
