// Place de navigation mémorisée (écrans publics seulement) : lecture au lancement, écriture à chaque changement d'écran.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { placeActuelle, placeARendre } from '../navigation/reprise';

const CLE = 'nevarys.place.v1';
export const lirePlace = async () => placeARendre(await AsyncStorage.getItem(CLE).catch(() => null), Date.now());
export function noterPlace(etat: Parameters<typeof placeActuelle>[0]) {
  const place = placeActuelle(etat, Date.now());
  void (place ? AsyncStorage.setItem(CLE, JSON.stringify(place)) : AsyncStorage.removeItem(CLE)).catch(() => undefined);
}
