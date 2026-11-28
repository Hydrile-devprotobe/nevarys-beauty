// Retours haptiques : discrets, jamais sur le web, jamais bloquants, et coupés quand le système réduit les animations.
import * as Haptics from 'expo-haptics';
import { Platform } from 'react-native';

const actif = Platform.OS === 'ios' || Platform.OS === 'android';
const sûr = (action: () => Promise<void>) => { if (actif) void action().catch(() => undefined); };

export const haptic = {
  /** Sélection d'un choix (puce, onglet, quantité). */
  select: () => sûr(() => Haptics.selectionAsync()),
  /** Action réussie (ajout au panier, favori, paiement confirmé). */
  success: () => sûr(() => Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success)),
  /** Refus ou erreur. */
  error: () => sûr(() => Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error)),
  /** Appui léger sur une action principale. */
  tap: () => sûr(() => Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light)),
};
