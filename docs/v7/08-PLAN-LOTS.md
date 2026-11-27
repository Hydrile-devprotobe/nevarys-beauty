# Plan détaillé des lots V7 (après validation D01–D19)

Principes : chaque lot = modèles et migrations additives réversibles, services, API, UI réelle, permissions serveur, tests, captures, mise à jour du registre, commit local, rapport. Priorité **D01**. Les éléments indépendants avancent en parallèle. Aucun push, déploiement, APK ni service externe sans autorisation distincte.

## Ordre de production (dépendances)

```
D01 comptes ──┬─ D02 CRM (B) ── D12 analytics (en dernier)
              ├─ D03 avis (invités : indépendant ; connectés : D01)
              ├─ D04 favoris, recommandations (+ D16 familles)
              ├─ D10 messagerie ── D18 mobile (push préparé)
              ├─ D06 promotions ── D07 fidélité ── D08 parrainage
              ├─ D09 cartes cadeaux
              └─ D05 coffrets/Box (+ D17 annulations/retours)
Indépendants : D11 contenus · D13 paramètres · D14 supervision · D15 logistique · D16 catalogue · D17 · D19 légal
```

## Lots

| Lot | Contenu | Domaines | Éléments (registre) | Migrations additives prévues | Livrable de preuve |
|---|---|---|---|---|---|
| **L2a — Comptes clients** | inscription, OTP e-mail, connexion, récupération, profil, adresses, préférences, sécurité, confidentialité, suppression, historique des commandes, rattachement des commandes invitées | D01 | B007–B013, B052, B066, B070, B078–B087 | `customers` (Client, AdresseClient, ConsentementClient, CodeVerification, LimiteClient) ; `orders.Commande.client` nullable ; choix d'audit | tests sécurité (essais, énumération, session), parcours Chromium, captures 320/768/1440 |
| L2b — Catalogue avancé | marques, familles olfactives, filtres, meilleures ventes 30 j (paramétrable), index des collections | D16 | B016, B019, B022, W020 | `Marque`, champs optionnels `Produit` | filtres, API `/api/catalog` rétrocompatible |
| L2c — Avis | dépôt par preuve d'achat, modération, réponse, moyenne dès 3 avis | D03 | B027, B028 | `Avis`, `ReponseAvis`, `SignalementAvis` | tests (1 avis/ligne livrée, modération) |
| L2d — Favoris, recommandations | favoris synchronisés, recommandations déterministes, **architecture IA sans fournisseur** | D04 | B029–B032 (B030 bloqué) | `Favori` | tests, interface IA marquée « non active » |
| **L3a — Coffrets** | coffrets (composants, stock par composant) | D05 | B033, B034 | `Coffret`, `CoffretLigne` | tests de stock par composant |
| L3b — Box et abonnements | formules, périodicités, échéances manuelles, rappels, suspension/résiliation | D05 (+D17) | B035–B045, W092–W103 | `FormuleBox`, `Abonnement`, `EcheanceAbonnement` | paiement hébergé simulé, concurrence stock |
| L3c — Tunnel d'achat | code promo au panier, modes de livraison (retrait désactivé), annulation, facture PDF | D06, D15, D17 | B048, B053, B071, B072 | `Facture`, champs d'annulation | totaux serveur, idempotence |
| **L4 — Fidélité** | promotions, codes, ventes flash, bannières ; NÉVARYS PRIVILÈGE (points, niveaux, récompenses) ; parrainage ; cartes cadeaux | D06–D09 | B048, B088–B100, W069, W074–W091 | `Promotion`, `CodePromo`, `MouvementPoints`, `Niveau`, `Recompense`, `Parrainage`, `CarteCadeau` | paramètres de recette, audit, concurrence des soldes |
| **L5 — CRM, SAV, communication, contenus** | CRM, notes, segmentation ; messagerie et tickets ; satisfaction ; retours/échanges ; contenus ; six espaces légaux + page Cookies | D02, D10, D11, D17, D19 | W061–W068, B101–B117, W117–W136 | `NoteClient`, `Segment`, `MessageSAV`, `Article`, `QuestionFAQ`, types de politique | pièces jointes (5 Mo), droits des contenus |
| **L6 — WORKSHOP opérations** | catalogue, stock, commandes, finance, logistique restants | D15, D17 | W012, W013, W044, W046, W050–W056, W104–W116, W025, W051 | `ChecklistModele`, `SessionInventaire` | permissions, files |
| **L7 — Analytics, administration, supervision** | indicateurs définis et réconciliés, exports, rapports planifiés ; paramètres ; supervision | D12, D13, D14 | W080, W137–W150, W161–W177, T023 | `ParametreEntreprise`, `Incident`, `RapportPlanifie` | réconciliation avec le rapprochement |
| **L8 — Mobile et composants** | réseau, version, liens profonds, partage, paramètres, préférences de notification, préparation push ; composants restants | D18 | M003–M012, B001–B004, T-restants | `ConfigurationApplication` | **aucune APK reconstruite sans autorisation** |
| **L9 — Recette globale** | ré-audit des 344 avec preuves, performance, accessibilité, régression visuelle, HTTP production | tous | 344 | — | matrice finale, rapport par espace |

## Indépendants à poursuivre en parallèle

`python3 scripts/v7/registre.py suivant` (45 éléments sans décision requise au démarrage) : tableau de bord (W012, W013, W117), finance (W106, W107, W113, W114, W116), files de commandes (W050, W053–W056), composants (T006, T008, T010, T013, T019), pages d'erreur (B120, W179), session expirée (W006).

## Critères de clôture d'un élément

« complet testé » = rendu réel (application Django ou mobile, jamais le prototype), action réelle quand elle existe, permission serveur vérifiée, états (vide, erreur, chargement), responsive 320–3840 px, accessibilité clavier, test automatisé et résultat. Un élément bloqué par un service externe n'est jamais déclaré complet sans preuve réelle.
