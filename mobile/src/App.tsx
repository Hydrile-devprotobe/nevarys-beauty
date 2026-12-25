// Point d'entrée : polices, session, panier, favoris, navigation native, lancement, présentation, version minimale.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { NavigationContainer, type InitialState } from '@react-navigation/native';
import { useFonts } from 'expo-font';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useMemo, useState } from 'react';
import { Linking, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { appVersion, connected } from './config';
import { delais } from './delais';
import { updateToOffer } from './version';
import { choixValide, reglageMouvement } from './mouvement';
import { linking, navigationTheme, RootNavigator } from './navigation/root';
import { Launch, NotConnected, Onboarding, UpdateRequired } from './screens/boot';
import { CartProvider } from './state/cart';
import { FavoritesProvider } from './state/favorites';
import { NetworkProvider } from './state/network';
import { lirePlace, noterPlace } from './state/place';
import { SESSION_EXPIREE, SessionProvider, useSession } from './state/session';
import { cleMouvement, plain } from './storage';
import { colors, fontFiles } from './theme';
import { ConfirmProvider, OffreProvider, ToastProvider, useToast } from './ui/feedback';

void SplashScreen.preventAutoHideAsync().catch(() => undefined);
const ONBOARDED = 'nevarys.onboarded.v1';
const UPDATE_DISMISSED = 'nevarys.update.dismissed.v1';

function Shell() {
  const { status, api, expired } = useSession();
  const toast = useToast();
  const [onboarded, setOnboarded] = useState<boolean | null>(null);
  const [minimum, setMinimum] = useState(false);
  const [update, setUpdate] = useState<{ latest: string } | null>(null);
  const [offer, setOffer] = useState<string | null>(null);
  const [place, setPlace] = useState<InitialState | null | undefined>(undefined);

  useEffect(() => { void AsyncStorage.getItem(ONBOARDED).then(v => setOnboarded(v === '1')).catch(() => setOnboarded(true)); }, []);
  useEffect(() => { const t = setTimeout(() => setMinimum(true), delais.lancement); return () => clearTimeout(t); }, []);
  useEffect(() => {
    if (!connected) return;
    api.config().then(async c => {
      if (c.updateRequired) { setUpdate({ latest: c.latestAppVersion }); return; }
      const dismissed = await AsyncStorage.getItem(UPDATE_DISMISSED).catch(() => null);
      setOffer(updateToOffer(appVersion, c.latestAppVersion, c.updateRequired, dismissed));
    }).catch(() => undefined);
  }, [api]);
  // Reprise : on rouvre le dernier écran public, sauf si l'application est lancée par un lien (il passe toujours avant).
  useEffect(() => { void Promise.all([Linking.getInitialURL().catch(() => null), lirePlace()]).then(([lien, p]) => setPlace(lien && !/^https?:\/\/[^/]+\/?$/.test(lien) ? null : (p as InitialState | undefined) ?? null)); }, []);
  useEffect(() => { if (expired) toast(SESSION_EXPIREE, 'info'); }, [expired, toast]);
  const offre = useMemo(() => offer ? { version: offer, ignorer: () => { void AsyncStorage.setItem(UPDATE_DISMISSED, offer).catch(() => undefined); setOffer(null); } } : null, [offer]);
  useEffect(() => { void SplashScreen.hideAsync().catch(() => undefined); }, []);

  if (!connected) return <NotConnected />;
  if (update) return <UpdateRequired latest={update.latest} />;
  if (status === 'loading' || onboarded === null || !minimum || place === undefined) return <Launch />;
  if (!onboarded) return <Onboarding onDone={() => { void AsyncStorage.setItem(ONBOARDED, '1').catch(() => undefined); setOnboarded(true); }} />;
  return <View style={{ flex: 1, backgroundColor: colors.nocturne }}><OffreProvider value={offre}>
    <NavigationContainer theme={navigationTheme} linking={linking} initialState={place ?? undefined} onStateChange={e => noterPlace(e as never)} documentTitle={{ formatter: (o, r) => `${o?.title ?? r?.name ?? 'NÉVARYS'} · NÉVARYS` }}>
      <RootNavigator />
    </NavigationContainer>
  </OffreProvider></View>;
}

export default function App() {
  const [fontsLoaded, fontError] = useFonts(fontFiles);
  const [mouvementLu, setMouvementLu] = useState(false);
  useEffect(() => { void plain.getJson(cleMouvement).then(v => reglageMouvement.changer(choixValide(v))).finally(() => setMouvementLu(true)); }, []);
  if ((!fontsLoaded && !fontError) || !mouvementLu) return null; // le lancement natif reste affiché : polices, puis niveau de mouvement
  return <SafeAreaProvider>
    <StatusBar style="light" />
    <NetworkProvider>
      <SessionProvider>
        <ToastProvider><ConfirmProvider><CartProvider><FavoritesProvider><Shell /></FavoritesProvider></CartProvider></ConfirmProvider></ToastProvider>
      </SessionProvider>
    </NetworkProvider>
  </SafeAreaProvider>;
}
