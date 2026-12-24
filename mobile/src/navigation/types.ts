// Routes de l'application (une seule pile racine + onglets) et paramètres typés.
import type { NavigatorScreenParams } from '@react-navigation/native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import type { Contexte } from '../concierge';
import type { OrderRef, SortKey } from '../types';
import type { NomOnglet } from './onglets';

export type TabParams = Record<NomOnglet, undefined>;
export type Redirect = { name: keyof RootParams; params?: object } | undefined;

export type RootParams = {
  Tabs: NavigatorScreenParams<TabParams> | undefined;
  // Authentification
  Login: { redirect?: Redirect; reason?: string } | undefined;
  Register: { redirect?: Redirect } | undefined;
  Verify: { email: string; redirect?: Redirect };
  Forgot: undefined;
  Reset: { email: string };
  // Découverte
  Catalog: { q?: string; category?: string; brand?: string; family?: string; sort?: SortKey; minPrice?: number; maxPrice?: number; inStock?: boolean; title?: string; autofocus?: boolean } | undefined;
  Product: { slug: string };
  Collection: { slug: string };
  Collections: undefined;
  Taxonomy: { kind: 'brands' | 'families' };
  Favorites: undefined;
  Promotions: undefined;
  Articles: undefined;
  Article: { slug: string };
  // Achat
  Checkout: undefined;
  Payment: { order: OrderRef; kind: 'order' | 'subscription' | 'giftcard' };
  Orders: undefined;
  Order: { reference: string };
  Return: { reference: string };
  Support: { reference: string };
  Review: { reference: string; sku: string; name: string };
  // Coffrets, Box, abonnements
  Coffrets: undefined;
  Coffret: { slug: string };
  Boxes: undefined;
  Box: { slug: string };
  BoxConfigurator: { slug: string };
  Subscribe: { slug: string; selection: string[]; message?: string; recipient?: string };
  Subscriptions: undefined;
  Subscription: { id: number };
  // PRIVILÈGE, parrainage, cartes
  Club: undefined;
  Rewards: undefined;
  Levels: undefined;
  LoyaltyHistory: undefined;
  Referral: { code?: string } | undefined;
  GiftCards: undefined;
  GiftCard: { reference: string };
  GiftCardBuy: undefined;
  GiftCardAdd: undefined;
  // Assistance
  Concierge: Contexte | undefined;
  Messages: undefined;
  Thread: { id: number };
  NewMessage: { subject?: string } | undefined;
  Notifications: undefined;
  Help: undefined;
  // Compte
  Profile: undefined;
  Addresses: { pick?: boolean } | undefined;
  AddressEdit: { id?: number } | undefined;
  Settings: undefined;
  ChangePassword: undefined;
  Privacy: undefined;
  NotificationPrefs: undefined;
  About: undefined;
};
export type Props<R extends keyof RootParams> = NativeStackScreenProps<RootParams, R>;
