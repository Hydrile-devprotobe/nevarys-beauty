# Phase E — Spécification : intégration UI, performance, tests

## 1. Réutilisation
Jetons et composants : `docs/lot01/phase-C/design-system/{tokens.css,composants.css}` et `docs/lot01/phase-D/prototype/{ui.js,proto.css}` (patrons dialogue/feuille, résumé d'erreurs, annonces) → à porter vers `static/css/` et `static/js/` (fichiers externes, CSP). Palette Imperial Nocturne (#120A18, #230D30, #E6C477, #FAF4FA, #E500A4, #C4008C) ; Playfair Display / Manrope (polices locales existantes dans `static/fonts`). Logo : `static/img/` = référence PROVISOIRE ; divergences `identite/` (or #E8B74E, ivoire #FFF8EC) à inventorier : inventaire seulement, aucun changement définitif ni fichier officiel modifié.
Gabarits : `storefront/templates/storefront/` (base.html, produit.html + nouveau `reservation/…`), `templates/includes/` pour composants partagés (champ, résumé d'erreurs, état vide, bandeau). Formulaires Django (`forms.Form`) avec les cinq champs + variante + quantité ; les messages d'erreur du serveur sont les seuls messages (le JS n'en invente pas).

## 2. Comportement sans JS et dégradation
Formulaire A (intégré) = formulaire HTML POST complet, fonctionnel sans JS. B (feuille) = le MÊME formulaire dans un `<dialog>` ou une page `/reserver/` : sans JS, le bouton persistant est un lien vers l'écran dédié (C). C = page dédiée. Donc B et C partagent une URL de repli ; `?form=` n'est qu'une préférence d'affichage. Retour navigateur : la feuille est liée à l'historique (`#reserver` ou URL) pour que « Retour » la ferme (constat D2-B1). Réponse perdue : renvoi du formulaire avec la clé d'idempotence (sans JS aussi).

## 3. Accessibilité (WCAG 2.2 AA) — exigences vérifiables
Focus visible non masqué par la barre fixe (`scroll-padding-bottom`) ; ordre de tabulation logique ; lien d'évitement conservant la route ; focus restitué après fermeture ; résumé d'erreurs focalisé avec liens vers les champs, `aria-invalid`, préfixe « Erreur : » ; noms accessibles contenant le libellé visible (2.5.3) ; états vides explicites ; cibles ≥ 44 px (48 px actions principales) ; contraste ≥ 4,5:1 (texte), 3:1 (composants) ; pas de couleur seule ; `prefers-reduced-motion` ; zoom 200 % sans perte ; espacement du texte WCAG ; messages dynamiques via une région live unique. Tests à effectuer ultérieurement (NON faits) : TalkBack, NVDA, VoiceOver, Firefox, Safari, clavier virtuel Android/iOS, zoom navigateur réel.

## 4. Largeurs
10 largeurs de 320 à 1920 px (320, 360, 390, 430, 768, 820, 1024, 1280, 1440, 1920) ; points de rupture 768/1024 PROVISOIRES, à vérifier sur le contenu réel (vraies images, textes longs, FCFA à 6–7 chiffres).

## 5. Performance — plan de mesure
Laboratoire (Lighthouse/Playwright, profil réseau lent + CPU ×4) : LCP, CLS, TBT, poids avec vraies images, nombre de requêtes ; SERVEUR : latence p50/p95 de `reserver`, nombre de requêtes SQL (`assertNumQueries`), plans d'exécution des index d'expiration, temps de verrou ; charge (Locust ou `scripts/charge.py` existant) : pics de réservations sur un même produit (stock unique), rafale de rejeux d'une clé, expiration massive ; terrain : INP/LCP réels via collecte consentie seulement (après décision de mesure RUM, hors périmètre). Les mesures du prototype (LCP ≈ 0,9–1,1 s en Fast 3G simulé, CLS ≤ 0,007) ne se transposent PAS à Django.

## 6. Pyramide de tests (à écrire aux lots 02–07 ; rien n'est exécuté ici)
- Unitaires : calcul d'échéance (calendrier), base nette de commission, arrondis, machine à états (toutes transitions interdites testées), hachage/expiration des jetons.
- Intégration PostgreSQL RÉELLE (comme la CI actuelle PG17, pas SQLite) : contraintes (`CheckConstraint`, `UniqueConstraint`), triggers append-only, rôles à droits restreints, `SELECT … FOR UPDATE SKIP LOCKED`.
- Concurrence : N threads/processus réservant le dernier exemplaire (un seul succès) ; double clic ; rejeu de clé ; confirmation simultanée par deux agents ; expiration vs confirmation ; double approbation concurrente ; deux retraits simultanés sur le même solde ; webhook rejoué et en désordre.
- Transactions : rollback complet en cas d'échec au milieu (stock, livre).
- Permissions objet : affilié A ne lit pas l'affilié B ; affilié ne lit aucune donnée client ; agent sans `approuver` ; rôles sans MFA refusés ; accès au suivi avec jeton expiré/révoqué/modifié.
- Sécurité : jeton jamais en clair en base ni en journal ; quatre derniers chiffres refusés ; CSRF ; en-têtes ; CSP (test de garde gabarits) ; fuite de référent ; énumération (réponses identiques, temps comparables).
- E2E (Playwright, repris de `docs/lot01/phase-D/tests`) : PP1–PP9 sur serveur réel avec base de test.
- Régression V7 : suites existantes intactes (CI actuelle), `makemigrations --check`, parcours d'achat classique, mobile (`core/api_*`).
- Rapprochement et échecs réseau : prestataire simulé (`payments/fournisseurs/simule.py` comme patron) : succès, échec, inconnu, doublon, retard, montant différent.
- Tests humains : protocole `docs/lot01/phase-D/PROTOCOLE_TESTS_HUMAINS.md` ; validation humaine EN ATTENTE ; planifiée avant choix définitif des variantes et avant mise en production.
