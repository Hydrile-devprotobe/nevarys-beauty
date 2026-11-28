// Hôtes de paiement approuvés (module pur, testé). Seules les pages HTTPS de ces hôtes, sans port ni identifiants, s'ouvrent.
// L'application ne collecte jamais de PIN ni de code d'autorisation Mobile Money.

export function parseHosts(list: string | undefined) {
  return (list ?? '').split(',').map(host => host.trim().toLowerCase()).filter(Boolean);
}

/** Seules les pages HTTPS des hôtes approuvés s'ouvrent (sans port ni identifiants). */
export function approvedPaymentUrl(value: unknown, hosts: string[]) {
  if (typeof value !== 'string' || !value) return undefined;
  try {
    const url = new URL(value);
    if (url.protocol === 'https:' && !url.username && !url.password && !url.port && hosts.includes(url.hostname.toLowerCase())) {
      return url.toString();
    }
  } catch {
    // Une URL mal formée ne doit jamais être ouverte.
  }
  return undefined;
}
