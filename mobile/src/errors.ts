// Messages d'erreur lisibles (module pur, testé) : jamais de code technique ni de trace à l'écran.
import { ApiError } from './http.ts';

const MESSAGES: Record<string, string> = {
  invalid_credentials: 'E-mail ou mot de passe incorrect.',
  email_not_verified: 'Votre adresse e-mail n’est pas encore confirmée.',
  too_many_attempts: 'Trop d’essais. Patientez quelques minutes avant de réessayer.',
  code_invalid: 'Ce code n’est pas valable. Vérifiez-le ou demandez-en un nouveau.',
  code_expired: 'Ce code a expiré. Demandez-en un nouveau.',
  code_locked: 'Trop de codes erronés. Demandez-en un nouveau.',
  weak_password: 'Ce mot de passe est trop faible. Utilisez au moins 12 caractères, sans le limiter à des chiffres.',
  terms_required: 'Acceptez les conditions de vente pour continuer.',
  invalid_phone: 'Saisissez un numéro camerounais valide, par exemple 6 99 00 00 00.',
  invalid_address: 'Vérifiez l’adresse : ville livrable, quartier desservi et téléphone valide.',
  address_limit: 'Vous pouvez enregistrer 10 adresses au maximum.',
  not_found: 'Cet élément est introuvable.',
  unauthorized: 'Votre session a expiré. Reconnectez-vous.',
  market_unavailable: 'La boutique est momentanément indisponible.',
  forbidden: 'Vous n’avez pas accès à cette page.',
  limit_unavailable: 'Le service est momentanément indisponible. Réessayez dans un instant.',
  offline: 'Connexion interrompue. Vérifiez votre réseau et réessayez.',
  insecure_base: 'La boutique est momentanément indisponible.',
  invalid_response: 'Réponse inattendue du service. Réessayez.',
  idempotency_key_reused: 'Cette demande a déjà été envoyée avec d’autres données. Recommencez.',
  not_cancellable: 'Cette commande ne peut plus être annulée.',
  not_returnable: 'Ce retour n’est pas possible pour cette commande.',
  not_refundable: 'Cette demande de remboursement n’est pas possible.',
  review_refused: 'Vous ne pouvez pas déposer d’avis pour cet article.',
  subscription_refused: 'Cette opération n’est pas possible pour cet abonnement.',
  invalid_amount: 'Ce montant n’est pas proposé.',
  invalid_card_purchase: 'Vérifiez les informations de la carte cadeau.',
  invalid_device: 'Appareil invalide.',
  refused: 'Cette demande n’a pas pu être acceptée.',
};

// Codes pour lesquels le texte local est préféré ; sinon le message précis du serveur (refus métier) est affiché.
const LOCAL_FIRST = new Set([
  'invalid_credentials', 'email_not_verified', 'too_many_attempts', 'code_invalid', 'code_expired', 'code_locked', 'weak_password',
  'terms_required', 'invalid_phone', 'invalid_address', 'address_limit', 'not_found', 'unauthorized', 'offline', 'insecure_base',
  'invalid_response', 'idempotency_key_reused', 'invalid_device', 'invalid_amount', 'market_unavailable', 'forbidden',
]);

export function errorMessage(error: unknown, fallback = 'Un souci est survenu. Réessayez dans un instant.') {
  if (!(error instanceof ApiError)) return fallback;
  if (LOCAL_FIRST.has(error.code)) return MESSAGES[error.code] ?? fallback;
  if (error.message && error.message !== error.code) return error.message;
  if (MESSAGES[error.code]) return MESSAGES[error.code];
  if (error.status === 401) return MESSAGES.unauthorized;
  if (error.status === 403) return MESSAGES.forbidden;
  if (error.status === 429) return MESSAGES.too_many_attempts;
  if (error.status >= 500) return 'Le service est momentanément indisponible. Réessayez dans un instant.';
  return fallback;
}

/** Erreurs rattachées à des champs : `{ champ: message }` à partir de `fields` / `details` du serveur. */
export function fieldErrors(error: unknown, map: Record<string, string> = {}): Record<string, string> {
  if (!(error instanceof ApiError)) return {};
  const sortie: Record<string, string> = {};
  const noms = error.fields.length ? error.fields : Object.keys(error.details);
  for (const f of noms) sortie[map[f] ?? f] = MESSAGES[error.code] ?? error.details[f] ?? errorMessage(error);
  return sortie;
}

export type EtatErreur = { titre: string; texte: string; icone: 'wifioff' | 'lock' | 'clock' | 'info' | 'search'; action: 'reessayer' | 'connexion' | null };

const duree = (s: number) => s < 60 ? `${s} seconde${s > 1 ? 's' : ''}` : `${Math.ceil(s / 60)} minute${s > 60 ? 's' : ''}`;

/** Écran d'erreur : ce qui s'est passé et ce que la personne peut faire. Le code technique n'apparaît jamais. */
export function etatErreur(error: unknown): EtatErreur {
  const e = error instanceof ApiError ? error : new ApiError(500, 'error');
  if (e.offline || e.status === 0) return { titre: 'Connexion interrompue', texte: 'Vérifiez votre réseau, puis réessayez. Votre sac est conservé.', icone: 'wifioff', action: 'reessayer' };
  if (e.status === 401) return { titre: 'Session expirée', texte: 'Reconnectez-vous pour retrouver cette page.', icone: 'lock', action: 'connexion' };
  if (e.status === 403) return { titre: 'Accès refusé', texte: errorMessage(e), icone: 'lock', action: null };
  if (e.status === 404) return { titre: 'Page introuvable', texte: 'Cet élément n’existe plus ou n’est plus proposé.', icone: 'search', action: null };
  if (e.status === 429) return { titre: 'Trop de demandes', texte: `Patientez ${e.retryAfter ? duree(e.retryAfter) : 'quelques minutes'} avant de réessayer.`, icone: 'clock', action: 'reessayer' };
  if (e.status >= 500) return { titre: 'Service indisponible', texte: `Réessayez dans ${e.retryAfter ? duree(e.retryAfter) : 'un instant'}. Votre sac est conservé.`, icone: 'clock', action: 'reessayer' };
  return { titre: 'Un souci est survenu', texte: errorMessage(e), icone: 'info', action: 'reessayer' };
}
