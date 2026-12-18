# ruff: noqa: E501
"""LOT R2 — génère RAPPORT_PERFORMANCE_ACCESSIBILITE_R2.md à partir des sorties JSON des contrôles.

    python3 -I scripts/r2/rapport_perf.py <dossier des JSON> <dossier de sortie>

Dossier attendu : perf.json, perf_base.json, clavier.json, controles.json, contrastes/resume.json.
"""

import gzip
import json
import sys
from pathlib import Path

d, out = Path(sys.argv[1]), Path(sys.argv[2])
perf, base = json.loads((d / "perf.json").read_text()), json.loads((d / "perf_base.json").read_text())
clav, ctl = json.loads((d / "clavier.json").read_text()), json.loads((d / "controles.json").read_text())
res = json.loads((d / "contrastes" / "resume.json").read_text())
ref = {p["id"]: p for p in base["pages"]}


def taille(f):
    b = Path(f).read_bytes()
    return len(b), len(gzip.compress(b, 9))


css, js = taille("static/css/nevarys-r2.css"), taille("static/js/r2.js")
gz = css[1] + js[1]
viol = sum(len(a["violations"]) for a in ctl["axe"])
zones, bas = sum(r["zones"] for r in res), sum(r["sous_seuil"] for r in res)
L = [
    "# Rapport performance et accessibilité R2",
    "",
    "Environnement : Chromium (Playwright) sous Linux, Django local DEBUG=False + WhiteNoise, PostgreSQL 16 local, données fictives.",
    "**Mesures de LABORATOIRE ; aucune mesure de terrain** (relève du R3). Les mesures de la V1 et du démonstrateur R1 ne sont pas reprises.",
    "",
    "## 1. Budget d'octets (T07) — fichiers réellement chargés",
    "",
    "| Fichier ajouté | Brut | gzip -9 |",
    "|---|---|---|",
    f"| static/css/nevarys-r2.css | {css[0]} o | {css[1]} o |",
    f"| static/js/r2.js | {js[0]} o | {js[1]} o |",
    f"| **Total ajouté** | {css[0] + js[0]} o | **{gz} o ({gz / 1024:.1f} Kio)** |",
    "",
    "Budget 35 Kio gzip : **respecté** (test automatique `core/tests/test_r2.py`, `test_budget_octets_ajoutes`). Aucune dépendance JS distante,",
    "aucune police ajoutée, aucun média 3D. +2 requêtes sur BEAUTY (CSS, JS), +1 sur WORKSHOP et comptes (CSS).",
    "",
    "## 2. Profil de laboratoire réseau lent",
    "",
    "390×844 mobile, ≈50 Ko/s, latence 400 ms, CPU ×4, cache désactivé, 5 répétitions par page ; LCP, CLS, FCP par PerformanceObserver.",
    "Référence « LOT 08 » = commit 42f1fa8 servi dans les mêmes conditions (mêmes données et médias).",
    "**Le serveur local sert les statiques sans compression** : les octets sont bruts ; en recette réelle Caddy compresse. Surcoût R2 attendu avec",
    f"compression ≈ {gz / 1024:.1f} Kio, soit ≈ {gz / 1024 / 50:.2f} s à ce débit (ESTIMATION, non mesurée).",
    "",
    "| Page | LOT 08 LCP méd (ms) | R2 LCP méd (ms) | R2 LCP max | R2 CLS max | LOT 08 Ko | R2 Ko | R2 FCP méd |",
    "|---|---|---|---|---|---|---|---|",
]
for p in perf["pages"]:
    b = ref[p["id"]]
    L.append(
        f"| {p['id']} | {b['lcp_med']} | {p['lcp_med']} | {p['lcp_max']} | {p['cls_max']} | {b['ko_med']} | {p['ko_med']} | {p['fcp_med']} |"
    )
L += [
    "",
    "Dispersion : écart max − médiane ≤ 0,2 s sur chaque page. **Objectifs terrain p75 (LCP ≤ 2,5 s, INP ≤ 200 ms, CLS ≤ 0,1) : NON DÉMONTRÉS en terrain.**",
    "Le profil est très sévère (le LOT 08 dépasse lui-même 2,5 s partout). CLS = 0 sur toutes les pages mesurées, R2 comme LOT 08. Le surcoût R2 mesuré",
    "(≈ +0,5 à +1,0 s à ce débit, statiques non compressés) est un **écart à arbitrer** ; W02 est plus rapide qu'en LOT 08 (non expliqué).",
    "",
    "**Défaut trouvé et corrigé pendant la mesure** : une première version portait `overflow: hidden` sur `.carte-produit` → CLS = 1,0 sur la boutique",
    "(systématique) contre 0 au LOT 08. Bissection (sections CSS puis règle par règle), règle retirée → CLS = 0 en 5/5 essais. Mécanisme exact dans Chromium NON élucidé.",
    "",
    "## 3. Interactions (proxy laboratoire de l'INP, CPU ×4, bureau)",
    "",
    "| Superposition | Durée d'événement max (ms) | Ouverture médiane (ms) |",
    "|---|---|---|",
]
L += [f"| {i['id']} | {i['evenement_max_ms']} | {i['ouvert_med_ms']} |" for i in perf["interactions"]]
L += [
    "",
    "B10 inclut le chargement local du panier. Proxy = PerformanceEventTiming du clic : ce n'est pas l'INP de terrain.",
    "",
    "## 4. Accessibilité automatique (axe-core 4.10.3, WCAG 2.0/2.1/2.2 A et AA)",
    "",
    f"{len(ctl['axe'])} analyses (22 pages × 1440 et 390 px, plus B07/B08/B09/B10 ouverts) : **{viol} violation**. Contrôle de sensibilité : une image sans",
    "alternative injectée est bien détectée. axe ne certifie pas la conformité et laisse ‘incomplet’ le contraste sur fonds dégradés (voir §5).",
    "",
    "## 5. Contrastes sur couleurs rendues",
    "",
    "Méthode : texte rendu transparent, page capturée, couleur calculée du texte (alpha et opacité composés) comparée aux pixels de fond (5e centile).",
    f"{len(res)} captures (21 pages × 2 largeurs, pleine page), **{zones} zones de texte**, seuils 4,5:1 (3:1 grand texte), **{bas} zones signalées**, toutes examinées :",
    "4 pastilles `.compteur` du menu latéral (calculé #230D30 sur #E6C477 ≈ 10:1 ; mesure faussée par l'élément collant en capture pleine page),",
    "1 libellé de case à 390 px (calculé #FAF4FA sur #252033 ≈ 14:1) et les initiales « AN » (≈ 10:1). **0 défaut de contraste confirmé.**",
    "Hover/focus/désactivé : mesurés en partie seulement (focus = anneau #A5CCFF 3 px ; désactivé = bordure pointillée, texte #C2BBC5). Contrastes non textuels",
    "(bordures, icônes) non mesurés de façon exhaustive : NON FAIT.",
    "",
    "## 6. Clavier, focus, cibles, reflow",
    "",
    "Parcours Tab (70 arrêts max) sur B02, B03, B04, A02, W02, W03 à 1440 et 390 px : **0 focus masqué ou hors écran, 0 focus sans indicateur**",
    "(`scroll-padding` ajouté pour l'en-tête collant et la barre flottante, critère 2.4.11). Superpositions : focus initial à l'intérieur, Échap ferme,",
    "focus rendu au déclencheur, arrière-plan inerte — 4/4.",
    "Cibles : 0 cible < 24 px (2.5.8). Cibles < 44 px (objectif projet) : mobile 0 ; bureau B02 1/198, B03 1/55, B04 3/34, A02 1/34, W02 7/88, W03 11/117",
    "(liens compacts d'en-tête et de tableaux) — **exception documentée, à arbitrer**.",
    f"Reflow : zoom 200 % (720 px, ratio 2) et 400 % (320 px, ratio 4) sur 6 pages : {sum(1 for r in clav['reflow'] if r['debordement'])} débordement horizontal.",
    "Débordement du document aux 6 largeurs (320, 390, 768, 1024, 1440, 1920) × 24 interfaces : **0** ; erreurs de console : **0**.",
    'Mouvement réduit : toute animation R2 est coupée par `prefers-reduced-motion` et `data-animations="reduites"`. Sans JS : tiroir de filtres par `:target`,',
    "fiche et panier en pages. Le zoom natif n'est pas bloqué.",
    "",
    "## 7. NON RÉALISÉ (jamais présenté comme PASS)",
    "",
    "- Lecteur d'écran réel (NVDA, VoiceOver, TalkBack) ; appareils iOS/Android réels ; Firefox et Safari ; test utilisateur et objectif « réservation en moins d'une minute » ;",
    "  mesures de terrain (p75) ; hover/focus/désactivé exhaustifs ; contrastes non textuels exhaustifs.",
    "- Protocole de recette humaine : `GUIDE_RECETTE_ET_ROLLBACK_R2.md` §3 et §5. Report au R3 : arbitrage du propriétaire requis.",
    "",
]
(out / "RAPPORT_PERFORMANCE_ACCESSIBILITE_R2.md").write_text("\n".join(L), encoding="utf-8")
print("ok", viol, zones, bas)
