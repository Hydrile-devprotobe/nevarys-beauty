# R10 — Performance réseau lent et présentation de montants simulés (NÉVARYS BEAUTY)

Date de la recherche : 2026-12-09. Recherche documentaire uniquement, aucun code modifié.
Seuil de 10 documents lus : **ATTEINT** (18 pages effectivement lues via WebFetch ; 1 recherche WebSearch ; 6 hôtes inaccessibles, listés en section 3).

Précaution : WebFetch renvoie un résumé produit par un petit modèle, pas le texte brut. Les « passages lus » ci-dessous sont donc ce que ce résumé a restitué. Les affirmations marquées [CALCUL] ou [HYPOTHÈSE] sont les miennes et ne viennent d'aucun document.

---

## 1. Fiches des documents lus

### D1 — Largest Contentful Paint (LCP)
- URL : https://web.dev/articles/lcp
- Auteurs : Philip Walton, Barry Pollard (web.dev, Google). Publié 2019-08-08, mis à jour 2025-09-04.
- Lu : définition, seuils (bon ≤ 2,5 s ; médiocre > 4,0 s), 75e centile segmenté mobile/desktop, éléments éligibles (img, SVG inline, background-image url(), poster vidéo, blocs de texte) et exclusions.
- Limites : ne détaille pas les causes ; portée mondiale, rien sur l'Afrique.
- Application : l'objectif ≤ 2,5 s est évalué au p75, pas sur une mesure unique. Un bloc de texte peut être l'élément LCP, donc les polices pèsent directement sur le LCP.

### D2 — Optimize LCP
- URL : https://web.dev/articles/optimize-lcp
- Auteurs : Philip Walton, Barry Pollard. Publié 2020-04-30, mis à jour 2025-03-31.
- Lu : les 4 sous-parties du LCP (TTFB ~40 %, délai de chargement < 10 %, durée de chargement ~40 %, délai de rendu < 10 %) et les leviers associés (ressource découvrable dans le HTML, `fetchpriority="high"` sur 1 ou 2 images, ne jamais lazy-loader l'image LCP, CSS bloquant réduit ou inline, SSR, CDN, cache, redirections minimales).
- Limites : les pourcentages sont indicatifs, les auteurs déconseillent d'en faire des cibles absolues.
- Application : permet de décomposer les 4,2 s mesurés en 4 sous-parties avant d'agir (voir section 5, protocole).

### D3 — Optimize WebFont loading
- URL : https://web.dev/articles/optimize-webfont-loading
- Auteur : Ilya Grigorik (web.dev). Date non fournie dans le contenu lu (article ancien).
- Lu : preload (requête précoce, « aucune garantie »), périodes block/swap/failure de font-display, `unicode-range`, WOFF2 en premier dans `src`, cache longue durée + ETag, éviter localStorage/IndexedDB pour les polices.
- Limites : date inconnue ; ne couvre pas `size-adjust` ; aucun chiffre de taille. Avertit que `unicode-range` peut retarder le rendu du texte.
- Application : Manrope et Playfair Display en WOFF2 locaux, `Cache-Control` long sur URL versionnée.

### D4 — MDN `font-display`
- URL : https://developer.mozilla.org/en-US/docs/Web/CSS/@font-face/font-display
- Organisme : MDN Web Docs. Dernière modification affichée : 2026-09-10.
- Lu : tableau des valeurs (auto, block, swap, fallback, optional) avec périodes de blocage et d'échange ; statut Baseline « largement disponible » depuis janvier 2020. Les 29 000 derniers caractères de la page n'ont pas été lus.
- Limites : aucune recommandation d'usage, seulement un exemple avec `fallback`.
- Application : référence de comportement. Le choix de la valeur s'appuie sur D17 et D8.

### D5 — MDN `rel="preload"`
- URL : https://developer.mozilla.org/en-US/docs/Web/HTML/Attributes/rel/preload
- Organisme : MDN Web Docs. Dernière modification : 2026-05-20.
- Lu : syntaxe `as="font" type="font/woff2" crossorigin` ; `crossorigin` obligatoire même en same-origin (sinon la précharge n'est pas réutilisée) ; ne pas précharger plusieurs formats ; ne pas sur-précharger.
- Limites : pas de chiffres de gain.
- Application : erreur fréquente à vérifier dans le gabarit Django : un preload de police sans `crossorigin` double le téléchargement.

### D6 — Web Vitals
- URL : https://web.dev/articles/vitals
- Auteur : Philip Walton. Publié 2020-05-04, mis à jour 2024-10-31.
- Lu : seuils LCP ≤ 2,5 s, INP ≤ 200 ms, CLS ≤ 0,1 ; règle du 75e centile ; distinction mesure terrain (CrUX, RUM) / laboratoire ; Lighthouse ne mesure pas INP (utilise TBT).
- Limites : renvoie à des outils sans paramétrage.
- Application : cadre pour la section 6 (conditions de mesure).

### D7 — Lab and field data differences
- URL : https://web.dev/articles/lab-and-field-data-differences
- Auteur : Philip Walton. Date non fournie dans le contenu lu.
- Lu : un labo = un appareil, un réseau, un lieu ; cache froid en labo contre cache chaud en terrain ; bfcache absent du labo ; l'élément LCP peut différer ; « prioriser le terrain, utiliser le labo pour déboguer » ; le labo peut révéler les problèmes des utilisateurs lents absents du terrain (le terrain ne compte que ceux qui arrivent à charger).
- Limites : date inconnue ; aucun chiffre.
- Application : justifie qu'un profil volontairement sévère (400 kbit/s) reste utile même s'il est plus pessimiste que le p75 terrain.

### D8 — Web Almanac 2024, chapitre Polices
- URL : https://almanac.httparchive.org/en/2024/fonts
- Auteurs : Bram Stein, Charles Berret. Publié 2024-11-11, mis à jour 2025-01-02.
- Lu : taille médiane d'un fichier de police ≈ 39 Ko (WOFF2 : 39 Ko desktop, 37 Ko mobile) ; WOFF2 sur 78-81 % des sites ; `font-display: swap` sur ~45 % des pages, `block` ~23 %, `optional` ≤ 1 % ; preload de polices sur 11 % des pages ; 70 % des sites auto-hébergent au moins une police. Les 15 000 derniers caractères n'ont pas été lus.
- Limites : le chapitre ne mesure pas le sous-ensemblage ; il ne donne pas de nombre moyen de polices par page ; mesure mondiale.
- Application : repère de comparaison. Une police WOFF2 non sous-ensemblée de Manrope ou Playfair peut dépasser largement la médiane [HYPOTHÈSE, à mesurer sur les fichiers réels].

### D9 — MDN HTTP Caching
- URL : https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching
- Organisme : MDN. Dernière modification : 2026-08-14.
- Lu : URL versionnées (hash dans le nom), `public, max-age=31536000, immutable`, alternative 1 mois si doute, `ETag`/`Last-Modified` pour 304, `no-cache` (revalidation) pour le HTML, `no-store` à éviter (perd le bfcache).
- Limites : `stale-while-revalidate` non couvert par ce document.
- Application : sous Django, activer un stockage de statiques à noms hachés (ManifestStaticFilesStorage ou WhiteNoise) est le moyen usuel [connaissance générale, pas dans le document].

### D10 — MDN Compression in HTTP
- URL : https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Compression
- Organisme : MDN. Dernière modification : 2026-12-03.
- Lu : seuls gzip et Brotli sont pertinents ; compresser tout sauf les formats déjà compressés ; `Vary: Accept-Encoding` obligatoire ; compression pouvant réduire certains documents jusqu'à 70 %.
- Limites : ne mentionne pas WOFF2 (déduction : ne pas recompresser, à vérifier) ; aucun niveau de compression recommandé.
- Application : vérifier que HTML, CSS et JS sortent en `br` ou `gzip`. Vérifier aussi que le serveur ne recompresse pas WOFF2 et images pour rien.

### D11 — WCAG 2.2 technique H43 (id/headers)
- URL : https://www.w3.org/WAI/WCAG22/Techniques/html/H43
- Organisme : W3C WAI. Date non fournie dans le contenu lu.
- Lu : usage de `id` sur les `th` et `headers` sur les `td` pour relations complexes ; pour les cas simples, H63 (`scope`) ; H39 (`caption`) ; critère 1.3.1.
- Limites : technique, aucun conseil mobile.
- Application : historique de soldes simple = `th scope`, pas besoin de `headers`.

### D12 — W3C WAI Tables Tutorial
- URL : https://www.w3.org/WAI/tutorials/tables/
- Organisme : W3C WAI. Date non fournie dans le contenu lu.
- Lu : `th`/`td`, `scope`, `caption`, tables irrégulières, rendus alternatifs possibles (listes).
- Limites : aucune consigne explicite sur les tables responsives.
- Application : le balisage doit rester une vraie `table` même si le CSS la réorganise (attention : `display:block` sur table/tr/td peut retirer la sémantique selon les lecteurs d'écran [HYPOTHÈSE, non lue dans les documents ; à tester]).

### D13 — GOV.UK Design System, Table
- URL : https://design-system.service.gov.uk/components/table/
- Organisme : GOV.UK (GDS). Date non fournie dans le contenu lu.
- Lu : alignement à droite des colonnes numériques (`govuk-table__cell--numeric`), `caption` utilisée comme titre, scinder les gros jeux de données, classe de texte réduit sur petit écran (Frontend ≥ 5.2).
- Limites : pas de règle formelle sur la monnaie ; exemples en £ avec 2 décimales (non transposable à XAF) ; pas de guide de défilement horizontal.
- Application : colonne « Montant » alignée à droite, `caption` explicite.

### D14 — Web Almanac 2024, chapitre Performance
- URL : https://almanac.httparchive.org/en/2024/performance
- Auteurs : Jevgenija Zigisova, Ines Akrap (relecture Rick Viscomi, Sia Karamalegos ; analyse Kevin Farrugia, Estela Franco). Publié 2024-11-11, mis à jour 2025-02-04.
- Lu : LCP bon sur 59 % des sites mobiles ; TTFB bon sur 42 % ; médianes p75 des sous-parties LCP (CrUX, juillet 2024) : TTFB 600 ms (bon) à 2 270 ms (mauvais), délai de chargement 350 à 1 290 ms ; 35 % des pages mobiles ont un élément LCP non découvrable statiquement ; 15 % utilisent `fetchpriority=high` ; 16 % lazy-loadent l'image LCP.
- Limites : aucune ventilation Afrique. Incohérence interne signalée par le document lui-même (desktop 72 % ou 74 % ; TTFB 41 % ou 39 % en 2021).
- Application : le TTFB est la plus grosse sous-partie même sur le web mondial ; sur 3G avec 400 ms de latence, il sera encore plus dominant.

### D15 — MDN `Intl.NumberFormat`
- URL : https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/NumberFormat
- Organisme : MDN. Date non fournie.
- Lu : exemples EUR et JPY (JPY sans unité mineure, sortie sans décimales).
- Limites : ne cite ni XAF ni fr-CM ni U+202F.
- Application : comportement par analogie avec JPY ; la valeur XAF doit être vérifiée dans l'environnement réel.

### D16 — MDN `Intl.NumberFormat()` constructeur
- URL : https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/NumberFormat/NumberFormat
- Organisme : MDN. Date non fournie.
- Lu : `currencyDisplay` (symbol par défaut, narrowSymbol, code, name) ; décimales par défaut = unité mineure ISO 4217, ou 2 si l'information manque ; `currency` obligatoire avec `style:"currency"`.
- Limites : ne cite pas XAF.
- Application : pour XAF, l'ISO 4217 donne 0 décimale (connaissance générale, non lue ici) ; formater sans décimale est donc cohérent, mais il faut un test.

### D17 — Font best practices
- URL : https://web.dev/articles/font-best-practices
- Auteurs : Katie Hempenius, Barry Pollard. Date non fournie dans le contenu lu.
- Lu : auto-hébergement (à mesurer), preload avec parcimonie (ignore `unicode-range`, concurrence la bande passante), inliner les `@font-face` dans le `<head>`, sous-ensemblage (subfont, glyphanger, licence à vérifier), `optional` favorise la performance, `swap` peut décaler la mise en page, `size-adjust` pour réduire le CLS, variable vs statique (une variable peut être plus lourde si peu de styles), « la police la plus rapide est celle qu'on ne demande pas ».
- Limites : pas de chiffres, pas de contexte réseau lent.
- Application : document le plus actionnable pour les polices ; voir section 5.

### D18 — Defer non-critical CSS
- URL : https://web.dev/articles/defer-non-critical-css
- Auteur : Demián Renzulli. Date non fournie dans le contenu lu.
- Lu : inliner le CSS critique, charger le reste via `rel="preload" as="style" onload`, repli `<noscript>`, technique « avancée » pouvant causer des bugs ; gain de l'exemple : FCP 1 s à 0,8 s.
- Limites : pas de seuil de taille (pas de règle des 14 Ko dans ce document) ; exemple de petite taille ; recommande `loadCSS` en production à cause de la CSP.
- Application : le site a un « CSS propre » ; à mesurer d'abord sa taille compressée avant de décider d'un CSS critique (gain probablement faible si le CSS est petit [HYPOTHÈSE]).

### D19 — WCAG 2.2 Understanding 1.4.10 Reflow
- URL : https://www.w3.org/WAI/WCAG22/Understanding/reflow.html
- Organisme : W3C WAI. Date non fournie dans le contenu lu.
- Lu : 320 px CSS de large ; exception pour les tableaux de données (défilement admis) ; conserver un conteneur défilant propre à la table, ne pas provoquer de défilement horizontal de la page, les contrôles associés (titres, pagination) doivent rester reflowables.
- Limites : le LOT 04 a déjà couvert WCAG 2.2 pour l'UX affiliés ; ici lu uniquement pour les tableaux de montants.
- Application : voir section 8.

### D20 — DataReportal, Digital 2024 Cameroun
- URL : https://datareportal.com/reports/digital-2024-cameroon
- Organisme : DataReportal (Kepios), s'appuie sur Ookla pour la vitesse. Publié 2024-02-23.
- Lu : 12,73 M d'internautes (43,9 %), 25,40 M de connexions mobiles (87,5 % de la population), vitesse médiane mobile 13,88 Mbit/s (début 2024, Ookla ; le résumé ne précise pas si c'est le débit descendant).
- Limites : médiane nationale, qui masque la dispersion ; pas de part 3G/4G ; l'agrégat est biaisé vers les zones couvertes et les utilisateurs de tests de vitesse [HYPOTHÈSE].
- Application : voir contradiction C1 en section 7.

Total : **20 documents lus** (D1 à D20).

---

## 2. Documents vus uniquement en extrait de recherche (NON comptés comme lus)

- Opensignal, « The state of mobile network experience in Africa » (2024-11-11), https://insights.opensignal.com/2024/11/11/the-state-of-mobile-network-experience-in-africa : seul le snippet du moteur de recherche a été vu. Il indique que le Cameroun figure parmi les marchés où la « Consistent Quality » est inférieure à 10 %. D'après le même résultat de recherche, le Cameroun est dans le palier le plus bas (< 20 %) du Global Network Excellence Index 2025 et fait partie des 4 marchés africains où les utilisateurs passent le plus de temps sans signal (3,3 à 4,9 %). Ce sont des affirmations rapportées par le moteur, non vérifiées sur la page.
- Étude Zenodo sur la connectivité au Cameroun (https://zenodo.org/records/7490627) : titre seul vu.

## 3. Hôtes refusés ou inaccessibles (aucun contournement tenté)

| Hôte | Cible visée | Résultat | Alternative utilisée |
|---|---|---|---|
| developer.chrome.com | profils de throttling DevTools, throttling Lighthouse | résolution DNS refusée (hôte hors liste autorisée de la session) | aucune équivalente lue ; valeurs Lighthouse non vérifiées (voir section 6) |
| cldr.unicode.org | motifs nombres/devises CLDR | idem | MDN Intl (D15, D16) |
| www.unicode.org | UTS #35 (nombres) | idem | MDN Intl |
| insights.opensignal.com | rapport Afrique | idem | snippet de recherche uniquement |
| zenodo.org | étude Cameroun | idem | aucune |
| gsma.com | Mobile Economy Afrique subsaharienne | HTTP 403 | DataReportal (D20) ; GSMA, ITU et Ookla non lus |

Pour les relire : developer.chrome.com, cldr.unicode.org, www.unicode.org, insights.opensignal.com et zenodo.org devraient être ajoutés aux domaines autorisés de la session.

**Lacunes assumées** : aucun document lu de GSMA Intelligence, ITU, Ookla (direct) ni CLDR. Aucune donnée lue ne donne la répartition 3G/4G au Cameroun.

---

## 4. Ce que les chiffres du LOT 04 impliquent (calculs personnels)

- [CALCUL] 217 Ko ≈ 1,74 Mbit. À 400 kbit/s, le transfert seul de la totalité de la page prend ≈ 4,3 s, soit à peu près le LCP mesuré (4,2 s). Le LCP n'attend pas tous les octets, mais cela montre que sur ce profil la bande passante est un goulot majeur et que chaque Ko critique coûte ≈ 20 ms.
- [CALCUL] Latence 400 ms : DNS + TCP + TLS 1.2 ≈ 3 à 4 aller-retours avant le premier octet utile, soit ≈ 1,2 à 1,6 s. Avec TLS 1.3 et un domaine déjà connu, c'est moins. Chaque ressource découverte tardivement (police via CSS, par exemple) ajoute un aller-retour d'au moins 0,4 s.
- [CALCUL] Pour passer de 4,2 s à ≤ 2,5 s, il faut gagner ≈ 1,7 s, soit l'équivalent de ≈ 85 Ko de transfert, ou deux à quatre allers-retours, ou une combinaison des deux.
- [HYPOTHÈSE] Ces ordres de grandeur supposent un chargement en série simple ; seul un enregistrement réel (HAR, trace) peut confirmer la répartition entre TTFB, découverte et téléchargement.

---

## 5. Synthèse triangulée : leviers pour descendre sous 2,5 s

Ordre proposé = rapport gain/effort décroissant. Chaque levier est lié à ses sources ; les gains chiffrés sont à mesurer, aucun document lu ne les donne pour ce profil.

1. **Décomposer le LCP d'abord** (D2, D14). Savoir quelle sous-partie domine : TTFB (rendu Django, cache de page, CDN, redirections www/http), délai de découverte (police ou image via CSS), durée de téléchargement (octets), délai de rendu (CSS bloquant). Sans cela, tout levier reste un pari.
2. **Identifier l'élément LCP** (D1). Si c'est un bloc de texte, la police compte directement ; si c'est une image, elle doit être dans le HTML, sans lazy-loading, avec `fetchpriority="high"` (D2, D14).
3. **Polices : réduire le nombre et le poids** (D17, D8, D3).
   - Nombre : le document D17 dit que la police la plus rapide est celle qu'on ne demande pas. Pour deux familles, chaque graisse/style est un fichier distinct : compter les `@font-face` réellement utilisés au-dessus de la ligne de flottaison et supprimer les graisses non employées.
   - Variable ou statique : D17 précise qu'une variable peut être plus lourde si peu de styles sont utilisés. Comparer les octets réels des deux options (Manrope se prête à une variable, mais ne pas le supposer).
   - Sous-ensembles : D3 et D17 recommandent `unicode-range` et le sous-ensemblage. Pour du texte français, un sous-ensemble latin + latin étendu limité suffit (à valider sur le contenu réel, y compris « FCFA », espaces fines, caractères accentués). Vérifier la licence (D17).
   - Format : WOFF2 uniquement, un seul `src` (D3, D5 : ne pas précharger plusieurs formats).
   - Fallback pour Playfair Display : si c'est la police des titres et qu'elle n'est pas l'élément LCP, `font-display: swap` ou `optional` avec `size-adjust` (D17) évite de bloquer le texte. Choix `optional` : favorise la performance mais le titre peut s'afficher dans la police de repli au premier chargement (D17) ; décision de marque à trancher.
4. **font-display** (D4, D17, D8) : `swap` est la valeur la plus répandue (~45 %), `block` est la plus pénalisante sur réseau lent (texte invisible, période d'échange infinie selon D4). Contradiction partielle : voir C3.
5. **Préchargement** (D5, D17, D3) : précharger au plus une ou deux polices (celle du texte de l'élément LCP), avec `as="font" type="font/woff2" crossorigin`, même en same-origin. D17 avertit que le preload ignore `unicode-range` et concurrence la bande passante : sur 400 kbit/s, précharger trop peut retarder le HTML/CSS. Alternative citée par D17 : inliner les `@font-face` dans le `<head>` pour supprimer la découverte tardive.
6. **CSS critique** (D2, D18) : D2 recommande de réduire ou d'inliner le CSS bloquant s'il est petit ; D18 le qualifie de technique avancée avec risque de bugs et montre un gain modeste (FCP ≈ 0,2 s dans leur exemple). Si le CSS propre du site pèse peu une fois compressé, le plus simple est de l'inliner entièrement ou de le garder en une seule requête plutôt que d'extraire un « critique » [HYPOTHÈSE, à mesurer].
7. **Cache** (D9, D3, D7) : statiques à URL hachée avec `Cache-Control: public, max-age=31536000, immutable` ; HTML en `no-cache` ou court TTL plutôt que `no-store` (D9 : `no-store` perd le bfcache). Gain pour les visites répétées uniquement : le LCP de première visite (cache froid, cas du labo selon D7) n'est pas amélioré.
8. **Compression** (D10) : Brotli ou gzip sur HTML/CSS/JS/SVG ; `Vary: Accept-Encoding` ; ne pas recompresser WOFF2 ni images.
9. **Images** (D2, D10, D14) : formats modernes (WebP, AVIF) à la bonne taille ; dimensions explicites ; pas de lazy-loading sur l'image LCP ; aucun document lu ne donne de budget en Ko.
10. **Nombre de requêtes et TTFB** (D2, D14) : sur latence 400 ms, chaque requête séquentielle coûte ≥ 0,4 s. Éviter les redirections, les origines tierces (D17 : l'auto-hébergement supprime une connexion tierce, à mesurer), les requêtes en cascade (CSS puis police puis image de fond).

Budget indicatif [CALCUL, non issu des sources] : ≈ 100 Ko compressés critiques maximum sur ce profil, soit ≈ 2 s de transfert pur à 400 kbit/s, ce qui laisse très peu de marge pour la latence. Il faut donc viser nettement moins (ex. HTML + CSS + 1 police + éventuelle image LCP sous 70 Ko), valeur à confirmer par mesure.

---

## 6. Conditions de mesure comparables (laboratoire vs terrain)

- **Seuil officiel** : 2,5 s au 75e centile des chargements, par mobile/desktop (D1, D6). Un seul test de labo ne le prouve pas (D7).
- **Cache froid** en labo, cache chaud possible en terrain, bfcache absent du labo (D7). À spécifier pour comparer : mesurer « première visite, cache vide » et « visite répétée » séparément.
- **Profil de labo** : le profil du LOT 04 (≈ 400 kbit/s, 400 ms, CPU ×4) est plus sévère que le débit médian mobile camerounais rapporté par DataReportal/Ookla (13,88 Mbit/s, D20) ; il est cohérent avec le signal Opensignal « Consistent Quality < 10 % » vu seulement en extrait. Interprétation raisonnable : c'est un profil de pire cas utile pour protéger les utilisateurs lents (D7 le dit explicitement), pas une prédiction du p75.
- **Valeurs Lighthouse par défaut** (1,6 Mbit/s, 150 ms, CPU ×4) : citées de mémoire, NON vérifiées (developer.chrome.com inaccessible). Ne pas les présenter comme sourcées. Conséquence : un score Lighthouse « mobile par défaut » n'est pas comparable à la mesure du LOT 04 ; fixer le même profil dans tous les tests.
- **Différence throttling appliqué vs simulé** : non lue (page Chrome inaccessible). Recommandation : documenter l'outil et le mode utilisés, et répéter au moins 5 exécutions en prenant la médiane (bonne pratique générale, non issue d'un document lu).
- **Terrain** : mettre en place du RUM (D6, D7 : CrUX est insuffisant pour un petit site ; D7 recommande de collecter ses propres données). Segmenter par type de connexion (Network Information API, non couverte par un document lu ici).

---

## 7. Contradictions et points de tension

- **C1 — Débit réel vs profil de test.** D20 donne 13,88 Mbit/s médian (Ookla) contre 0,4 Mbit/s en test ; Opensignal (extrait) indique une expérience très inégale. Ces deux sources ne se contredisent pas strictement (médiane des tests vs pire cas) mais obligent à préciser ce que l'objectif 2,5 s vise : p75 réel ou pire cas simulé. À arbitrer par l'équipe.
- **C2 — Preload : utile vs nuisible.** D3 le présente comme levier ; D17 avertit que le preload ignore `unicode-range` et concurrence la bande passante ; D8 : seulement 11 % des pages le font. Résolution : une ou deux polices maximum, ou inliner `@font-face`.
- **C3 — font-display.** D17 : `optional` favorise la performance, `swap` peut provoquer des décalages, `block` retarde le texte. D8 : `swap` dominant. D4 ne recommande rien. Il n'existe pas de consensus unique ; le choix dépend de l'importance de la police pour la marque (Playfair en titre).
- **C4 — Polices variables.** D17 : une variable peut être plus grosse que quelques statiques. Pas de chiffre pour Manrope/Playfair : mesurer.
- **C5 — CSS critique.** D2 le recommande (si petit) ; D18 le décrit comme avancé et risqué avec gain limité. Tension de recommandation, pas de contradiction factuelle.
- **C6 — Chiffres internes du Web Almanac.** D14 donne 72 % ou 74 % (desktop LCP bon) et 41 % ou 39 % (TTFB 2021) selon le texte ou la légende : à ne pas citer sans nuance.
- **C7 — Cache et HTML.** D9 recommande `no-cache` pour l'HTML à jour ; D7 note qu'en terrain le cache chaud améliore le LCP. Pas de contradiction, mais le HTML d'un site Django rendu côté serveur reste payé à chaque visite (TTFB) : un cache serveur de pages publiques, s'il est possible, n'est pas couvert par les documents lus.

---

## 8. Formatage XAF et présentation de soldes simulés

### 8.1 Formatage XAF (FCFA)
Sources : D15, D16 (MDN) ; CLDR et UTS #35 NON lus (hôtes inaccessibles).
- Unité mineure : ISO 4217 pour XAF = 0 décimale (connaissance générale ; D16 confirme seulement le mécanisme « décimales = unité mineure ISO 4217 », et D15 l'illustre avec JPY). Ne pas afficher « ,00 ».
- Séparateur de milliers : en français, l'espace (idéalement insécable, U+202F fine ou U+00A0). La valeur exacte pour la locale `fr-CM` n'a pas été lue ; à vérifier dans l'environnement (Python Babel/Django `intcomma` et JavaScript `Intl.NumberFormat` peuvent produire des séparateurs différents). Source de risque : un séparateur « normal » permet un retour à la ligne au milieu d'un montant ; utiliser un espace insécable.
- Libellé : « FCFA » est l'usage local courant ; le code ISO « XAF » est le libellé de référence. `currencyDisplay` offre `symbol`, `narrowSymbol`, `code`, `name` (D16) ; le symbole que produit XAF en fr-CM n'est pas documenté dans les sources lues. Recommandation de cohérence : choisir un seul libellé (« FCFA ») pour tout le site et le placer après le nombre, séparé par un espace insécable (« 12 500 FCFA »). Ordre et espacement ne sont pas sourcés par un document lu (convention française générale).
- Alignement : colonnes de montants à droite (D13). Chiffres tabulaires (`font-variant-numeric: tabular-nums`) pour l'alignement vertical [connaissance générale, non lue ; à vérifier que Manrope les fournit].
- Montants négatifs ou retraits : signe explicite plutôt que couleur seule (principe WCAG 1.4.1, hors documents lus ici).
- Cohérence serveur/client : formater côté serveur (site rendu côté serveur) évite d'embarquer du JavaScript de formatage, utile sur réseau lent [raisonnement]. Pas de document lu sur le formatage Django.

### 8.2 Soldes simulés sans induire en erreur
Aucun document lu ne traite directement de l'affichage de données financières fictives ; ce qui suit est une recommandation de conception à valider, fondée sur des principes généraux, non sur une source citée.
- Mention « Simulé » visible au même niveau que le montant, dans le texte (pas seulement en couleur ni en infobulle), répétée dans la légende (`caption`) du tableau, par exemple « Historique simulé, aucun paiement réel ».
- Ne pas utiliser de formulations de compte bancaire (« solde disponible », « retrait ») sans qualification ; privilégier « solde simulé », « gains simulés ».
- États explicites : chargement, vide, erreur, donnée périmée avec date/heure de calcul. Un montant ne doit jamais s'afficher « 0 FCFA » faute de donnée (ambigu entre 0 réel et échec) ; afficher « Indisponible » avec la raison.
- Sur réseau lent, afficher un état utile tout de suite (squelette textuel) plutôt qu'un montant provisoire erroné.
- À valider avec le conseil juridique/produit : ces mentions sont aussi une question de conformité, hors périmètre de cette recherche.

### 8.3 Accessibilité des tableaux sur mobile
Sources : D11, D12, D13, D19.
- Balisage : `<table>` avec `<caption>`, `<th scope="col">` pour les en-têtes de colonnes, `<th scope="row">` pour la date ou le libellé de ligne ; H43 (`headers`) inutile pour un tableau simple (D11, D12).
- Reflow : les tableaux de données sont exemptés du reflow à 320 px (D19), mais doivent être dans un conteneur défilant propre (par exemple `overflow-x:auto` avec focus clavier possible et libellé), sans faire défiler toute la page en 2D. Les titres et la pagination autour doivent rester reflowables (D19).
- Alternative : D12 admet des rendus alternatifs (liste par transaction) tant que le balisage reste sémantique. D13 recommande de scinder les grands jeux de données plutôt que de les faire défiler.
- Réduction des colonnes : sur 320 px, limiter à 3 colonnes (date, libellé, montant) et déplacer le détail dans une ligne dépliable ou une page de détail [recommandation, non sourcée].
- Éviter de transformer la table en blocs CSS (`display:block`) sans tester avec TalkBack : risque de perte de sémantique [HYPOTHÈSE, non vérifiée ici].
- Texte réduit : D13 propose une classe de texte plus petit sous la largeur tablette ; attention à ne pas descendre sous une taille lisible (WCAG 1.4.4/1.4.12 non relus ici).

---

## 9. Limites globales

- 5 hôtes non autorisés et 1 en 403 : aucune mesure GSMA, ITU, Ookla ni CLDR directement lue.
- Aucun document ne donne le gain chiffré d'un levier précis pour le profil 400 kbit/s / 400 ms ; les ordres de grandeur de la section 4 sont mes calculs.
- Les dates de D3, D7, D11, D12, D13, D15, D16, D17, D18 et D19 n'étaient pas présentes dans les résumés reçus.
- Aucun fichier du dépôt (polices réelles, tailles, gabarits Django) n'a été inspecté : toutes les applications à NÉVARYS BEAUTY sont à confirmer par mesure.
- Prochaines actions suggérées (hors périmètre de cette recherche) : enregistrer une trace du profil du LOT 04 ; relever octets et nombre de requêtes critiques ; mesurer les polices réelles ; relire les pages Chrome (throttling) et CLDR une fois les hôtes autorisés.
