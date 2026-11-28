// Connectivité : bandeau « hors connexion » honnête (jamais de succès fictif) fondé sur l'état réseau du système.
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { Platform } from 'react-native';
import * as Network from 'expo-network';

const NetworkContext = createContext(true);

export function NetworkProvider({ children }: { children: ReactNode }) {
  const [online, setOnline] = useState(true);
  useEffect(() => {
    let actif = true;
    if (Platform.OS === 'web') {
      const maj = () => { if (actif) setOnline(typeof navigator === 'undefined' ? true : navigator.onLine); };
      maj();
      window.addEventListener('online', maj);
      window.addEventListener('offline', maj);
      return () => { actif = false; window.removeEventListener('online', maj); window.removeEventListener('offline', maj); };
    }
    void Network.getNetworkStateAsync().then(s => { if (actif) setOnline(s.isConnected !== false && s.isInternetReachable !== false); }).catch(() => undefined);
    const abonnement = Network.addNetworkStateListener(s => setOnline(s.isConnected !== false && s.isInternetReachable !== false));
    return () => { actif = false; abonnement.remove(); };
  }, []);
  return <NetworkContext.Provider value={online}>{children}</NetworkContext.Provider>;
}

export const useOnline = () => useContext(NetworkContext);
