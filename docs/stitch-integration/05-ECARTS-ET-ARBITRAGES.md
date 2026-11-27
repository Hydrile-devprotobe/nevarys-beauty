# Écarts et arbitrages métier

Règle V5 appliquée : une fonction visible dans Stitch mais absente du code **n'est pas simulée** (pas de faux compte à rebours, de faux avis, de faux compteur de fidélité, de bouton sans effet). Chaque écart est listé pour décision avant toute activation. Estimations en lots indicatifs (S ≈ quelques jours, M ≈ 1–2 semaines, L ≈ plus).

| Réf. | Fonction (exports Stitch) | Ce qu'il faudrait | Prérequis / risques | Taille | Décision attendue |
|---|---|---|---|---|---|
| A1 | Comptes clients : connexion, inscription, profil, adresses, historique, favoris (005, 024, 028, 053) | Modèle client distinct des comptes équipe, authentification client, rattachement des commandes, RGPD (consentement, export, suppression) | Ne pas mélanger avec les comptes WORKSHOP (MFA, rôles) ; politique de confidentialité à mettre à jour | L | Ouvrir les comptes ou rester « sans compte » |
| A2 | Fidélité, Cercle, VIP (031, 052, 053) | Règles d'acquisition et d'usage des points, statut VIP, écrans client et WORKSHOP | Dépend de A1 ; impact comptable (provision des points) | M–L | Programme oui/non, règles |
| A3 | Box et abonnements (040, 041) | Produit composé, configurateur, paiement récurrent | Mobile Money ne gère pas le prélèvement automatique : renouvellement manuel à chaque échéance | L | Offre Box oui/non, mode de renouvellement |
| A4 | Promotions, codes promo, prix barrés, ventes flash (010, 018, 052) | Modèle de remise (période, plafond, cumul), affichage du prix barré, contrôle serveur du total | Le total serveur reste la seule référence ; journal d'audit des remises | M | Politique commerciale |
| A5 | Compte à rebours de vente flash (010) | Dépend de A4 : fin de vente réelle côté serveur | Ne jamais afficher un compte à rebours fictif | S (après A4) | — |
| A6 | Notes et avis clients (010, 015) | Collecte après livraison, modération, mentions légales | Avis vérifiés uniquement (liés à une commande livrée) | M | Oui/non, modération |
| A7 | Conciergerie WhatsApp (010, 015, 043) | Numéro professionnel, horaires, lien `wa.me` ; option WhatsApp Business API | Données personnelles transitant par un tiers ; disponibilité réelle de l'équipe | S (lien) – M (API) | Numéro et horaires |
| A8 | Carte bancaire, paiement à la livraison (022) | Activation d'un moyen de paiement réel chez le prestataire ; procédure de caisse pour la livraison | Contrat prestataire ; risque d'impayés à la livraison ; impact sur le stock réservé | M | Moyens à ouvrir |
| A9 | Diagnostic beauté, newsletter (010) | Questionnaire et recommandations ; inscription e-mail avec double confirmation | Consentement explicite ; contenus à rédiger | M | Oui/non |
| A10 | Filtres catalogue : prix, marque, famille olfactive, contenance ; pagination ; vue liste (011) | Champs « marque » et « famille olfactive » au catalogue, saisie dans WORKSHOP, index | Saisie à compléter pour tout le catalogue | M | Champs à créer |
| A11 | Pyramide olfactive structurée (notes de tête, cœur, fond) (015) | Champs structurés au lieu du texte libre `notes` | Reprise des fiches existantes | S–M | Oui/non |
| A12 | Échantillons offerts, emballage cadeau, gravure (015, 018) | Options de ligne, stock d'échantillons, prix éventuel | Préparation logistique | M | Oui/non |
| A13 | Statistiques et graphiques : CA, répartition, pipeline (043, 055, 057) | Agrégats sur commandes payées, graphiques accessibles, exports | Fuseau Africa/Douala, définition des indicateurs | M | Indicateurs prioritaires |
| A14 | Logistique : flottes, coursiers en direct, manifeste PDF (047, 048) | Intégration transporteur ou saisie manuelle, génération PDF | Dépend des partenaires de livraison | M–L | Partenaires |
| A15 | Écran des passerelles de paiement (054) | Lecture seule : état des fournisseurs, derniers webhooks, taux d'échec | Jamais d'affichage de clé ; données réelles seulement | S–M | Oui/non |
| A16 | Onboarding mobile (brief 02–04) | 3 écrans de présentation au premier lancement | Contenus et visuels sous droits | S | Oui/non |
| A17 | Notifications (brief 35) | Notifications push de statut de commande | Service push, consentement | M | Oui/non |
| A18 | Magazine et conseils (brief 36, export 010) | Contenus éditoriaux publiables depuis WORKSHOP | Rédaction, droits des images | M | Oui/non |

## Choix faits sans arbitrage (réversibles)

| Choix | Raison |
|---|---|
| Promesses Stitch non reprises : « 100 % authentiques », « certifiés par les maisons », « livraison 24 h », « 7j/7 », « +18 % », « 4,8/5 » | Non vérifiables ou faux pour ce catalogue (inspirations, délais par zone) |
| Bandeau d'annonce : « Livraison par zone · frais et délai affichés avant paiement · Prix en FCFA · MTN MoMo / Orange Money » | Uniquement des faits garantis par le code |
| Tuiles « Nos univers » = catégories réellement en vente, nombre d'articles réel | Données réelles |
| Vignette produit de l'ouverture = 1er article de la sélection (prix et disponibilité calculés) | Données réelles |
| Ajout rapide depuis la carte uniquement pour une variante unique en stock ; sinon « Choisir un format » | Même vue `panier_ajouter`, mêmes contrôles de stock ; pas de choix implicite de format |
| Aperçu WORKSHOP : bouton « Ajouter » inactif (`aria-disabled`), sans formulaire | Un aperçu ne doit jamais créer de panier |
| Page du prestataire simulé laissée neutre (gris/blanc) | Ne doit pas ressembler à BEAUTY |
| QR d'enrôlement MFA sur fond blanc | Lisibilité par les applications d'authentification |
| Icônes : sprite SVG du projet conservé (pas de Material Symbols) | CSP, pas de CDN, cohérence |
