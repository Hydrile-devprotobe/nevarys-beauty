// Notifications push — PRÉPARATION uniquement. Tant que `EXPO_PUBLIC_PUSH_ENABLED` n'est pas à « 1 » (autorisation distincte
// d'un prestataire), aucune permission n'est demandée et aucun jeton n'est envoyé. Les préférences de catégories sont
// conservées sur l'appareil pour être appliquées le jour de l'activation.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';
import type { Api } from './client';
import { appVersion, pushEnabled } from './config';
import type { PushCategory } from './types';

export const PUSH_CATEGORIES: { key: PushCategory; label: string; hint: string }[] = [
  { key: 'orders', label: 'Commandes et paiements', hint: 'Confirmation de paiement, annulation, remboursement.' },
  { key: 'delivery', label: 'Livraison', hint: 'Expédition, livraison, problème de livraison.' },
  { key: 'messages', label: 'Messages', hint: 'Réponses de notre équipe.' },
  { key: 'promotions', label: 'Offres et promotions', hint: 'Ventes privées, nouveautés (jamais sans votre accord).' },
  { key: 'loyalty', label: 'NÉVARYS PRIVILÈGE', hint: 'Points qui expirent, nouveau niveau.' },
];
const KEY = 'nevarys.push.categories.v1';
const DEFAUT: PushCategory[] = ['orders', 'delivery', 'messages'];

export async function readPushCategories(): Promise<PushCategory[]> {
  try { const raw = await AsyncStorage.getItem(KEY); const l = raw ? JSON.parse(raw) as PushCategory[] : DEFAUT; return l.filter(c => PUSH_CATEGORIES.some(p => p.key === c)); }
  catch { return DEFAUT; }
}
export const writePushCategories = (c: PushCategory[]) => AsyncStorage.setItem(KEY, JSON.stringify(c)).catch(() => undefined);

export type PushResult = 'disabled' | 'denied' | 'unsupported' | 'registered';

/** Demande la permission puis enregistre l'appareil auprès du serveur (aucun envoi n'a lieu côté serveur sans prestataire autorisé). */
export async function registerForPush(api: Api, categories: PushCategory[]): Promise<PushResult> {
  if (!pushEnabled) return 'disabled';
  if (Platform.OS !== 'android' && Platform.OS !== 'ios') return 'unsupported';
  const Notifications = await import('expo-notifications');
  const current = await Notifications.getPermissionsAsync();
  const granted = current.granted || (await Notifications.requestPermissionsAsync()).granted;
  if (!granted) return 'denied';
  const token = (await Notifications.getExpoPushTokenAsync()).data;
  await api.registerDevice(token, Platform.OS, appVersion, categories);
  return 'registered';
}
