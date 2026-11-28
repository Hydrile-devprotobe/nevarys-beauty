// Configuration de l'application (variables EXPO_PUBLIC_* figées à la compilation). Aucun secret ici.
import Constants from 'expo-constants';
import { parseHosts } from './hosts.ts';

const brut = process.env.EXPO_PUBLIC_API_URL?.trim().replace(/\/+$/, '') ?? '';
/** Racine du serveur BEAUTY (sans `/api`) ; vide si l'application n'est pas reliée à une boutique. */
export const apiRoot = brut.replace(/\/api$/, '');
export const connected = apiRoot.length > 0;
/** Recette dans un navigateur (tests automatisés uniquement ; refusé en production par app.config.js). */
export const webRecette = process.env.EXPO_PUBLIC_RECETTE_WEB === '1';
export const appVersion = String(Constants.expoConfig?.version ?? '1.0.0');
export const privacyUrl = process.env.EXPO_PUBLIC_PRIVACY_URL;
export const siteUrl = apiRoot;
/** Notifications push : préparées mais désactivées tant qu'aucun prestataire n'est autorisé. */
export const pushEnabled = process.env.EXPO_PUBLIC_PUSH_ENABLED === '1';
export const paymentHosts = parseHosts(process.env.EXPO_PUBLIC_PAYMENT_HOSTS);
/** Conditions de vente et de retour : page d'aide de la boutique, sur le même hôte que l'API. */
export const termsUrl = apiRoot.startsWith('https://') ? `${apiRoot}/aide/` : undefined;
