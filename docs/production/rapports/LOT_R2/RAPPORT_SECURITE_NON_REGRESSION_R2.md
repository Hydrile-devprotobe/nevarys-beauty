# Rapport sécurité et non-régression R2

Jugement de l'intégrateur (coordinateur unique) : **ce n'est pas un audit humain indépendant**. Aucune revue par un agent distinct n'a été menée sur ce lot
(directive « qualité maximale, consommation minimale » : une revue ciblée n'est requise que pour un diff financier, sécurité ou transactionnel ; le diff R2 n'en contient pas).

## 1. Analyse du diff (base LOT 08 `42f1fa8` → HEAD R2)
- Fichiers modifiés : gabarits (`storefront/base.html`, `storefront/boutique.html`, `workshop/base.html`, `comptes/base.html`, `includes/tete.html`, `affiliation/presentation.html`),
  statiques (`static/css/nevarys-r2.css`, `static/js/r2.js`), tests, scripts `scripts/r2/`, documentation.
- **Aucun fichier Python applicatif modifié** : ni modèle, ni migration, ni vue, ni service, ni route, ni permission, ni ledger, ni montant, ni configuration SQL, ni dépendance, ni secret.
- États financiers fermés préservés : les pages A04, W07, retraits et commissions gardent leurs états « non activé / simulation » ; seule leur mise en forme change. Le bouton « Retirer (non disponible) » est stylé comme désactivé.

## 2. Invariants et cas négatifs vérifiés
| Contrôle | Résultat | Preuve |
|---|---|---|
| Suite Django complète sur PostgreSQL 16 local (stock, paiement, commissions append-only, retraits, rapprochement, concurrence, MFA, CSP, permissions) | voir §3 | journaux de session, `MATRICE_RECETTE_R2.csv` |
| A06 absente de BEAUTY (`/affilies/liste/`, `/affilies/anomalies/`, `/finance/commissions/` → 404 pour un affilié connecté) | PASS | `core/tests/test_r2.py::IsolationEtSecondFacteur` |
| Écrans WORKSHOP (`/`, `/affilies/`, `/finance/`, `/securite/`, `/catalogue/`) refusés (302 vers `/comptes/`) tant que le code TOTP n'est pas validé ; accordés ensuite | PASS | idem |
| Host inconnu → 400 ; IP nue → 404 | PASS | `curl` local (session) |
| Aucun script inline, aucune ressource externe, aucune violation CSP sur 22 pages × 2 largeurs | PASS | `scripts/r2/controles.js` |
| Test CSP historique (aucun `style=` ni gestionnaire inline dans tout gabarit) | PASS | `core/tests/test_csp_gabarits.py` |
| Aucun stockage navigateur ni cookie JavaScript | PASS (la première version stockait les recherches récentes : retirée après échec du test existant) | `storefront/tests/test_cookies_traceurs.py` |
| Couche CSS bornée à `.nv-r1`/`.nv-*` ; pas d'import ni d'URL externe ; `!important` réservé au mouvement réduit | PASS | `test_r2.py::CoucheCssBornee` |
| JavaScript sans `innerHTML`, `eval`, `new Function`, `document.write`, `XMLHttpRequest`, sans URL absolue ni style en ligne | PASS | idem |
| Superpositions : focus initial, Échap, focus restitué, arrière-plan inerte ; repli sans JS (page boutique, fiche, panier, tiroir `:target`) | PASS | `controles.js` |

## 3. Résultats d'exécution
- Suite complète locale (PostgreSQL 16) : voir `RAPPORT_FINAL_LOT_R2_NEVARYS.txt` §Résultats (nombre exact de tests et SHA). Un premier essai sur une base de test mal nommée a échoué (la garde de retour arrière du ledger refuse les bases hors `test_*`) : **erreur d'environnement, pas de régression**, corrigée en renommant la base.
- CI de branche : run et jobs dans le rapport final (SHA exact).
- Scanners (outils isolés du LOT 06, hors dépôt) : `pip-audit` 0 vulnérabilité Python ; `bandit` 0 niveau élevé, 5 moyens hors périmètre R2 (B310, B108, B703/B308 déjà justifiés au LOT 06 ; **B104 `core/reseau.py:24` apparu depuis le LOT 07, hors diff R2, à revoir**) ; `detect-secrets` : 1 détection initiale = mot de passe de test public dans un test R2, supprimée (constante partagée `MOT_DE_PASSE`).
- API/mobile : aucun fichier mobile ni API modifié ; jobs CI mobile (typecheck + tests unitaires) rejoués sur le SHA de branche (voir rapport final).

## 4. Points de vigilance
- B09 clone le formulaire d'ajout au panier de la carte (jeton CSRF inclus, même origine) ; la validation reste serveur (`panier_ajouter`), prix recalculés côté serveur.
- B10 charge `/panier/` en `fetch` même origine, isole les éléments du panier via `DOMParser` (aucun script importé, identifiants préfixés) ; en cas d'échec : navigation vers `/panier/`.
- Mode de recette sans second facteur (commit `42f1fa8`) : **non étendu à la production** ; le mode obligatoire est testé (`test_r2.py`, tests `accounts`) et le serveur d'audit `:8001` l'exige.
- Non fait : audit humain indépendant ; test d'intrusion ; test sur hôte déployé (R3).
