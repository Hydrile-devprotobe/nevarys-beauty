# Décisions D01–D19 validées par le propriétaire (27 novembre 2026)

Source verbatim : `decisions-D01-D19-validees.txt`. Ce fichier la met en forme pour le développement ; **en cas de doute, le texte source fait foi**. L'objectif reste la couverture intégrale des 344 éléments : aucun périmètre minimal (MVP) n'est retenu.

## Décisions et paramètres

| Domaine | Verdict | Règles et paramètres retenus | Prérequis |
|---|---|---|---|
| D01 | VALIDÉ option A+ | Compte facultatif, achat invité conservé ; inscription e-mail + mot de passe ; **OTP par e-mail : 6 chiffres, 10 min, 5 essais** ; téléphone facultatif ; authentification indépendante de WORKSHOP ; rattachement sécurisé des commandes invitées ; suppression et anonymisation selon obligations légales ; **durées de conservation configurables, soumises à validation juridique** | — |
| D02 | VALIDÉ A puis B | CRM consolidé puis enrichi des comptes ; segmentation montant, récence, fréquence, zone ; Direction : fiches et notes ; Catalogue : agrégats ; Logistique : données de livraison seulement ; journalisation des accès sensibles | D01 (pour B) |
| D03 | VALIDÉ A et B | Avis clients connectés et invités avec preuve d'achat ; commande livrée ; note 1–5 ; **1 avis par ligne livrée** ; modération avant publication ; réponse officielle ; **moyenne dès 3 avis publiés** | — |
| D04 | VALIDÉ avec conditions | Favoris synchronisés web/mobile ; recommandations déterministes (catégories, familles olfactives, achats associés) ; IA : architecture et interface préparées **sans fournisseur actif ni simulation présentée comme fonctionnelle** ; activation sur autorisation distincte | D01, D16 |
| D05 | VALIDÉ option C | Coffrets, Box, abonnements à **renouvellement manuel** + rappels ; périodicités **mensuelle, bimestrielle, trimestrielle** configurables ; contenus, prix, formules administrables ; aucun prix réel inventé ; stock = quantités nécessaires de chaque composant ; réservation transactionnelle avant paiement avec expiration et libération ; suspension/résiliation avant l'échéance non payée ; aucun prélèvement automatique sans confirmation Notch Pay | D01, D17 |
| D06 | VALIDÉ option C | Codes, remises automatiques, ventes flash, bannières, éligibilité, limites ; **cumul interdit par défaut** ; **validation Direction au-delà de 20 %** (seuil proposé, configurable) ; prix de référence et comptes à rebours réels | — |
| D07 | VALIDÉ option B | Programme **NÉVARYS PRIVILÈGE**. Recette : **100 FCFA éligibles = 1 point ; 1 point = 5 FCFA ; validité 12 mois ; crédit après livraison ; retrait proportionnel au remboursement**. Niveaux (12 derniers mois, achats éligibles) : Essentiel < 100 000 ; Silver 100 000–249 999 ; Gold 250 000–499 999 ; Platinum ≥ 500 000 FCFA. Paramètres modifiables par la Direction et audités. **Activation commerciale après validation des marges et conséquences comptables** | D01, D06 |
| D08 | VALIDÉ option A | Parrainage en points : **200 parrain + 200 filleul** ; **max 10 récompenses/parrain/an** ; première commande éligible payée et livrée ; anti comptes multiples et auto-parrainage ; annulation en cas de remboursement | D01, D07 |
| D09 | VALIDÉ option A | Cartes cadeaux numériques : **5 000, 10 000, 25 000, 50 000, 75 000, 100 000 FCFA** (configurables) ; validité 12 mois sous réserve juridique ; codes sécurisés, solde transactionnel, utilisation partielle, historique ; pas de restriction définitive de remboursement avant validation juridique | D01 |
| D10 | VALIDÉ option B | Messagerie, tickets SAV, notifications internes, e-mails, satisfaction, préparation push ; **réponse cible 24 h ouvrées** ; pièces **JPEG, PNG, PDF, 5 Mo max**, validation serveur, contrôle de sécurité, accès privé ; aucun prestataire externe activé | D01 |
| D11 | VALIDÉ option B | Articles, conseils, tutoriels, vidéos, FAQ, calendrier éditorial par Catalogue et Communication ; médiathèque réutilisée ; **hébergement NÉVARYS** privilégié ; aucun contenu sans droits vérifiés | — |
| D12 | VALIDÉ option B | CA brut et net, commandes payées/livrées, panier moyen, meilleures ventes, ventes par période et zone, paiements/remboursements, fidélité/réachat, Box, promotions, stocks/ruptures, satisfaction ; exports CSV/PDF, rapports planifiés, graphiques accessibles ; **indicateurs définis et réconciliés avec les données financières** ; Africa/Douala | tous les domaines mesurés |
| D13 | VALIDÉ option B limitée | Direction : informations d'entreprise, logos, textes, paramètres commerciaux autorisés ; intégrations sensibles : modes et statuts seulement ; **aucun secret visible** ; SMTP préparé sans activation | — |
| D14 | VALIDÉ option B | Supervision (services, tâches, messages sortants, sauvegardes, incidents) **réservée à la Direction** ; incidents saisis à la main ; aucun secret ni état simulé | — |
| D15 | VALIDÉ option A | Checklist, inventaire physique, écarts motivés, seuils, suggestions de réapprovisionnement, import catalogue contrôlé ; **aucun écrasement direct du stock** ; retrait configurable mais **désactivé sans point réel validé** ; aucune commande fournisseur automatique | — |
| D16 | VALIDÉ option B | Marques et familles olfactives administrables, filtres avancés, **meilleures ventes sur 30 jours (configurable)** ; ne pas inventer marques ni caractéristiques | — |
| D17 | VALIDÉ option C | Annulations avant préparation ; retours guidés et inspection ; échanges = retour + nouvelle commande ; remboursements **manuels tracés** tant que l'API Notch Pay n'est pas validée ; **factures PDF** ; factures et politiques définitives soumises à validation fiscale et juridique | — |
| D18 | VALIDÉ option B avec conditions | Détection réseau, conservation du panier, reprise, liens profonds, partage, paramètres, versions, préférences de notification, préparation push ; **aucun fournisseur push activé, aucune APK reconstruite ou publiée sans autorisation distincte** | D10 |
| D19 | VALIDÉ avec conditions | Six espaces légaux ; **R1 : page Cookies et données** ; **B117 reste dans les 344** ; consentement approprié si traceurs non essentiels ; textes non validés **provisoires, jamais présentés comme définitifs** | — |

## Autorisations techniques

- **Autorisé** : développements correspondant aux décisions ; migrations **additives, réversibles, testées sur données fictives**.
- **Autorisation distincte requise** : migrations destructives, modifications sensibles de données existantes, changements d'infrastructure.
- **Paramètres commerciaux** (points, remises, montants, validités) : utilisables **en développement et en recette uniquement** ; aucune activation commerciale en production sans autorisation.

## Services externes (préparés, jamais activés)

SMTP transactionnel, notifications push, assistant IA, liens profonds Android/iOS. Fournisseurs et domaines d'envoi **à valider**. Aucun élément bloqué par un service externe n'est déclaré complet sans preuve réelle.

## Interdits permanents

Aucun push, fusion, déploiement, publication d'APK, activation de service externe ni paiement réel sans autorisation explicite.

## Exigences de production

344 éléments ; Imperial Nocturne ; maquettes Stitch ; interfaces V5/V6 ; Motion Design System ; responsive ; accessibilité ; sécurité ; permissions ; données réelles ; règles serveur.

## Conséquences sur le registre

- Colonnes ajoutées à `inventaire-344.csv` : `domaine` (D01–D19) et `validation` ; `dependances` contient désormais les **prérequis réels** ; `decision` porte la décision validée.
- **B117** : exclusion abandonnée, l'élément redevient « absent » à produire (page Cookies et données).
- Éléments « bloqués » (B030 assistant IA, M001/M002 push, W167 SMTP) : décision validée, mais la fonction réelle reste bloquée tant que le service n'est pas activé sur autorisation distincte ; l'architecture et l'interface sont préparées sans être déclarées complètes.
- Le statut métier « à arbitrer » est supprimé : les 152 éléments concernés sont « absent » (arbitrage rendu).
