// Point d'entrée : polices, session, panier, favoris, navigation native, lancement, présentation, version minimale.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { NavigationContainer } from '@react-navigation/native';
import { useFonts } from 'expo-font';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { connected } from './config';
import { linking, navigationTheme, RootNavigator } from './navigation/root';
import { Launch, NotConnected, Onboarding, UpdateRequired } from './screens/boot';
import { CartProvider } from './state/cart';
import { FavoritesProvider } from './state/favorites';
import { NetworkProvider } from './state/network';
import { SessionProvider, useSession } from './state/session';
import { colors, fontFiles } from './theme';
import { ConfirmProvider, OfflineBanner, ToastProvider } from './ui/feedback';

void SplashScreen.preventAutoHideAsync().catch(() => undefined);
const ONBOARDED = 'nevarys.onboarded.v1';
const LANCEMENT_MIN_MS = 900;

function Shell() {
  const { status, api } = useSession();
  const [onboarded, setOnboarded] = useState<boolean | null>(null);
  const [minimum, setMinimum] = useState(false);
  const [update, setUpdate] = useState<{ latest: string } | null>(null);

  useEffect(() => { void AsyncStorage.getItem(ONBOARDED).then(v => setOnboarded(v === '1')).catch(() => setOnboarded(true)); }, []);
  useEffect(() => { const t = setTimeout(() => setMinimum(true), LANCEMENT_MIN_MS); return () => clearTimeout(t); }, []);
  useEffect(() => {
    if (!connected) return;
    api.config().then(c => { if (c.updateRequired) setUpdate({ latest: c.latestAppVersion }); }).catch(() => undefined);
  }, [api]);
  useEffect(() => { void SplashScreen.hideAsync().catch(() => undefined); }, []);

  if (!connected) return <NotConnected />;
  if (update) return <UpdateRequired latest={update.latest} />;
  if (status === 'loading' || onboarded === null || !minimum) return <Launch />;
  if (!onboarded) return <Onboarding onDone={() => { void AsyncStorage.setItem(ONBOARDED, '1').catch(() => undefined); setOnboarded(true); }} />;
  return <View style={{ flex: 1, backgroundColor: colors.nocturne }}>
    <OfflineBanner />
    <NavigationContainer theme={navigationTheme} linking={linking} documentTitle={{ formatter: (o, r) => `${o?.title ?? r?.name ?? 'NÉVARYS'} · NÉVARYS` }}>
      <RootNavigator />
    </NavigationContainer>
  </View>;
}

export default function App() {
  const [fontsLoaded, fontError] = useFonts(fontFiles);
  if (!fontsLoaded && !fontError) return null; // le lancement natif reste affiché pendant le chargement des polices
  return <SafeAreaProvider>
    <StatusBar style="light" />
    <NetworkProvider>
      <SessionProvider>
        <ToastProvider><ConfirmProvider><CartProvider><FavoritesProvider><Shell /></FavoritesProvider></CartProvider></ConfirmProvider></ToastProvider>
      </SessionProvider>
    </NetworkProvider>
  </SafeAreaProvider>;
}
