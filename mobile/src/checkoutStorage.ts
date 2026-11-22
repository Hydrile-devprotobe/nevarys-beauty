import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';
import { demo, webRecette, type CheckoutInput, type Order } from './commerce';

const key = `nevarys.${demo ? 'preview' : 'store'}.checkout.v1`;
export type CheckoutRecord = { key: string; input: CheckoutInput } | { order: Order };

export async function readCheckout(): Promise<CheckoutRecord | undefined> {
  const local = demo || (webRecette && Platform.OS === 'web');
  const raw = local ? await AsyncStorage.getItem(key) : await SecureStore.getItemAsync(key);
  return raw ? JSON.parse(raw) : undefined;
}

export async function writeCheckout(record?: CheckoutRecord) {
  if (demo) {
    if (record && 'order' in record) await AsyncStorage.setItem(key, JSON.stringify(record));
    else await AsyncStorage.removeItem(key);
    return;
  }
  if (Platform.OS === 'web') {
    // Recette automatisée dans un navigateur seulement ; la production refuse ce mode.
    if (!webRecette) throw new Error('Le paiement est disponible dans l’application mobile.');
    if (record) await AsyncStorage.setItem(key, JSON.stringify(record));
    else await AsyncStorage.removeItem(key);
    return;
  }
  if (record) await SecureStore.setItemAsync(key, JSON.stringify(record));
  else await SecureStore.deleteItemAsync(key);
}
