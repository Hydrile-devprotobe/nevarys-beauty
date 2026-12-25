# C03 — Identités et Zero Trust (rien n'est activé en production)

## Fait et testé
- **C1 / R-123** : réinitialisation du second facteur affilié par deux personnes distinctes (demande, approbation,
  refus, expiration 24 h, sans auto-approbation, sessions révoquées, audit). Sans migration : le journal d'audit en
  écriture seule porte la demande. Tests : `affiliation/tests/test_second_facteur.py`.
  Complété au contre-audit (C10) : « distinctes » s'entend de la **personne** (R-63) et non du compte ; deux comptes
  rattachés à une même personne ne s'approuvent pas, et en mode strict (production) un compte non rattaché ne décide
  pas. Test rouge puis vert dans le même fichier.
- **C1** : enrôlement renforcé par code au courriel, **préparé et inactif** (`NEVARYS_AFFILIE_ENROLEMENT_RENFORCE`),
  refusé en production tant que le canal réel n'est pas validé.
- **R-124** : compteurs d'échecs atomiques, vérifiés en multiprocessus (`core/tests/test_e02_k_essais.py`, acquis V01).
- **R-117** : identifiant de partie de confiance = hôte WORKSHOP, origine exacte, cadres tiers refusés, à
  l'enrôlement comme à la vérification (`accounts/tests/test_passkeys.py`). **C2 : domaine définitif non choisi**,
  aucun enrôlement réel.

## C3 / R-38 — jetons de suivi et cartes cadeaux (deux objets distincts)

| | Jeton de suivi de commande | Code de carte cadeau |
|---|---|---|
| Fabrication | HMAC-SHA256(`SECRET_KEY`, commande + sel), 256 bits | 16 caractères parmi 31, aléatoires |
| En base | empreinte SHA-256 seule | HMAC seul ; clair effacé à la confirmation, sinon après le délai `CLAIR_JOURS` |
| Droits donnés | suivi (dont quartier et repère de livraison), vérification du paiement, SAV, annulation, retour, avis | valeur monétaire |
| Expiration | **aucune** | 12 mois après activation (existant) |
| Révocation | **aucune par commande** | blocage, annulation (existant) |
| Rotation | `SECRET_KEY` + `nevarys_reemettre_jetons` (tous les anciens liens refusés) | nouveau code par l'équipe ; `NEVARYS_ANCIENNES_CLES_CARTES` |

**Propositions, non activées, à arbitrer par le propriétaire :**
1. Suivi : révocation à la demande en renouvelant le sel d'une commande (champ existant, aucune migration) ; nouveau
   lien envoyé au courriel de la commande.
2. Suivi : après clôture (livrée ou échouée, délais de retour passés), lecture seule ; aucune expiration tant qu'une
   commande, un retour ou un remboursement est en cours. Durée à fixer.
3. Cartes : ne raccourcir la validité d'aucune carte déjà émise ; validité de 12 mois à valider juridiquement.

Aucun code existant n'est invalidé.

## C4 / R-149 — conservation et purge

| Données | Mécanisme | État |
|---|---|---|
| Codes de vérification clients | supprimés après 1 jour | actif |
| Compteurs de débit et d'essais | supprimés une fois inertes | actif |
| Défis et limites affiliés | `affilies_purger` (30 j / 2 j) | actif à l'exécution |
| Coordonnées des commandes closes | anonymisation, `NEVARYS_CLIENT_CONSERVATION_COMMANDES_JOURS` | **inactif (0)** |
| Blocage de connexion (identifiant, IP) | `NEVARYS_JOURNAUX_CONNEXION_JOURS` (nouveau) | **inactif (0)** |
| Journal d'audit | écriture seule, jamais purgé | durée à décider |

`nevarys_purge_clients` simule par défaut ; seul `--appliquer` écrit. Aucune purge réelle n'a été exécutée. Point de
départ proposé, **hypothèse et non règle juridique** : 90 jours pour les tables de blocage. Aucune durée n'est fixée
sans validation juridique. Aucune purge n'est planifiée sur la VM (à décider avec les durées), ni `clearsessions`.
