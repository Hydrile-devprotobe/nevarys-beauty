// Ouverture sécurisée de la page de paiement du prestataire : HTTPS, sans port ni identifiants, hôte approuvé uniquement.
// L'application ne collecte jamais de PIN ni de code d'autorisation Mobile Money.
import * as WebBrowser from 'expo-web-browser';
import { approvedPaymentUrl } from './hosts.ts';
import { apiRoot, paymentHosts } from './config';

export function safePaymentUrl(url: string | null | undefined) {
  const hosts = [...paymentHosts];
  try { const h = new URL(apiRoot).hostname.toLowerCase(); if (h && !hosts.includes(h)) hosts.push(h); } catch { /* racine absente */ }
  return approvedPaymentUrl(url ?? undefined, hosts);
}

/** Ouvre la page du prestataire ; retourne faux si l'adresse n'est pas approuvée. */
export async function openPayment(url: string | null | undefined) {
  const sûre = safePaymentUrl(url);
  if (!sûre) return false;
  await WebBrowser.openBrowserAsync(sûre, { enableBarCollapsing: false, showTitle: true });
  return true;
}
