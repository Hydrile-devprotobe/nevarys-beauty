# Rapport performance et accessibilité R2

Environnement : Chromium (Playwright) sous Linux, Django local DEBUG=False + WhiteNoise, PostgreSQL 16 local, données fictives.
**Mesures de LABORATOIRE ; aucune mesure de terrain** (relève du R3). Les mesures de la V1 et du démonstrateur R1 ne sont pas reprises.

## 1. Budget d'octets (T07) — fichiers réellement chargés

| Fichier ajouté | Brut | gzip -9 |
|---|---|---|
| static/css/nevarys-r2.css | 34043 o | 7937 o |
| static/js/r2.js | 11488 o | 4187 o |
| **Total ajouté** | 45531 o | **12124 o (11.8 Kio)** |

Budget 35 Kio gzip : **respecté** (test automatique `core/tests/test_r2.py`, `test_budget_octets_ajoutes`). Aucune dépendance JS distante,
aucune police ajoutée, aucun média 3D. +2 requêtes sur BEAUTY (CSS, JS), +1 sur WORKSHOP et comptes (CSS).

## 2. Profil de laboratoire réseau lent

390×844 mobile, ≈50 Ko/s, latence 400 ms, CPU ×4, cache désactivé, 5 répétitions par page ; LCP, CLS, FCP par PerformanceObserver.
Référence « LOT 08 » = commit 42f1fa8 servi dans les mêmes conditions (mêmes données et médias).
**Le serveur local sert les statiques sans compression** : les octets sont bruts ; en recette réelle Caddy compresse. Surcoût R2 attendu avec
compression ≈ 11.8 Kio, soit ≈ 0.24 s à ce débit (ESTIMATION, non mesurée).

| Page | LOT 08 LCP méd (ms) | R2 LCP méd (ms) | R2 LCP max | R2 CLS max | LOT 08 Ko | R2 Ko | R2 FCP méd |
|---|---|---|---|---|---|---|---|
| B01 | 6220 | 7168 | 7208 | 0 | 604 | 651 | 7168 |
| B02 | 8496 | 9456 | 9500 | 0 | 558 | 605 | 6640 |
| B03 | 4848 | 5780 | 5812 | 0 | 367 | 414 | 5760 |
| A01 | 4248 | 5224 | 5260 | 0 | 214 | 260 | 5224 |
| W01 | 5180 | 5836 | 5896 | 0 | 199 | 233 | 4716 |
| W02 | 5600 | 5164 | 5212 | 0 | 199 | 259 | 5164 |

Dispersion : écart max − médiane ≤ 0,2 s sur chaque page. **Objectifs terrain p75 (LCP ≤ 2,5 s, INP ≤ 200 ms, CLS ≤ 0,1) : NON DÉMONTRÉS en terrain.**
Le profil est très sévère (le LOT 08 dépasse lui-même 2,5 s partout). CLS = 0 sur toutes les pages mesurées, R2 comme LOT 08. Le surcoût R2 mesuré
(≈ +0,5 à +1,0 s à ce débit, statiques non compressés) est un **écart à arbitrer** ; W02 est plus rapide qu'en LOT 08 (non expliqué).

**Défaut trouvé et corrigé pendant la mesure** : une première version portait `overflow: hidden` sur `.carte-produit` → CLS = 1,0 sur la boutique
(systématique) contre 0 au LOT 08. Bissection (sections CSS puis règle par règle), règle retirée → CLS = 0 en 5/5 essais. Mécanisme exact dans Chromium NON élucidé.

## 3. Interactions (proxy laboratoire de l'INP, CPU ×4, bureau)

| Superposition | Durée d'événement max (ms) | Ouverture médiane (ms) |
|---|---|---|
| B07 | 344 | 526 |
| B09 | 312 | 441 |
| B10 | 296 | 514 |

B10 inclut le chargement local du panier. Proxy = PerformanceEventTiming du clic : ce n'est pas l'INP de terrain.

## 4. Accessibilité automatique (axe-core 4.10.3, WCAG 2.0/2.1/2.2 A et AA)

48 analyses (22 pages × 1440 et 390 px, plus B07/B08/B09/B10 ouverts) : **0 violation**. Contrôle de sensibilité : une image sans
alternative injectée est bien détectée. axe ne certifie pas la conformité et laisse ‘incomplet’ le contraste sur fonds dégradés (voir §5).

## 5. Contrastes sur couleurs rendues

Méthode : texte rendu transparent, page capturée, couleur calculée du texte (alpha et opacité composés) comparée aux pixels de fond (5e centile).
42 captures (21 pages × 2 largeurs, pleine page), **5180 zones de texte**, seuils 4,5:1 (3:1 grand texte), **6 zones signalées**, toutes examinées :
4 pastilles `.compteur` du menu latéral (calculé #230D30 sur #E6C477 ≈ 10:1 ; mesure faussée par l'élément collant en capture pleine page),
1 libellé de case à 390 px (calculé #FAF4FA sur #252033 ≈ 14:1) et les initiales « AN » (≈ 10:1). **0 défaut de contraste confirmé.**
Hover/focus/désactivé : mesurés en partie seulement (focus = anneau #A5CCFF 3 px ; désactivé = bordure pointillée, texte #C2BBC5). Contrastes non textuels
(bordures, icônes) non mesurés de façon exhaustive : NON FAIT.

## 6. Clavier, focus, cibles, reflow

Parcours Tab (70 arrêts max) sur B02, B03, B04, A02, W02, W03 à 1440 et 390 px : **0 focus masqué ou hors écran, 0 focus sans indicateur**
(`scroll-padding` ajouté pour l'en-tête collant et la barre flottante, critère 2.4.11). Superpositions : focus initial à l'intérieur, Échap ferme,
focus rendu au déclencheur, arrière-plan inerte — 4/4.
Cibles : 0 cible < 24 px (2.5.8). Cibles < 44 px (objectif projet) : mobile 0 ; bureau B02 1/198, B03 1/55, B04 3/34, A02 1/34, W02 7/88, W03 11/117
(liens compacts d'en-tête et de tableaux) — **exception documentée, à arbitrer**.
Reflow : zoom 200 % (720 px, ratio 2) et 400 % (320 px, ratio 4) sur 6 pages : 0 débordement horizontal.
Débordement du document aux 6 largeurs (320, 390, 768, 1024, 1440, 1920) × 24 interfaces : **0** ; erreurs de console : **0**.
Mouvement réduit : toute animation R2 est coupée par `prefers-reduced-motion` et `data-animations="reduites"`. Sans JS : tiroir de filtres par `:target`,
fiche et panier en pages. Le zoom natif n'est pas bloqué.

## 7. NON RÉALISÉ (jamais présenté comme PASS)

- Lecteur d'écran réel (NVDA, VoiceOver, TalkBack) ; appareils iOS/Android réels ; Firefox et Safari ; test utilisateur et objectif « réservation en moins d'une minute » ;
  mesures de terrain (p75) ; hover/focus/désactivé exhaustifs ; contrastes non textuels exhaustifs.
- Protocole de recette humaine : `GUIDE_RECETTE_ET_ROLLBACK_R2.md` §3 et §5. Report au R3 : arbitrage du propriétaire requis.

## 8. Mise à jour du raffinement visuel

Mesures refaites le 2026-12-16 sur le code du raffinement, **même hôte, même session** que la référence LOT 08 ci-dessus.
- **Effets** : inclinaison au pointeur du visuel d'ouverture et du poster produit (variables CSS posées via CSSOM, aucun attribut `style`), apparition des sections sous le premier écran (jamais le premier écran/LCP), halos et cristal décoratifs. Désactivés si mouvement réduit (système ou préférence WORKSHOP), économie de données ou pointeur grossier : vérifié (0 élément d'effet en mouvement réduit, 0 section visible laissée masquée, 0 violation CSP).
- **Effets retirés après mesure** : `mix-blend-mode`, `filter: blur/drop-shadow`, `will-change` permanent, apparition des cartes produit (couches de composition inutiles).
- **Interactions (proxy INP, CPU ×4)** : l'hôte est plus lent qu'à la première mesure (168–176 ms). Même session : code 7b3d47d = B07 408 ms, B09 296 ms, B10 256 ms ; code raffiné = B07 296 ms, B09 312 ms, B10 288 ms. Valeurs > 200 ms sur cet hôte **avec ou sans le raffinement** : INP ≤ 200 ms **non démontré** ; mesure de terrain requise (R3).
- **CLS** : 0 sur les 6 pages, 5 essais chacune.
- **Cibles** : WORKSHOP au bureau : 0 cible < 44 px ; restent 6 liens d'en-tête/pied BEAUTY < 44 px (B02 1, B03 1, B04 3, A02 1), tous ≥ 24 px : exception documentée.
- **Défauts trouvés et corrigés** : débordement de 3 px au zoom 200 % de la fiche (halo décoratif) ; surtitre B01 à 2,54:1 sur le visuel (fond opaque) ; galerie de fiche devenue non collante (`position: relative` retiré).
