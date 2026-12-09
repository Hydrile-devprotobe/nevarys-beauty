# LOT 05 — Phase A : audit, état de référence et correctifs des écarts hérités

Date : 2026-12-09. Statuts : **VÉRIFIÉ** (exécuté, preuve citée) · **HYPOTHÈSE** · **NON TESTÉ** · **NON FAIT**.

## 1. État de référence (VÉRIFIÉ)

- Commit de départ `6c04574` (clôture LOT 04), arbre propre, branche `claude/nevarys-cameroun-b2c-fnskkl` à jour.
- Suite complète sur PostgreSQL 16 local : **1 352 tests OK** (897 s). CI GitHub de `6c04574` : 5 travaux sur 5 verts.
- Directive permanente consignée dans `CLAUDE.md` (racine) et `docs/production/DECISIONS.txt` (DEC-332) ; registre
  des capacités : `docs/lot05/REGISTRE_CAPACITES_CLAUDE_CODE.md`.

## 2. Écarts hérités traités

| Réf. | Sujet | Traitement au LOT 05 | Statut | Preuve |
|---|---|---|---|---|
| R-53 / B-20 | Récupération de compte, preuve de possession e-mail / téléphone | Jetons 256 bits ou codes à 8 chiffres ; seule une empreinte HMAC est stockée ; usage unique ; expiration 60 min (lien) et 10 min (code) ; 5 essais ; limites par compte et par réseau ; réponses uniformes ; toutes les sessions révoquées après réinitialisation ; défis en attente invalidés au changement de mot de passe, à la fermeture de toutes les sessions, à la suspension, à la révocation et à toute nouvelle demande. **Canal SIMULÉ** en mémoire (`NEVARYS_AFFILIE_CANAL=simule`, refusé hors démonstration isolée) ; `aucun` par défaut | VÉRIFIÉ (tests) ; aucun canal réel (B-20 reste ouvert) | `affiliation/recuperation.py`, `canaux.py`, `tests/test_lot05.py` |
| R-54 | Fenêtre d'attribution effective plafonnée par la session | Fenêtre réellement effective calculée et affichée (aide affilié, réglages WORKSHOP) ; aucune prolongation par cookie de suivi | VÉRIFIÉ ; décision de stockage → avis juridique (B-19) | `affiliation/attribution.py` (`fenetre_effective_libelle`) |
| R-55 | Attribution erronée non corrigeable | Demande de correction (motif ≥ 20, preuve, type transfert/retrait explicite) puis décision par une AUTRE personne habilitée ; compensation : annulation de la commission de l'ancien affilié et nouvelle génération pour le nouveau, dans la même transaction ; attribution d'origine jamais écrasée | VÉRIFIÉ (tests E8, écran) | `commissions/services.py` (`demander_correction`, `decider_correction`) |
| R-56 | Signaux de fraude proportionnés | Signaux sans sanction automatique : vélocité d'attributions sur 24 h, validation suspendue (affilié non actif), créance à arbitrer, correction d'attribution ; gel humain d'une commission (quatre yeux pour la levée) | VÉRIFIÉ ; registre des liens personnels et empreinte du téléphone : NON FAIT | `services.py` (`_signal_velocite`, `geler_commission`) |
| R-57 | Écarts clos « à recouvrer / à restituer » | Suivi des écarts clos, solde motivé par une personne distincte du demandeur et du décideur de la résolution | VÉRIFIÉ | `commissions/apres_vente.py`, écran Finance › Après-vente |
| R-58 / R-49 | Commande payée retournée | Dossier de remboursement ou d'avoir SIMULÉ, montant ≤ total − déjà remboursé, décision à quatre yeux, aucun effet réel | VÉRIFIÉ | `apres_vente.py`, `test_ecrans.py` |
| R-59 | Mineurs de sécurité | Durée absolue de session (12 h, sessions sans date de début traitées comme expirées) ; blocage compté par (adresse, réseau) ; commande `affilies_purger` ; rotation de clé HMAC (anciennes empreintes acceptées) | VÉRIFIÉ ; Argon2id non adopté (DEC-324) | `affiliation/comptes.py`, `middleware.py`, `management/commands/affilies_purger.py` |
| R-60 | LCP en réseau dégradé | Police de titres en `font-display: optional` ; profil de mesure avec statiques compressés (WhiteNoise) | VÉRIFIÉ en laboratoire (voir §3) ; tests humains : NON FAITS | `scripts/lot05/perf_reseau_lent.{sh,js}`, `nevarys/settings/perf.py` |
| R-51 | Mineurs du LOT 03 | M-2/M-3 (acceptations simultanées refusées proprement), M-8 (bornes des montants saisis), M-10 (permission vérifiée aussi côté service du centre d'appels) | VÉRIFIÉ (tests) | `accounts/equipe.py`, `livraisons/services.py`, `reservations/centre_appels.py` |
| R-50 | Séparation des tâches en petite équipe | Inchangé : opération suspendue et visible faute de personnes distinctes | inchangé | — |

## 3. R-60 — mesures de laboratoire (VÉRIFIÉ, laboratoire ≠ terrain)

Conditions identiques au LOT 04 : Chromium, 390 × 844, 50 Ko/s, latence 400 ms, processeur ralenti × 4, cache froid.

| Profil | Page | LCP médiane | LCP p75 | CLS max | Octets (froid) |
|---|---|---|---|---|---|
| Statiques non compressés (conditions LOT 04) | `/affilies/` | 4 208 ms | 4 220 ms | 0 | 216 715 |
| Statiques compressés (profil de production) | `/affilies/` | 2 204 ms | 2 236 ms | 0,0103 | 113 774 |
| Statiques compressés | `/affilies/connexion/` | 2 212 ms | 2 216 ms | 0,0007 | 113 946 |
| Statiques compressés | `/affilies/candidater/` | 2 212 ms | 2 216 ms | 0,0001 | 113 150 |

Conclusion honnête : l'objectif ≤ 2,5 s est atteint **seulement** avec la compression des statiques du profil de
production ; dans les conditions exactes du LOT 04 (serveur de développement, statiques non compressés), il ne l'est
pas (≈ 4,2 s). Aucune mesure de terrain (RUM) n'existe.
