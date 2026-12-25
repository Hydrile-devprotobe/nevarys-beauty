# P03 V02 — C06 : opérations de sécurité et CI (R-156/B4, E1, E2, E3, R-115)

Données fictives, poste local. Aucun SOC, aucune télémétrie réelle, aucun envoi réel, aucune exécution distante.

## 1. Alertes (B4, R-156)

Avant ce bloc, les alertes n'étaient que des lignes `nevarys-alerte` dans le journal de la VM : rien n'était transmis,
dédupliqué, acquitté ni clos.

- `deploy/scripts/alertes.py` : un envoi par alerte ouverte ; envoi en échec conservé et retenté ; rappel à
  l'escalade sans acquittement ; résolution annoncée ; courriels, numéros et adresses IP masqués ; fichiers réservés au
  propriétaire ; journal en UTC, en ajout seul.
- Événements applicatifs en JSON (heure UTC, type, gravité, identifiant de requête) : verrouillage de compte, blocage
  de connexion client, écart d'invariant financier. Comptes et adresses remplacés par une empreinte.
- Canal d'envoi : **à fournir** (`NEVARYS_ALERTE_COMMANDE`). Sans lui, les alertes attendent et le journal reste la
  seule trace.

| Alerte | Détecteur et cadence | Délai maximal de détection (calculé, minuteurs non exercés) |
|---|---|---|
| base ou métriques indisponibles, mémoire, disque, conteneur, messages, paiements à vérifier | `nevarys-etat`, 5 min | 5 min |
| verrouillages de connexion, erreurs applicatives (fenêtre de 6 min) | `nevarys-etat`, 5 min | 5 min |
| écart d'invariant financier | `nevarys-invariants`, 15 min | 15 min |
| archivage et expédition des journaux | `nevarys-wal`, 5 min | 5 min (retard signalé au-delà de 30 min) |
| échec d'un service d'exploitation (sauvegarde, rapprochement, retraits…) | `OnFailure` systemd | à la fin du service en échec |
| âge de la dernière sauvegarde | `nevarys-verif-sauvegarde`, 1 h | seuil volontaire de 26 h |
| **hôtes publics injoignables, VM arrêtée** | vérification externe (RUNBOOK § 11) | **non mise en place** : aucune de ces alertes ne part si la VM est arrêtée |

Mesuré (scripts lancés à la main, hors attente du minuteur) : base arrêtée → message reçu en **3,8 s** ; écart
financier → **3,4 s**. La cible de 15 min n'est tenue que sur le papier tant que les minuteurs n'ont pas tourné sur
une vraie machine (**HYPOTHÈSE** : ce conteneur n'a pas systemd).

Preuves : `core/tests/test_p03v2_alertes.py` (9), `core/tests/test_p03v2_evenements.py` (4),
`scripts/e02/exercice_alertes.sh` (21/21, `preuves/c06_alertes.txt` ; 2 échecs avant correction,
`preuves/c06_alertes_rouge.txt`, dont une alerte de paiement close à tort quand la base était arrêtée).

## 2. Incidents : compléments à `partie03_v01/M/RUNBOOKS_INCIDENTS.md`

Les procédures de compromission, de rotation des secrets, d'indisponibilité, de rançongiciel et d'anomalie financière
restent celles du document V01. Ajouts :

**À la réception d'une alerte** : 1) `alertes.py acquitter <clé> <nom>` (arrête les rappels) ; 2) classer (critique,
élevé, modéré) ; 3) appliquer le paragraphe V01 ; 4) noter les heures UTC de détection, de prise en charge et de
rétablissement ; 5) l'alerte se ferme d'elle-même quand la mesure redevient normale (`resoudre` pour les autres).

| Alerte | Première action |
|---|---|
| `authentification` | journaux `auth.*` (empreintes) ; suspendre le compte équipe visé ; ne pas lever un verrouillage sans vérifier |
| `tache-invariants` | § 5 V01 : suspendre commissions et retraits, ne rien corriger à la main |
| `archivage`, `wal-retard` | `archivage-wal.sh etat`, disque, droits ; la perte possible grandit tant que dure la panne |
| `metriques`, `conteneur-*` | § 3 V01 |

**Restauration** : `RUNBOOK.md` § 8 et § 9 et `C05_REPRISE.md` (continuité des journaux vérifiée avant démarrage,
médias restaurés à part, clé privée hors de la VM).

**Communication (modèles à faire valider, aucun envoi)**

- Interne : « Incident [critique/élevé] détecté à [heure UTC] : [fait observé]. Mesures prises : […]. Prochain point à
  [heure]. Décision attendue : […]. »
- Clients : « Le [date], [ce qui s'est passé]. Données concernées : […]. Ce que nous avons fait : […]. Ce que vous
  pouvez faire : […]. Contact : [à désigner]. »

**Responsabilités — toutes à désigner par le propriétaire avant ouverture**

| Rôle | Fait | Suppléant |
|---|---|---|
| Responsable d'incident (Direction) | décide, déclare, valide la communication | à désigner |
| Astreinte technique (`NEVARYS_ALERTE_DESTINATAIRE`) | acquitte, contient, restaure | à désigner |
| Escalade (`NEVARYS_ALERTE_ESCALADE`) | reprend après 30 min sans acquittement | à désigner |
| Communication | clients, partenaires | à désigner |
| Conseil juridique (professionnel habilité) | notification à l'autorité, délais | à désigner |

## 3. Exercice sur table

Tenu **par le coordinateur seul** : ce n'est ni un exercice humain ni une mesure de délai de réaction d'une équipe.

| Scénario | Ce qui a été exécuté | Ce qui manque |
|---|---|---|
| Essais de connexion répétés sur WORKSHOP | 6 essais réels sur la pile locale → blocage → alerte → acquittement | qui décide, en combien de temps |
| Base arrêtée en pleine activité | alerte critique, pas de doublon, résolution à la reprise | accès à la VM, astreinte |
| Paiement altéré (invariant) | détection, alerte critique, événement structuré | décision de suspendre, rapprochement avec le relevé réel |
| Canal d'alerte en panne | alerte conservée puis transmise | canal de secours (aucun) |

Écarts relevés : aucun canal de secours ; aucune personne désignée ; pas de sonde externe.

## 4. E1 — contrôles d'interface dans le workflow (R-145, R-147)

Job `interface` ajouté à `.github/workflows/ci.yml` : `gestes.js`, `barres.js`, `tables.js`, recette mobile (`natif.js`
avec audit d'accessibilité) sur bases PostgreSQL 17 jetables. Tous les jobs ont désormais un délai maximal ;
`permissions: contents: read` ; actions épinglées par SHA complet ; aucune expression `secrets.` ; pas de
`pull_request_target` ; aucun artefact publié par ce job. Équivalent local : `controles_locaux.sh interface`.

Contrat : `core/tests/test_p03v2_ci_navigateur.py`. Mutation : retirer le contrôle des tableaux fait échouer deux tests
(`preuves/c06_mutation_ci.txt`). Exécution locale : 4 contrôles sur 4 sans écart le 2026-12-25
(`preuves/c06_interface_local.txt` : gestes 0 perte ; barres 0 recouvrement ; 95 tableaux sur 153 pages, 0 constat ;
mobile 34 écrans, axe 0, cibles < 44 px 0).

**NON TESTÉ** : le job lui-même n'a jamais tourné chez GitHub (voir E2), notamment l'ouverture des ports 80/443.

## 5. E2 — CI distante (B-39)

Bloquée par la facturation du compte : aucune exécution, **aucune affirmation de CI verte**, zéro point pour O-09 et
P-11. Dérogation du propriétaire : travaux internes seulement. Équivalent : `scripts/e02/controles_locaux.sh`.

## 6. E3 — revue sans protection de branche (B-35)

`scripts/e02/controle_revue.sh <base>` (test : `core/tests/test_p03v2_controle_revue.py`) refuse une base sans
filiation, un commit de fusion, une migration existante modifiée ou un arbre non propre ; il liste les signatures
absentes et l'empreinte de chaque fichier sensible. Il **ne remplace pas la protection de branche** : rien n'empêche de
passer outre, et il n'installe aucun hook.

Liste de relecture avant toute fusion (deux personnes dès qu'il y en a deux) :

1. `controle_revue.sh` sans refus ; chaque fichier sensible listé a été relu.
2. Migrations : additives, réversibles ou retour arrière écrit.
3. Argent : montants XAF entiers, calcul serveur, idempotence, invariants à zéro écart.
4. Accès : permissions par objet, refus par défaut, MFA non affaiblie.
5. Aucun secret, aucune donnée réelle, aucune dépendance non épinglée.
6. Suite complète et contrôles d'interface sur le commit exact ; heure et commit notés.

## 7. R-115 — cycles d'import

Inchangé : aucun cycle au chargement, 14 paires différées réciproques figées par `core/tests/test_architecture.py`.
Aucun défaut ni gain mesurable ne justifie un déplacement massif de code : non fait, risque conservé.
