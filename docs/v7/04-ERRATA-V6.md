# Errata de l'inventaire V6

L'inventaire V6 (`docs/interface-audit/inventaire.csv`) est conservé tel quel (historique). La vérification du code en V7 a révélé trois lignes classées « complète » à tort. Les statuts du registre V7 (`inventaire-344.csv`) font foi.

| Ligne V6 | Constat V6 | Constat V7 (code réel) | Éléments V7 touchés |
|---|---|---|---|
| B-028 « Connexion perdue (bandeau réseau), chargement » | « complète », preuve : captures responsive 19 et 21 | Le bandeau `.bandeau-reseau` et le squelette n'existent que dans `design/prototype/js/beauty.js` (prototype HTML). Aucun gabarit Django ni `static/js/beauty.js` ne les produit. Les captures V5/V6 montraient le prototype | B122 (absent), T013 (absent), T014 (partiel) |
| T-002 « Confirmations (dialog natif) » | « complète » | Les styles `dialog` existent dans `nevarys.css`, mais aucun gabarit n'utilise `<dialog>` ; les actions sensibles n'ont pas de confirmation intermédiaire | T007, T011, T012 (absents) |
| T-004 « Squelettes de chargement » | « complète » | Classe `.squelette` définie, jamais utilisée dans les gabarits | T013 (absent) |

Impact : le bilan V6 (« 82 complètes sur 98 ») était surévalué de 3 lignes ; il devient 79 complètes. Le bilan V7 (112 complets testés sur 344) en tient compte.

Cause : la preuve s'appuyait sur des captures du prototype `design/` mélangées aux captures de l'application. Mesure corrective : en V7, chaque « complet testé » doit s'appuyer sur un rendu de l'application Django ou de l'application mobile, jamais du prototype.
