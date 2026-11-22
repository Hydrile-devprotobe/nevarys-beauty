# NÉVARYS

Boutique **NÉVARYS BEAUTY** (web + app iOS/Android) et portail interne **NÉVARYS WORKSHOP**. Lancement B2C au Cameroun : prix en FCFA (XAF), livraison par zone, paiement MTN MoMo et Orange Money.

| Dossier | Contenu | État |
|---|---|---|
| [`CADRAGE-NEVARYS.md`](CADRAGE-NEVARYS.md), [`LIRE-MOI-FABLE.md`](LIRE-MOI-FABLE.md) | Cadrage du lancement et dossier de conception | Référence |
| [`identite/`](identite/) | Logo d’origine, planches, signatures SVG (BEAUTY, WORKSHOP, monogramme) | Fourni + déclinaisons du lot 0 |
| [`design/`](design/) | Lot 0 : [spécification](design/SPEC-CONCEPTION.md), [prototype cliquable](design/prototype/), [captures](design/captures/) | Livré |
| [`mobile/`](mobile/) | Client Expo (démo avec catalogue fictif et paiement simulé) | Existant, branchement API au lot 6 |
| Socle Django (storefront, workshop, API) | — | Lots 1 à 3 |

Ouvrir le prototype :

```bash
python3 -m http.server 8000 --directory design/prototype
```

Puis `http://localhost:8000/#/` (BEAUTY), `#/ws` (WORKSHOP) et `#/plan` (plan de navigation). Toutes les données sont fictives.
