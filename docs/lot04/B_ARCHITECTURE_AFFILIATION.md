# LOT 04 — Phases B à D : architecture de l'affiliation

## 1. Principes (mandat)

- Application Django additive `affiliation` ; niveau unique, aucun droit d'entrée, aucune rémunération du recrutement,
  aucun ledger, aucun calcul de commission, aucun retrait, aucun fournisseur Mobile Money, aucune transaction réelle.
- L'affilié n'a **aucun** accès à WORKSHOP, aux clients ou aux autres affiliés. Identifiants externes opaques
  (`code_public`, code de lien), jamais d'identifiant séquentiel dans une URL publique (sauf l'ID du lien, protégé
  par vérification de propriété → 404 uniforme).
- Chemin client inchangé : aucune obligation de compte, de panier ou de paiement pour un visiteur venu d'un lien.

## 2. Identité et sessions

| Sujet | Choix |
|---|---|
| Modèle | `affiliation.Affilie` (e-mail unique, téléphone E.164 + HMAC, mot de passe haché Django, `version_session`) |
| Hôte | chemin `/affilies/` sur l'hôte BEAUTY (pas de troisième hôte, aucun DNS) |
| Session | clés de session propres, `cycle_key()` à la connexion (anti-fixation), `version_session` incrémentée à la suspension/révocation/changement de mot de passe → sessions révoquées |
| Limites | `LimiteAffilie` (fenêtre fixe en base, clés hachées) : candidature, connexion (par adresse et par réseau), création de lien, ré-authentification |
| Réponses | uniformes (candidature : même redirection que l'adresse soit connue ou non ; connexion : message unique) |
| Step-up | ré-authentification par mot de passe avec durée de validité, **préparée** pour les futurs retraits / changement de numéro (rien n'est exécuté) |
| Hachage | hacheurs Django en place (PBKDF2) ; Argon2id non adopté (dépendance absente du verrou `uv`), consigné en DEC |
| En-têtes | `Cache-Control: no-store` sur l'espace, `Referrer-Policy: same-origin` sur les formulaires (`no-referrer` casse la vérification CSRF), CSP `script-src 'self'` (aucun script en ligne) |

## 3. Cycle de vie (voir A_MATRICE…)

candidature → en attente → actif ↔ suspendu → révoqué ; refusé. Historique `HistoriqueAffilie` et évènement d'audit
à chaque décision ; aucun candidat réel n'est activé par le code ; les données de candidature sont minimisées
(nom affiché, e-mail, téléphone, canal, acceptation de la charte versionnée).

## 4. Liens personnels et attribution

- Lien = `https://<BEAUTY>/?aff=<code opaque>` ; création, copie, partage **manuels** (WhatsApp : lien de partage
  préparé, jamais d'envoi automatique) ; mention « Lien de partenariat » ; aucun nom, e-mail ni téléphone dans l'URL.
- Code public (identifie l'affilié côté staff) ≠ jeton de suivi privé : le jeton de suivi n'est stocké que sous forme
  d'empreinte HMAC (`preuve_hmac`).
- Capture : `?aff=` est lu, puis redirection 302 vers l'URL propre ; stockage **session seulement** (cookie de session
  technique, déjà utilisé par le panier), jamais d'empreinte d'appareil, jamais de cookie de suivi non essentiel ;
  **capture désactivée par défaut** (`ParametresAffiliation.capture_publique = False`) tant que la question P-01 n'a pas
  été validée par un juriste.
- Règle pilote `pilote-lot04-v1` : (1) une attribution valide déjà portée par la demande est conservée ; (2) sinon le
  premier lien valide reçu dans la fenêtre configurée ; (3) jamais écrasée par un lien postérieur. Une vente = au plus
  une attribution (contrainte d'unicité). Pas de cumul avec le parrainage historique (DEC-233 : `parrainage_cumulable`).
  Auto-attribution détectée (même téléphone) → anomalie à vérifier, **aucune sanction automatique**.
- Concurrence : verrou `Demande` puis `Affilie` ; ré-contrôle du statut après verrou ; point de sauvegarde (savepoint)
  pour qu'une erreur d'affiliation n'annule jamais une vente ; prix, stock, paiement et livraison inchangés.
- Gel : `fige_le` à la conversion demande → commande ; l'attribution suit la commande (`lier_commande`).

## 5. Paramètres pilotes (configurables, non définitifs, WORKSHOP › Affiliés › Réglages pilotes)

| Paramètre | Valeur par défaut | Statut |
|---|---|---|
| candidatures ouvertes | non | décision propriétaire |
| capture publique des liens | non | **P-01** : validation juridique requise |
| fenêtre d'attribution | 7 jours | proposition R1, pilote, à valider |
| liens actifs max par affilié | 10 | pilote |
| échecs de connexion avant blocage | 5 par 15 min (`NEVARYS_AFFILIE_ECHECS_MAX`, `_FENETRE_MIN`) | pilote, à calibrer |
| inactivité de session / validité du step-up | 30 min / 10 min | pilote |
| candidatures par réseau et par fenêtre | 5 (`NEVARYS_AFFILIE_CANDIDATURES_PAR_RESEAU`) | pilote |
| règle d'attribution | `pilote-lot04-v1` | non définitive |

Aucun taux, seuil, délai de paiement, arrondi ou solde de commission n'est décidé.

## 6. Espace affilié (BEAUTY, mobile d'abord)

Pages : présentation, candidature, connexion, espace (statut), liens (création, copie, partage, révocation),
statistiques agrégées **de ses propres liens** (décomptes seulement : ni montant, ni date, ni client), sécurité
(mot de passe, déconnexion), aide. Mention explicite : « Aucune commission ni retrait n'est activé ». Aucune route de
retrait, de solde ou de commission (404 testé).

## 7. WORKSHOP › Affiliés (une des 7 rubriques)

Sections : candidatures, affiliés (liste filtrable paginée, fiche), liens, attributions (+ attribution manuelle),
anomalies, journal d'audit, réglages pilotes. Filtres et pagination bornés, requêtes bornées (test N+1), français,
FCFA/XAF, aucun classement incitant au recrutement, coordonnées visibles seulement avec `gerer_affiliation`.

## 8. Migrations

| Migration | Contenu | Réversible |
|---|---|---|
| `affiliation/0001_lot04_affiliation` | 7 tables | oui (les données affiliés sont perdues au retour : sauvegarde préalable) |
| `operations/0023_lot04_affiliation` | action d'audit `affiliation` | oui |
| `orders/0009_lot04_resolution_ecart_retour` | statut logistique `retournee` | oui |
| `livraisons/0002_lot04_resolution_ecart_retour` | `ResolutionEcart`, statut `ecart_clos` | oui |

Répétition : `scripts/lot04/migration_copie.sh` (copie fictive, sauvegarde, migration, nouvelles données, retour arrière
avec données, réapplication, restauration vérifiée).
