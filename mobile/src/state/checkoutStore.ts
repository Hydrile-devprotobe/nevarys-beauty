// Tentative de paiement en cours et commandes d'invité : conservées dans le magasin sécurisé de l'appareil.
// La tentative (clé d'idempotence + données) est écrite AVANT l'envoi : après une coupure, le rejeu retrouve la même commande.
import { secure } from '../storage';
import type { CheckoutRequest, OrderRef } from '../types';

const ATTEMPT_KEY = 'nevarys.attempt.v2';
const GUEST_KEY = 'nevarys.guest-orders.v2';
export type Attempt = { key: string; request: CheckoutRequest; savedAt: number };
export type TrackedOrder = { id: string; reference: string; token: string; amount: number; savedAt: number };

export async function readAttempt(): Promise<Attempt | null> {
  const raw = await secure.get(ATTEMPT_KEY);
  try {
    const a = raw ? JSON.parse(raw) as Attempt : null;
    return a && typeof a.key === 'string' && a.request ? a : null;
  } catch { return null; }
}
export const writeAttempt = (a: Attempt) => secure.set(ATTEMPT_KEY, JSON.stringify(a));
export const clearAttempt = () => secure.remove(ATTEMPT_KEY);

export async function readTracked(): Promise<TrackedOrder[]> {
  const raw = await secure.get(GUEST_KEY);
  try {
    const l = raw ? JSON.parse(raw) as TrackedOrder[] : [];
    return Array.isArray(l) ? l.filter(o => o && typeof o.id === 'string' && typeof o.token === 'string').slice(0, 5) : [];
  } catch { return []; }
}
export async function track(order: OrderRef) {
  if (!order.token) return;
  const autres = (await readTracked()).filter(o => o.id !== order.id);
  await secure.set(GUEST_KEY, JSON.stringify([{ id: order.id, reference: order.reference, token: order.token, amount: order.amount, savedAt: Date.now() }, ...autres].slice(0, 5)));
}
export const clearTracked = () => secure.remove(GUEST_KEY);
