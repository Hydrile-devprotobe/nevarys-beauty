# Guide de recette et de retour arrière — LOT R2

Public : le propriétaire et les relecteurs. **Rien n'a été déployé.** La recette privée en ligne relève du LOT R3 (T08), non
démarré. Ce guide décrit la recette locale reproductible, avec des données fictives et des finances simulées.

## 1. Obtenir la branche
```bash
git fetch origin refonte/r2-ecosystem-integration
git switch refonte/r2-ecosystem-integration
```

## 2. Recette locale (données fictives, ports liés à 127.0.0.1)
```bash
export DATABASE_URL=postgres://nevarys:<mot de passe local>@localhost:5432/nevarys_r2
PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings uv run python manage.py migrate
PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings uv run python manage.py shell -c "exec(open('scripts/responsive/donnees_audit.py').read())"
PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings uv run python manage.py shell -c "exec(open('scripts/responsive/donnees_v7.py').read())"
PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings uv run python manage.py shell -c "exec(open('scripts/r2/donnees_r2.py').read())"
bash scripts/responsive/serveurs.sh     # :8000 second facteur désactivé, :8001 second facteur EXIGÉ
```
Adresses : BEAUTY `http://beauty.localhost:8000`, espace affilié `…/affilies/`, WORKSHOP `http://workshop.localhost:8000`
(`:8001` pour le parcours avec second facteur obligatoire). Le second facteur désactivé sur `:8000` est une commodité de
**recette locale** ; il ne doit pas être étendu à la production.

## 3. Parcours à rejouer (humain)
| Parcours | Attendu |
|---|---|
| Accueil BEAUTY | scène noir/or ; barre flottante en bas sur mobile |
| Boutique → **Filtres** (bureau) | tiroir de filtres réels ; Échap ferme ; le focus revient au bouton |
| Clic dans la recherche de l'en-tête (ou `/`, `Ctrl+K`) | dialogue de recherche ; Entrée lance `/boutique/?q=` |
| Carte produit → **Aperçu** | aperçu ; « Voir la fiche complète » mène à la vraie fiche |
| Panier (icône) | tiroir du vrai panier ; quantités et code promo réels |
| Fiche → panier → commande | stepper, récapitulatif en FCFA, aucun compte exigé |
| `/affilies/` → candidature → connexion | thème Affiliation ; commissions et retraits **fermés** |
| WORKSHOP (`:8001`) connexion + code TOTP | écrans refusés tant que le code n'est pas validé |
| WORKSHOP `/affilies/` (A06) | présent sur WORKSHOP seulement ; 404 sur BEAUTY |

## 4. Contrôles automatisés
```bash
node scripts/r2/capture.js <dossier>                 # 24 interfaces, bureau + 390 px (WIDTHS=… pour d'autres largeurs)
node scripts/r2/controles.js <sortie.json>           # axe-core, superpositions, CSP
node scripts/r2/contrastes.js <dossier> && python3 -I scripts/r2/contrastes.py <dossier>
N=5 node scripts/r2/perf.js <sortie.json>            # laboratoire (profil mobile ralenti)
```

## 5. Ce qu'un humain doit encore faire (NON RÉALISÉ ici)
Lecteur d'écran réel (NVDA, VoiceOver, TalkBack), appareils réels (iOS, Android), navigateurs hors Chromium, test utilisateur,
validation de fidélité visuelle par le propriétaire, arbitrage des écarts de la grille.

## 6. Retour arrière (sans donnée à restaurer)
- **Par couche** : retirer la classe `nv-r1` des trois gabarits de base (`storefront`, `workshop`, `comptes`) → apparence LOT 08.
- **Par commit** : `git revert <commits R2>` sur la branche R2 ; aucune migration ni dépendance n'est concernée.
- **Branche** : la branche historique `claude/nevarys-cameroun-b2c-fnskkl` (42f1fa8) n'est pas modifiée par R2.
