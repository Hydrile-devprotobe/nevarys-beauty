// Comparaison de versions « majeure.mineure.correctif » (M003 : invitation non bloquante à mettre à jour).
export function compareVersions(a: string, b: string): number {
  const pa = a.split('.').map(n => parseInt(n, 10) || 0);
  const pb = b.split('.').map(n => parseInt(n, 10) || 0);
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    const d = (pa[i] ?? 0) - (pb[i] ?? 0);
    if (d !== 0) return d > 0 ? 1 : -1;
  }
  return 0;
}

/** Version plus récente à proposer, sauf si elle est bloquante (géré ailleurs) ou déjà écartée par l'utilisateur. */
export function updateToOffer(installed: string, latest: string | undefined, required: boolean, dismissed: string | null): string | null {
  if (required || !latest) return null;
  if (compareVersions(latest, installed) <= 0) return null;
  return dismissed === latest ? null : latest;
}
