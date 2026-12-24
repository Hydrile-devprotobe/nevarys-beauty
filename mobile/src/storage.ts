// Stockage : le jeton de connexion et la tentative de paiement vont dans le magasin sécurisé (Keychain / Keystore) ;
// les caches de lecture (catalogue, commandes) vont dans un stockage ordinaire, sans donnée sensible de paiement.
// Dans un navigateur de recette automatisée uniquement, le stockage ordinaire remplace le magasin sécurisé.
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';
import { webRecette } from './config';

const sansCoffre = Platform.OS === 'web';
/** Niveau de mouvement choisi : préférence d'affichage, gardée sur le téléphone, jamais envoyée. */
export const cleMouvement = 'nevarys.mouvement.v1';

export const secure = {
  async get(key: string): Promise<string | null> {
    try {
      if (sansCoffre) return webRecette ? await AsyncStorage.getItem(key) : null;
      return await SecureStore.getItemAsync(key);
    } catch { return null; }
  },
  async set(key: string, value: string): Promise<void> {
    if (sansCoffre) {
      if (!webRecette) throw new Error('Le stockage sécurisé est disponible dans l’application mobile.');
      await AsyncStorage.setItem(key, value);
      return;
    }
    await SecureStore.setItemAsync(key, value);
  },
  async remove(key: string): Promise<void> {
    try {
      if (sansCoffre) await AsyncStorage.removeItem(key);
      else await SecureStore.deleteItemAsync(key);
    } catch { /* déjà absent */ }
  },
};

export const plain = {
  async getJson<T>(key: string): Promise<T | null> {
    try {
      const raw = await AsyncStorage.getItem(key);
      return raw ? JSON.parse(raw) as T : null;
    } catch { return null; }
  },
  async setJson(key: string, value: unknown): Promise<void> {
    try { await AsyncStorage.setItem(key, JSON.stringify(value)); } catch { /* quota ou stockage indisponible */ }
  },
  async remove(key: string): Promise<void> {
    try { await AsyncStorage.removeItem(key); } catch { /* déjà absent */ }
  },
};
