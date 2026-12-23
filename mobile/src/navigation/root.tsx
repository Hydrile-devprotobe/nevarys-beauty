// Navigation racine : pile native (transitions et gestes de la plateforme) + 5 onglets. Chaque écran réservé aux membres
// est enveloppé d'une garde qui renvoie vers la connexion puis revient exactement à l'écran demandé.
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { DarkTheme, type LinkingOptions, type Theme } from '@react-navigation/native';
import { useEffect, type ComponentType } from 'react';
import { Platform } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import * as ExpoLinking from 'expo-linking';
import { apiRoot } from '../config';

import { AboutScreen, AccountScreen, AddressEditScreen, AddressesScreen, ChangePasswordScreen, NotificationPrefsScreen, PrivacyScreen, ProfileScreen, SettingsScreen } from '../screens/account';
import { ForgotScreen, LoginScreen, RegisterScreen, ResetScreen, VerifyScreen } from '../screens/auth';
import { BoxConfiguratorScreen, BoxScreen, BoxesScreen, CoffretScreen, CoffretsScreen, SubscribeScreen, SubscriptionScreen, SubscriptionsScreen } from '../screens/bundles';
import { ClubScreen, GiftCardAddScreen, GiftCardBuyScreen, GiftCardScreen, GiftCardsScreen, LevelsScreen, LoyaltyHistoryScreen, ReferralScreen, RewardsScreen } from '../screens/club';
import { CatalogScreen, CollectionScreen, CollectionsScreen, FavoritesScreen, HomeScreen, PromotionsScreen, ShopScreen, TaxonomyScreen } from '../screens/discover';
import { OrderScreen, OrdersScreen, ReturnScreen, ReviewScreen, SupportScreen } from '../screens/orders';
import { ProductScreen } from '../screens/product';
import { CartScreen, CheckoutScreen, PaymentScreen } from '../screens/purchase';
import { ArticleScreen, ArticlesScreen, HelpScreen, MessagesScreen, NewMessageScreen, NotificationsScreen, ThreadScreen } from '../screens/support';
import { useCart } from '../state/cart';
import { useSession } from '../state/session';
import { colors, fonts, Icon, useReduceMotion, type SymbolName } from '../theme';
import { Spinner } from '../ui/kit';
import { stateForUrl } from './linking';
import type { RootParams, TabParams } from './types';

const Stack = createNativeStackNavigator<RootParams>();
const Tabs = createBottomTabNavigator<TabParams>();

export const navigationTheme: Theme = {
  ...DarkTheme, dark: true,
  colors: { ...DarkTheme.colors, primary: colors.gold, background: colors.nocturne, card: colors.surfaceLow, text: colors.text, border: colors.border, notification: colors.magenta },
};

/** Garde : un visiteur est envoyé vers la connexion avec retour automatique sur l'écran demandé. */
function member<P extends object>(Component: ComponentType<P>, name: keyof RootParams): ComponentType<P> {
  function Guarded(props: P) {
    const { status } = useSession();
    const nav = (props as unknown as { navigation: { replace: (n: string, p?: object) => void }; route: { params?: object } }).navigation;
    const route = (props as unknown as { route: { params?: object } }).route;
    useEffect(() => { if (status === 'visitor') nav.replace('Login', { redirect: { name, params: route.params }, reason: 'Connectez-vous pour accéder à cet écran.' }); }, [status, nav, route.params]);
    if (status !== 'member') return <Spinner />;
    return <Component {...props} />;
  }
  Guarded.displayName = `Member(${String(name)})`;
  return Guarded;
}

const stackHeader = {
  headerStyle: { backgroundColor: colors.nocturne },
  headerTintColor: colors.gold,
  headerTitleStyle: { fontFamily: fonts.title, fontSize: 20, color: colors.text },
  headerShadowVisible: false,
  headerBackButtonDisplayMode: 'minimal' as const,
};

// Feuille modale native sur Android/iOS ; l'export web (recette Chromium) ne prend pas en charge ce mode de présentation.
const MODAL = Platform.OS === 'web' ? 'card' : 'modal';

const tabIcons: Record<keyof TabParams, SymbolName> = { Home: 'home', Shop: 'catalog', Cart: 'bag', Club: 'crown', Account: 'user' };
const tabLabels: Record<keyof TabParams, string> = { Home: 'Accueil', Shop: 'Boutique', Cart: 'Panier', Club: 'PRIVILÈGE', Account: 'Compte' };

function MainTabs() {
  const { count } = useCart();
  const insets = useSafeAreaInsets();
  return <Tabs.Navigator screenOptions={({ route }) => ({
    headerShown: false,
    tabBarActiveTintColor: colors.gold, tabBarInactiveTintColor: colors.mauve,
    tabBarStyle: { backgroundColor: colors.surfaceLow, borderTopColor: colors.border, height: 72 + insets.bottom, paddingBottom: insets.bottom + 10, paddingTop: 8 },
    tabBarLabelStyle: { fontFamily: fonts.semibold, fontSize: 11 },
    tabBarAllowFontScaling: true,
    tabBarIcon: ({ color, focused }) => <Icon name={tabIcons[route.name]} color={color} size={24} filled={false} {...(focused ? { size: 25 } : {})} />,
    tabBarAccessibilityLabel: tabLabels[route.name],
    tabBarBadgeStyle: { backgroundColor: colors.magenta, color: colors.text, fontFamily: fonts.bold },
  })}>
    <Tabs.Screen name="Home" component={HomeScreen} options={{ title: tabLabels.Home, tabBarAccessibilityLabel: 'Accueil' }} />
    <Tabs.Screen name="Shop" component={ShopScreen} options={{ title: tabLabels.Shop, headerShown: true, ...stackHeader }} />
    <Tabs.Screen name="Cart" component={CartScreen} options={{ title: tabLabels.Cart, headerShown: true, tabBarBadge: count > 0 ? count : undefined, tabBarAccessibilityLabel: count ? `Panier, ${count} article${count > 1 ? 's' : ''}` : 'Panier', ...stackHeader }} />
    <Tabs.Screen name="Club" component={ClubScreen} options={{ title: tabLabels.Club, headerShown: true, ...stackHeader }} />
    <Tabs.Screen name="Account" component={AccountScreen} options={{ title: tabLabels.Account, headerShown: true, ...stackHeader }} />
  </Tabs.Navigator>;
}

export function RootNavigator() {
  const reduce = useReduceMotion();
  return <Stack.Navigator initialRouteName="Tabs" screenOptions={{ ...stackHeader, contentStyle: { backgroundColor: colors.nocturne }, animation: reduce ? 'none' : Platform.OS === 'ios' ? 'default' : 'slide_from_right' }}>
    <Stack.Screen name="Tabs" component={MainTabs} options={{ headerShown: false }} />
    {/* Authentification : présentée comme feuille modale native */}
    <Stack.Screen name="Login" component={LoginScreen} options={{ title: 'Connexion', presentation: MODAL }} />
    <Stack.Screen name="Register" component={RegisterScreen} options={{ title: 'Créer un compte' }} />
    <Stack.Screen name="Verify" component={VerifyScreen} options={{ title: 'Vérification', headerBackVisible: false }} />
    <Stack.Screen name="Forgot" component={ForgotScreen} options={{ title: 'Mot de passe oublié' }} />
    <Stack.Screen name="Reset" component={ResetScreen} options={{ title: 'Nouveau mot de passe' }} />
    {/* Découverte */}
    <Stack.Screen name="Catalog" component={CatalogScreen} options={{ title: 'Boutique' }} />
    <Stack.Screen name="Product" component={ProductScreen} options={{ title: '' }} />
    <Stack.Screen name="Collection" component={CollectionScreen} options={{ title: 'Collection' }} />
    <Stack.Screen name="Collections" component={CollectionsScreen} options={{ title: 'Collections' }} />
    <Stack.Screen name="Taxonomy" component={TaxonomyScreen} options={{ title: 'Explorer' }} />
    <Stack.Screen name="Favorites" component={FavoritesScreen} options={{ title: 'Favoris' }} />
    <Stack.Screen name="Promotions" component={PromotionsScreen} options={{ title: 'Promotions' }} />
    <Stack.Screen name="Articles" component={ArticlesScreen} options={{ title: 'Conseils' }} />
    <Stack.Screen name="Article" component={ArticleScreen} options={{ title: 'Conseil' }} />
    {/* Achat */}
    <Stack.Screen name="Checkout" component={CheckoutScreen} options={{ title: 'Commande' }} />
    <Stack.Screen name="Payment" component={PaymentScreen} options={{ title: 'Paiement', headerBackVisible: false, gestureEnabled: false }} />
    <Stack.Screen name="Orders" component={OrdersScreen} options={{ title: 'Mes commandes' }} />
    <Stack.Screen name="Order" component={member(OrderScreen, 'Order')} options={{ title: 'Commande' }} />
    <Stack.Screen name="Return" component={member(ReturnScreen, 'Return')} options={{ title: 'Retour ou échange' }} />
    <Stack.Screen name="Support" component={member(SupportScreen, 'Support')} options={{ title: 'Aide commande' }} />
    <Stack.Screen name="Review" component={member(ReviewScreen, 'Review')} options={{ title: 'Votre avis', presentation: MODAL }} />
    {/* Coffrets, Box, abonnements */}
    <Stack.Screen name="Coffrets" component={CoffretsScreen} options={{ title: 'Coffrets' }} />
    <Stack.Screen name="Coffret" component={CoffretScreen} options={{ title: 'Coffret' }} />
    <Stack.Screen name="Boxes" component={BoxesScreen} options={{ title: 'Box' }} />
    <Stack.Screen name="Box" component={BoxScreen} options={{ title: 'Box' }} />
    <Stack.Screen name="BoxConfigurator" component={BoxConfiguratorScreen} options={{ title: 'Composer ma Box' }} />
    <Stack.Screen name="Subscribe" component={SubscribeScreen} options={{ title: 'Abonnement' }} />
    <Stack.Screen name="Subscriptions" component={member(SubscriptionsScreen, 'Subscriptions')} options={{ title: 'Mes abonnements' }} />
    <Stack.Screen name="Subscription" component={member(SubscriptionScreen, 'Subscription')} options={{ title: 'Abonnement' }} />
    {/* PRIVILÈGE, parrainage, cartes */}
    <Stack.Screen name="Rewards" component={member(RewardsScreen, 'Rewards')} options={{ title: 'Récompenses' }} />
    <Stack.Screen name="Levels" component={member(LevelsScreen, 'Levels')} options={{ title: 'Niveaux VIP' }} />
    <Stack.Screen name="LoyaltyHistory" component={member(LoyaltyHistoryScreen, 'LoyaltyHistory')} options={{ title: 'Historique' }} />
    <Stack.Screen name="Referral" component={ReferralScreen} options={{ title: 'Parrainage' }} />
    <Stack.Screen name="GiftCards" component={GiftCardsScreen} options={{ title: 'Cartes cadeaux' }} />
    <Stack.Screen name="GiftCard" component={member(GiftCardScreen, 'GiftCard')} options={{ title: 'Carte cadeau' }} />
    <Stack.Screen name="GiftCardBuy" component={GiftCardBuyScreen} options={{ title: 'Offrir une carte' }} />
    <Stack.Screen name="GiftCardAdd" component={member(GiftCardAddScreen, 'GiftCardAdd')} options={{ title: 'Ajouter une carte', presentation: MODAL }} />
    {/* Assistance */}
    <Stack.Screen name="Messages" component={MessagesScreen} options={{ title: 'Messagerie' }} />
    <Stack.Screen name="Thread" component={member(ThreadScreen, 'Thread')} options={{ title: 'Conversation' }} />
    <Stack.Screen name="NewMessage" component={member(NewMessageScreen, 'NewMessage')} options={{ title: 'Nouveau message' }} />
    <Stack.Screen name="Notifications" component={NotificationsScreen} options={{ title: 'Notifications' }} />
    <Stack.Screen name="Help" component={HelpScreen} options={{ title: 'Aide' }} />
    {/* Compte */}
    <Stack.Screen name="Profile" component={member(ProfileScreen, 'Profile')} options={{ title: 'Mon profil' }} />
    <Stack.Screen name="Addresses" component={AddressesScreen} options={{ title: 'Mes adresses' }} />
    <Stack.Screen name="AddressEdit" component={member(AddressEditScreen, 'AddressEdit')} options={{ title: 'Adresse', presentation: MODAL }} />
    <Stack.Screen name="Settings" component={SettingsScreen} options={{ title: 'Réglages' }} />
    <Stack.Screen name="ChangePassword" component={member(ChangePasswordScreen, 'ChangePassword')} options={{ title: 'Mot de passe' }} />
    <Stack.Screen name="Privacy" component={member(PrivacyScreen, 'Privacy')} options={{ title: 'Confidentialité' }} />
    <Stack.Screen name="NotificationPrefs" component={NotificationPrefsScreen} options={{ title: 'Notifications' }} />
    <Stack.Screen name="About" component={AboutScreen} options={{ title: 'À propos' }} />
  </Stack.Navigator>;
}

/** Liens profonds : schéma `nevarys://` et pages de la boutique ; toute adresse inconnue est ignorée. */
const hostBoutique = (() => { try { return new URL(apiRoot).hostname; } catch { return ''; } })();
export const linking: LinkingOptions<RootParams> = {
  prefixes: [ExpoLinking.createURL('/'), 'nevarys://', ...(apiRoot ? [apiRoot] : [])],
  getStateFromPath: path => {
    const cible = stateForUrl(`https://${hostBoutique || 'invalide.invalid'}${path.startsWith('/') ? path : `/${path}`}`, [hostBoutique]) ?? stateForUrl(`nevarys://${path.replace(/^\//, '')}`, []);
    if (!cible) return undefined;
    return { routes: cible.routes.map(r => ({ name: r.name, params: r.params })) } as never;
  },
};
