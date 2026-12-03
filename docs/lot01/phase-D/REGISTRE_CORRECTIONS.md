# LOT 01 — Phase D — Registre des corrections préalables

| Point demandé | Résolution | Preuve |
|---|---|---|
| B09b confirmation hors horaires | écran ajouté (détention bornée, aucune promesse de délai) | maquette B09b, test PP |
| W05 plafond absolu et tentatives de rappel | champs ajoutés (paramètres d'exemple 24 h, 3 tentatives) | maquette W05, moteur |
| S05 numéros configurés ou masqués | écran S05b ; aucun numéro inventé présenté comme réel | maquette S05/S05b |
| Noms accessibles distincts des actions répétées | post-traitement `_accessibilite()` | technique.js (noms) |
| Consultation seule, pied de page, états manquants | S04, S05, états ajoutés | maquettes |
| 111 ancres (80 non résolues, 31 contact) | 398 liens classés un par un : navigation réelle / simulation (`#lien-simule`) / contact indisponible (`#numero-a-configurer`) ; aucun faux lien présenté comme fonctionnel | ANCRES_REGISTRE.csv |
| 12 constats mineurs C2 et contrastes manuels | contrastes : 4 650 éléments mesurés sur rendu réel, 0 sous AA ; mineurs corrigés (noms de navigation, flèches décoratives, alt du logo, cibles, césures) ; reports motivés : m-4 filet décoratif (sans exigence), m-12 plancher 14 px à tester auprès d'utilisateurs | contraste.js, technique.js |
| Sources de génération des maquettes | préservées et reproductibles | sources-generation/ (`python3 build_c.py`) |
| Tests non affaiblis | aucune assertion retirée ; défauts réels corrigés dans le produit (débordements, cibles, barre 134→73 px, zoom 200 %, permission d'attribution manuelle, double comptage d'ajustement) | parcours.js, technique.js |
