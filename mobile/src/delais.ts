// Temps d'attente de l'application (ms), réunis ici pour rester lisibles et testables. Les durées d'animation, elles,
// viennent des jetons (`motion` dans theme.tsx) : aucune n'est écrite dans un écran.
import { jetonsMouvement as m } from './jetons.ts';

export const delais = {
  /** Pause de frappe avant d'interroger le serveur (recherche, devis). */
  recherche: 350,
  devis: 250,
  /** Le clavier s'ouvre une fois l'écran en place. */
  focus: m['dur-nav'],
  /** Présence minimale de l'écran de lancement : évite un clignotement. */
  lancement: m['dur-cinematic'],
  /** Lecture d'un message bref ; un message d'erreur reste plus longtemps. */
  message: 3200,
  messageErreur: 5000,
  seconde: 1000,
  /** Relecture automatique d'un paiement en attente. */
  verification: 10_000,
  /** Adresse locale d'un justificatif, libérée une fois le téléchargement lancé. */
  liberation: 5000,
  /** Délai maximal d'une requête. */
  requete: 15_000,
} as const;
