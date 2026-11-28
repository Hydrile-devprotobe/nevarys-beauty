// Panier : conservé sur l'appareil (les lignes seulement), jamais le code d'une carte cadeau ; le devis vient du serveur.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import {
  addLine, emptyCart, indicativeSubtotal, itemCount, removeLine, restoreCart, setQuantity, type CartState, type NewLine,
} from '../cartLogic';

const CART_KEY = 'nevarys.cart.v2';
type Ctx = {
  cart: CartState; count: number; subtotal: number; ready: boolean;
  add: (line: NewLine) => void; setQty: (key: string, quantity: number) => void; remove: (key: string) => void;
  setPromo: (code: string) => void; setGiftCard: (code: string) => void; clear: () => void;
};
const CartContext = createContext<Ctx | null>(null);

export function CartProvider({ children }: { children: ReactNode }) {
  const [cart, setCart] = useState<CartState>(emptyCart);
  const [ready, setReady] = useState(false);
  const chargé = useRef(false);

  useEffect(() => {
    void AsyncStorage.getItem(CART_KEY).then(raw => {
      try { if (raw) setCart(restoreCart(JSON.parse(raw))); } catch { /* panier illisible : vide */ }
    }).finally(() => { chargé.current = true; setReady(true); });
  }, []);
  useEffect(() => {
    if (!chargé.current) return;
    const { giftCardCode: _jamais, ...conservé } = cart;
    void AsyncStorage.setItem(CART_KEY, JSON.stringify(conservé)).catch(() => undefined);
  }, [cart]);

  const add = useCallback((l: NewLine) => setCart(s => addLine(s, l)), []);
  const setQty = useCallback((k: string, q: number) => setCart(s => setQuantity(s, k, q)), []);
  const remove = useCallback((k: string) => setCart(s => removeLine(s, k)), []);
  const setPromo = useCallback((promoCode: string) => setCart(s => ({ ...s, promoCode: promoCode.trim().toUpperCase().slice(0, 30) })), []);
  const setGiftCard = useCallback((giftCardCode: string) => setCart(s => ({ ...s, giftCardCode: giftCardCode.trim().toUpperCase().slice(0, 40) })), []);
  const clear = useCallback(() => setCart(emptyCart), []);

  const value = useMemo<Ctx>(() => ({
    cart, count: itemCount(cart), subtotal: indicativeSubtotal(cart), ready, add, setQty, remove, setPromo, setGiftCard, clear,
  }), [cart, ready, add, setQty, remove, setPromo, setGiftCard, clear]);
  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart() {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error('CartProvider manquant');
  return ctx;
}
