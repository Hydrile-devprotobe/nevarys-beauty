// Formats d'affichage (module pur) : montants en FCFA entiers, dates en français, numéros camerounais.
export function fcfa(amount: number | null | undefined) {
  if (amount === null || amount === undefined) return '—';
  return `${String(Math.round(amount)).replace(/\B(?=(\d{3})+(?!\d))/g, ' ')} FCFA`;
}

const MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'];
export function dateFr(iso: string | null | undefined, avecHeure = false) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  const jour = `${d.getDate()} ${MOIS[d.getMonth()]} ${d.getFullYear()}`;
  return avecHeure ? `${jour}, ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}` : jour;
}

export function phoneE164(value: string) {
  const digits = value.replace(/[ .-]/g, '').replace(/^(?:\+237|00237)/, '');
  return /^6\d{8}$/.test(digits) ? `+237${digits}` : undefined;
}

export function emailValide(value: string) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value.trim());
}

/** Contrôle minimal côté appareil (le serveur reste seul juge) : 12 caractères, pas uniquement des chiffres. */
export const MOT_DE_PASSE_MIN = 12;
export function motDePasseAcceptable(value: string) {
  return value.length >= MOT_DE_PASSE_MIN && !/^\d+$/.test(value);
}

export function pluriel(n: number, singulier: string, plur = `${singulier}s`) {
  return `${n} ${n > 1 ? plur : singulier}`;
}
