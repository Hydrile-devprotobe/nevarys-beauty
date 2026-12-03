# NÉVARYS BEAUTY — LOT 01 — Préparation des tests de la phase D (fichier de travail interne)

Statut : **préparation uniquement**. Aucun test humain n'a été réalisé ; aucun résultat n'est simulé. Un test automatisé (Playwright, axe) **n'est jamais** présenté comme un test avec de vrais utilisateurs. Ce document reprend et précise `docs/production/rapports/LOT_00_CLOTURE/RAPPORT_C7_PROTOCOLE_TESTS_UTILISATEURS_20261202.txt`.

## 1. Objets comparés (aucun vainqueur désigné d'avance, DEC-241 et DEC-250)
- **Accueils** : C1 « Une signature, une action », C2 « Boutique d'abord », C3 « Confiance et explication », C4 « C2 + réassurance courte » (maquettes `maquettes/1-accueils.html`).
- **Formulaire de réservation** : A intégré compact, B bouton persistant + feuille accessible, C écran dédié (`maquettes/2-reservation.html`, écrans F-A, F-B1/F-B2, F-C1/F-C2).

## 2. Mesures déjà faites sur les maquettes (aucune ne remplace un test humain)
- Position du premier champ et du bouton (écran de 320 × 640 à 430 × 932), nombre de défilements avant le bouton : voir le rapport de phase C (tableau de comparaison).
- Nombre d'interactions minimales : A = 6 (prénom, nom, téléphone, quartier, choix de la ville, « Réserver ») ; B = 7 (+ ouverture de la feuille) ; C = 7 (+ navigation vers l'écran dédié) ; format et quantité à leurs valeurs par défaut.

## 3. Protocole (phase D)
- **Participants** : représentatifs du Cameroun (Douala, Yaoundé ; femmes et hommes ; 18-24, 25-34, 35-49, 50+ ; première expérience d'achat en ligne et habitués ; utilisateurs de WhatsApp ; aisance numérique variée). Recrutement avec consentement éclairé ; données fictives ; participants anonymisés (P01…). Taille indicative : 5 à 8 par profil et par tour pour trouver les problèmes majeurs ; **au moins 20 pour interpréter un temps de tâche** ou mesure en pilote (A4 : source unique NN/g, confiance faible à moyenne). Les nombres exacts sont à décider avec le propriétaire.
- **Appareils et réseaux** : smartphones Android d'entrée et de milieu de gamme (Chrome), forfait réel de l'opérateur du participant (3G/4G lente), un appareil par participant ; relever modèle, version Android, opérateur, débit ; au moins un test clavier externe et un test lecteur d'écran (TalkBack) pour l'accessibilité.
- **Ordre** : alterner l'ordre des variantes (rotation) pour éviter un effet d'apprentissage ; une seule variante de formulaire par participant **ou** rotation complète avec mesure de l'effet d'ordre (à décider).
- **Tâches** : (1) à partir d'un lien produit, réserver (A, B ou C) ; (2) retrouver la référence et le lien ; (3) partager le lien volontairement ; (4) annuler depuis l'appareil d'origine ; (5) demander l'annulation depuis un autre appareil ; (6) lien perdu : retrouver ; (7) depuis l'accueil, trouver et réserver un produit (C1 à C4) ; (8) pour l'équipe : rappeler et confirmer ; pour l'affilié : copier son lien, lire ses commissions, demander un retrait d'argent.
- **Mesures** : temps de tâche (chronométré par l'observateur, du chargement à la confirmation), taux de réussite sans aide, erreurs (champs, boutons, messages), abandons et étape, nombre de taps/clics, défilements, compréhension (« que s'est-il passé ? », « que doit-il se passer ensuite ? », « que peut-on faire avec ce lien ? »), difficultés exprimées, satisfaction sur une échelle simple en 5 niveaux (option).
- **Seuils** : l'objectif « réservation en moins de 60 secondes » n'est un **objectif à tester**, non une promesse ; les seuils de réussite (médiane, 80e centile, taux) sont à fixer par le propriétaire **avant** les tests.

## 4. Critères de comparaison des variantes
| Critère | Accueils (C1-C4) | Formulaire (A, B, C) |
|---|---|---|
| Efficacité | taux d'atteinte d'une fiche produit ; temps jusqu'au premier produit ouvert | taux de réservation réussie ; erreurs |
| Rapidité | temps jusqu'à la première action utile | temps de tâche (médiane, 80e centile) |
| Compréhension | le participant explique « réserver sans payer » et la suite | le participant explique ce qui s'est passé et la suite |
| Effort | taps, défilements | taps, défilements, ouverture/fermeture de la feuille, perte de saisies |
| Accessibilité | parcours clavier, TalkBack | focus, dialogue modal, clavier virtuel, 320 px et zoom |
| Robustesse | — | perte de connexion, rotation d'écran, retour arrière |
| Préférence | préférence déclarée (secondaire) | préférence déclarée (secondaire) |
Règle de décision : aucune pondération n'est fixée ici. Le propriétaire décide, avec les résultats et leurs limites (échantillon réduit = résultats qualitatifs).

## 5. Éthique, données et conformité
Données fictives ; aucune donnée réelle dans les captures ; enregistrement écran/audio seulement avec consentement ; conservation limitée ; conformité à la loi 2024/017 à valider avec un juriste (RAPPORT_C6, partie B). Aucune transaction réelle.

## 6. Restitution
Un rapport TXT unique après les tests : mesures par participant, synthèse des problèmes classés (gravité × fréquence), comparaison des variantes, décisions proposées, limites.
