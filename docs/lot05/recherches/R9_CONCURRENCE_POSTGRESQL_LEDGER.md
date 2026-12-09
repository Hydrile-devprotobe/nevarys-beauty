# R9 — Concurrence et intégrité PostgreSQL / Django pour un sous-ledger append-only

Projet : NÉVARYS BEAUTY (Django 5.2, PostgreSQL 16/17). Date de la recherche : 2026-12-09. Nature : recherche documentaire, aucun code ni commit.

## 0. Statut du seuil et limites de la recherche

- Seuil de 10 documents distincts réellement lus : **atteint** (18 documents lus, listés en section 1).
- **Réserve forte sur la diversité des auteurs.** Seules trois « voix » ont pu être lues : la documentation PostgreSQL (PGDG), la documentation Django (DSF) et le dépôt Hermitage de Martin Kleppmann (GitHub). Les hôtes suivants ont été **refusés par le réseau de la session** (erreur de résolution `ENOTFOUND`, hôte hors liste autorisée) et n'ont PAS été contournés : `brandur.org` (idempotency keys), `stripe.com` (blog idempotency), `martin.kleppmann.com` (article Hermitage), `jepsen.io` (analyse PostgreSQL 12.3), `www.cybertec-postgresql.com`, `www.crunchydata.com`, `wiki.postgresql.org` (page Serializable/SSI). Pour les lire, ces hôtes doivent être autorisés dans les paramètres réseau de la session.
- Conséquence : **aucune affirmation de cette note n'est attribuée à Brandur, Stripe, Jepsen, Cybertec, 2ndQuadrant ou Crunchy Data**, ni au livre DDIA, puisqu'ils n'ont pas été lus. Quand j'évoque l'état de l'art d'idempotence ou de Jepsen, c'est marqué « [non lu] » et à vérifier.
- Une recherche web (WebSearch) a été faite sur le thème append-only ; elle n'a renvoyé que des titres/extraits (Packt, listes pgsql-novice, etc.), **non comptés comme lectures**. Seule l'idée « REVOKE + trigger, ceinture et bretelles » en ressort, à titre indicatif.
- Les passages marqués **[inférence]** sont mon raisonnement d'ingénierie, non une citation de source. Les points « de mémoire » (non confirmés par une page lue) sont marqués **[mémoire]**.
- La lecture de la page Django `QuerySet` a couvert les 100 000 premiers caractères sur 184 809 ; la section `select_for_update` a bien été lue, mais pas la fin de la page.

## 1. Documents lus

Pour chacun : URL, auteur, date/version, passages lus, limites, application.

| # | Document | Auteur | Version/date |
|---|---|---|---|
| 1 | https://www.postgresql.org/docs/16/transaction-iso.html | PostgreSQL Global Development Group | doc v16 (consultée 2026-12-09) |
| 2 | https://www.postgresql.org/docs/16/explicit-locking.html | PGDG | v16 |
| 3 | https://www.postgresql.org/docs/16/sql-createtrigger.html | PGDG | v16 |
| 4 | https://www.postgresql.org/docs/16/sql-insert.html | PGDG | v16 |
| 5 | https://www.postgresql.org/docs/16/ddl-priv.html | PGDG | v16 |
| 6 | https://www.postgresql.org/docs/16/ddl-rowsecurity.html | PGDG | v16 |
| 7 | https://www.postgresql.org/docs/16/indexes-partial.html | PGDG | v16 |
| 8 | https://www.postgresql.org/docs/16/mvcc-serialization-failure-handling.html | PGDG | v16 |
| 9 | https://www.postgresql.org/docs/16/applevel-consistency.html | PGDG | v16 |
| 10 | https://www.postgresql.org/docs/16/runtime-config-client.html (session_replication_role) | PGDG | v16 |
| 11 | https://www.postgresql.org/docs/16/sql-set-constraints.html | PGDG | v16 |
| 12 | https://www.postgresql.org/docs/16/sql-altertable.html (DISABLE/ENABLE TRIGGER) | PGDG | v16 |
| 13 | https://www.postgresql.org/docs/16/functions-admin.html (advisory locks) | PGDG | v16 |
| 14 | https://docs.djangoproject.com/en/5.2/topics/db/transactions/ | Django Software Foundation | Django 5.2 |
| 15 | https://docs.djangoproject.com/en/5.2/ref/models/querysets/ (select_for_update) | DSF | Django 5.2 |
| 16 | https://docs.djangoproject.com/en/5.2/ref/models/constraints/ | DSF | Django 5.2 |
| 17 | https://docs.djangoproject.com/en/5.2/ref/migration-operations/ (RunSQL) | DSF | Django 5.2 |
| 18 | https://github.com/ept/hermitage/blob/master/postgres.md | Martin Kleppmann (dépôt `ept/hermitage` ; auteur non nommé sur la page) | tests sur Postgres 9.3.5, sans date de page |

(Total : 17 pages de documentation officielle + le dépôt Hermitage = **18 sources distinctes lues, issues de 3 émetteurs seulement**.)

### Détail par document

**1. Transaction Isolation (PG16 §13.2).** Passages lus : Read Committed, Serializable. Faits : Serializable « émule l'exécution sérielle » ; les verrous de prédicat « ne causent aucun blocage et ne peuvent pas participer à un interblocage » ; les échecs ont toujours SQLSTATE `40001` ; « les applications doivent être prêtes à réessayer ». Mise en garde : même après avoir vérifié l'absence d'une clé, des violations d'unicité peuvent survenir entre transactions Serializable concurrentes. En Read Committed : un UPDATE concurrent attend la première transaction, puis réévalue le WHERE sur la version mise à jour ; `ON CONFLICT DO UPDATE` garantit insert-ou-update ; `ON CONFLICT DO NOTHING` peut ne pas insérer à cause d'une transaction non visible. Limites : n'illustre pas notre schéma. Application : justifie l'idempotence par contrainte unique et la boucle de retry.

**2. Explicit Locking (§13.3).** Lus : modes de verrous de ligne, interblocages (13.3.4), verrous consultatifs (13.3.5). Faits : « la meilleure défense contre les interblocages est d'acquérir les verrous sur plusieurs objets dans un ordre cohérent » ; la victime d'un interblocage est imprévisible ; ne pas garder de transactions ouvertes longtemps ; verrous consultatifs de niveau session ne respectent pas la sémantique transactionnelle (conservés après rollback) ; niveau transaction relâchés à la fin ; mémoire partagée bornée par `max_locks_per_transaction`; piège `LIMIT` avec fonction de verrouillage. Limites : ne parle pas du pooling de connexions. Application : verrous de comptes triés, `pg_advisory_xact_lock`.

**3. CREATE TRIGGER.** Lus : triggers de contrainte, DEFERRABLE, tables de transition, limites. Faits : les triggers de contrainte sont `AFTER ROW` sur tables ordinaires, peuvent être déclenchés en fin d'instruction ou **en fin de transaction (différés)**, et « doivent lever une exception » en cas de violation ; la clause `WHEN` d'un trigger de contrainte est évaluée immédiatement, pas différée ; les triggers `TRUNCATE` n'existent qu'au niveau instruction (`FOR EACH STATEMENT`) ; les transition tables ne sont pas autorisées pour un trigger de contrainte ; pas de `OR REPLACE` pour les triggers de contrainte. Limites : la page ne traite pas `session_replication_role`. Application : équilibre débit/crédit différé ; garde anti-UPDATE/DELETE/TRUNCATE.

**4. INSERT / ON CONFLICT.** Lus : DO NOTHING / DO UPDATE, conflict_target, inférence d'index partiel, RETURNING. Faits : garantie atomique « insert ou update, même sous forte concurrence » ; avec DO NOTHING, `RETURNING` ne renvoie que les lignes réellement insérées ; l'inférence d'index partiel passe par `ON CONFLICT (col) WHERE prédicat` ; seuls les index uniques / contraintes non différables servent d'arbitre pour DO UPDATE. Application : le motif idempotent « INSERT ... ON CONFLICT DO NOTHING RETURNING id, puis SELECT si rien renvoyé ».

**5. Privileges (ddl-priv).** Lus : propriétaire vs autres, REVOKE. Faits : « le droit de modifier ou détruire un objet est inhérent au propriétaire et ne peut être ni accordé ni révoqué en soi » ; un propriétaire peut révoquer ses propres privilèges ordinaires (table en lecture seule), mais « est toujours considéré comme détenant toutes les options de grant » et peut donc se les redonner. Limites : la page n'a pas d'exemple REVOKE UPDATE/DELETE/TRUNCATE ; superutilisateur seulement évoqué en passant. Application : le rôle applicatif ne doit pas être propriétaire.

**6. Row Security Policies.** Faits : superutilisateurs et rôles `BYPASSRLS` contournent toujours la RLS ; le propriétaire la contourne sauf `FORCE ROW LEVEL SECURITY` ; `TRUNCATE` et `REFERENCES` ne sont pas soumis à la RLS ; seul le propriétaire active/désactive la RLS et ajoute des politiques ; les contrôles d'intégrité (unicité, FK) contournent la RLS. Application : la RLS est un second mécanisme possible, mais ne protège ni contre TRUNCATE ni contre le propriétaire.

**7. Partial Indexes.** Faits : index unique partiel = unicité sur le sous-ensemble satisfaisant le prédicat. Limite : un index partiel n'est utilisable par une requête que si le WHERE implique le prédicat ; pas de paramètres dans l'implication au planning. Application : unicité conditionnelle (par exemple clé d'idempotence seulement quand non nulle).

**8. Retrying Serialization Failures and Deadlocks.** Faits : `40001` à réessayer systématiquement ; `40P01` (deadlock) « il peut être opportun » de réessayer ; `23505` et `23P01` parfois réessayables mais attention aux erreurs persistantes ; « il est important de réessayer la transaction complète, y compris la logique qui décide du SQL et des valeurs » ; PostgreSQL ne fournit pas de retry automatique ; plusieurs essais peuvent être nécessaires ; une transaction préparée conflictuelle peut bloquer la progression. Application : décorateur de retry côté service ledger.

**9. Application-level Consistency (§13.4).** Faits : en Read Committed « il est très difficile d'imposer des règles d'intégrité » ; en Serializable (si utilisé pour toutes les écritures et lectures nécessitant une vue cohérente) « aucun autre effort n'est requis » ; recommandation de **vérifier dans des triggers le niveau d'isolation** pour empêcher qu'un autre niveau soit utilisé, « par inadvertance ou pour contourner les contrôles » ; limite : la protection Serializable ne s'étend pas au hot standby ni aux réplicas logiques ; verrous explicites : `SELECT FOR UPDATE` n'empêche pas, à lui seul, qu'une autre transaction mette à jour la ligne ; il faut réellement mettre la ligne à jour. Application : trigger de garde sur `current_setting('transaction_isolation')` si on choisit Serializable.

**10. session_replication_role.** Faits : valeurs `origin` (défaut), `replica`, `local` ; modifiable par les superutilisateurs et les rôles disposant du privilège `SET` approprié ; en `replica`, les triggers et règles dans leur configuration par défaut ne se déclenchent pas, et **les FK sont aussi désactivées** ; les triggers `ENABLE ALWAYS` restent actifs. Application : limite majeure de la garde par trigger.

**11. SET CONSTRAINTS.** Faits : seuls UNIQUE, PRIMARY KEY, REFERENCES, EXCLUDE sont concernés ; NOT NULL et CHECK sont toujours immédiats ; les triggers de contrainte suivent ce réglage ; passer à IMMEDIATE force le contrôle et échoue sur la commande si violation ; agit seulement dans la transaction courante. Application : un code applicatif pourrait faire `SET CONSTRAINTS ... IMMEDIATE` pour des erreurs plus tôt ; attention, il peut aussi `DEFERRED` ce qui est sans danger tant que le contrôle reste exécuté au COMMIT.

**12. ALTER TABLE (DISABLE/ENABLE TRIGGER).** Faits : désactiver un trigger utilisateur est possible pour le propriétaire ; désactiver des triggers de contrainte internes (FK, unicité différable) exige un superutilisateur ; `ENABLE ALWAYS` fait tirer le trigger quel que soit le rôle de réplication. Limite : la page ne dit pas explicitement qu'un trigger utilisateur de contrainte (`CREATE CONSTRAINT TRIGGER`) est « interne ou non » ; **à tester** sur PG16/17 [inférence : c'est un trigger utilisateur, désactivable par le propriétaire]. Application : le propriétaire peut toujours neutraliser le trigger.

**13. Fonctions d'administration (verrous consultatifs).** Faits : `pg_advisory_xact_lock(bigint)` et `(int,int)`, `pg_try_advisory_xact_lock` ; verrou de transaction, pas de libération manuelle ; les espaces de clés `bigint` et `(int,int)` sont distincts. Application : sérialiser par tenant / par séquence.

**14. Django — Transactions.** Faits : `atomic` (savepoints imbriqués), attraper `IntegrityError` **en dehors** du bloc `atomic` interne, sinon `TransactionManagementError` ; `durable=True` ; `on_commit` : callbacks exécutés après commit, non appelés en cas de rollback, une erreur de callback n'annule pas la transaction ; `ATOMIC_REQUESTS` avec ses mises en garde ; garder les transactions courtes. Application : structure de la fonction `post_entry`.

**15. Django — QuerySet.select_for_update.** Faits : `nowait`, `skip_locked` (exclusifs), `of`, `no_key=True` (PostgreSQL) ; évaluer en autocommit lève `TransactionManagementError` ; dans un `TestCase` l'erreur n'est pas levée, utiliser `TransactionTestCase`. Limite : la section lue ne contient pas de note sur l'ordre des verrous ni sur les deadlocks. Application : verrouillage des comptes avec `order_by("pk")` **[inférence]**.

**16. Django — Constraints.** Faits : `CheckConstraint(condition=...)` (`check` déprécié depuis 5.1) ; `UniqueConstraint(condition=Q(...))` = index unique partiel ; `deferrable=Deferrable.DEFERRED` ; la validation de modèle (`validate()`) est distincte de l'application en base ; les contraintes unique différables sont ignorées sur MySQL/SQLite. Limite : Django ne sait pas déclarer un trigger de contrainte. Application : unicité d'idempotence en `UniqueConstraint`, triggers en `RunSQL`.

**17. Django — RunSQL.** Faits : `sql`, `reverse_sql` (sinon irréversible), `state_operations`, `RunSQL.noop` ; sur PostgreSQL le SQL n'est pas découpé ; ne pas utiliser `BEGIN`/`COMMIT` sauf migrations non atomiques. Application : création des fonctions et triggers dans des migrations versionnées, avec `reverse_sql` explicite.

**18. Hermitage / PostgreSQL (Kleppmann).** Faits lus : tests sur Postgres 9.3.5 ; Read Committed : lost update (P4) et read skew (G-single) **possibles** ; Repeatable Read : P4 et G-single empêchés, G2 (write skew) **possible** ; Serializable : G2 empêché (erreurs de sérialisation). Limites : version très ancienne ; certaines cellules « non testées » ; pas de date de page ; auteur non nommé sur la page elle-même (dépôt `ept/hermitage`, attribution à Kleppmann d'après le nom du dépôt **[mémoire]**). Application : Read Committed seul est insuffisant pour un invariant multi-lignes sans verrou explicite.

## 2. Synthèse triangulée

### 2.1 Équilibre débit/crédit : trigger de contrainte différé vs contrôle applicatif

- Les triggers de contrainte `AFTER ROW ... DEFERRABLE INITIALLY DEFERRED` s'exécutent au COMMIT et doivent lever une exception (doc 3, 11). C'est le seul moyen **en base** d'exprimer « somme des lignes d'une écriture = 0 » après insertion de toutes les lignes (un CHECK ne voit qu'une ligne, doc 11 : CHECK toujours immédiat).
- Piège de concurrence **[inférence]** : le trigger lit les autres lignes de l'écriture avec son instantané ; une transaction concurrente qui ajouterait une ligne à la même écriture ne serait pas visible. Remède : le ledger est append-only et une écriture est insérée **entière dans une seule transaction** (en-tête + lignes) ; interdire par un autre trigger l'ajout de lignes à une écriture déjà « validée » ; ou prendre `pg_advisory_xact_lock(entry_id)` dans le trigger.
- Un trigger de contrainte est exécuté par ligne (doc 3) ; l'évaluation est donc N fois pour N lignes. Pour limiter le coût, **[inférence]** : ne mettre en file que sur la dernière ligne, ou dédoublonner par `entry_id` (la clause `WHEN` est évaluée immédiatement, non différée, doc 3).
- Le contrôle applicatif (Django) reste utile pour des messages d'erreur clairs et un contrôle en amont, mais ne protège pas contre un script SQL, un autre service ou un `bulk_create` mal écrit. Les docs lues sont concordantes : la base est la seule garantie (doc 9 : en Read Committed les règles sont « très difficiles » à imposer sans verrous).
- Approche recommandée : **double barrière** (application + trigger différé) ; l'application ne se substitue jamais au trigger.

### 2.2 Interdire UPDATE/DELETE

- Couches : (a) `REVOKE UPDATE, DELETE, TRUNCATE` pour le rôle applicatif, sans `PUBLIC` ; (b) triggers `BEFORE UPDATE OR DELETE ... FOR EACH ROW` levant une exception, plus trigger `BEFORE TRUNCATE ... FOR EACH STATEMENT` (doc 3 : TRUNCATE seulement au niveau instruction) ; (c) rôle applicatif **non propriétaire** de la table.
- Limites établies par les docs :
  - le propriétaire ne peut pas perdre le droit de modifier/détruire l'objet, et peut se re-accorder ses privilèges (doc 5) ;
  - le propriétaire peut `DISABLE TRIGGER` pour des triggers utilisateur (doc 12) ; il peut aussi `DROP TRIGGER` **[inférence : droit de propriétaire, doc 5]** ;
  - un superutilisateur (ou un rôle avec privilège `SET` sur le paramètre) peut poser `session_replication_role = replica` et faire taire triggers et règles (doc 10), sauf les triggers `ENABLE ALWAYS` (docs 10, 12) ;
  - la RLS est contournée par superutilisateur, `BYPASSRLS` et propriétaire (sauf `FORCE`) et ne couvre pas TRUNCATE (doc 6).
- Les triggers `ENABLE ALWAYS` réduisent la fenêtre mais n'arrêtent pas un propriétaire déterminé.
- **Ce qu'un administrateur DB peut toujours faire** : supprimer/désactiver un trigger, redonner les privilèges, modifier les fichiers de données hors SQL, restaurer une sauvegarde antérieure, réécrire la table. La seule parade est **organisationnelle et cryptographique** : chaîne de hachage par ligne (hash du précédent) et export régulier hors hôte des empreintes / WAL vers un système que l'administrateur DB ne contrôle pas **[inférence ; sources non lues : Cybertec, Crunchy]**.

### 2.3 Idempotence par contrainte unique

- `UNIQUE (source, idempotency_key)` (éventuellement partiel, docs 7, 16) + `INSERT ... ON CONFLICT (...) DO NOTHING RETURNING id` ; si aucune ligne n'est renvoyée, relire la ligne existante (doc 4 : RETURNING ne renvoie que les lignes insérées).
- Le doc 1 met en garde : en Serializable, un `23505` reste possible même après une vérification préalable ; le doc 8 dit qu'il est « parfois » approprié de réessayer un `23505`, mais qu'il peut être **persistant**. Règle **[inférence]** : sur `23505` portant sur la clé d'idempotence, ne pas réessayer aveuglément ; relire la ligne existante et **comparer l'empreinte du contenu** ; mêmes contenus = rejouer la réponse stockée ; contenus différents = erreur 409.
- Modèle d'idempotence « points de reprise » (Brandur) et sémantique Stripe : **[non lu, hôtes refusés]**. Ne pas citer comme sources.
- Django : ne pas attraper `IntegrityError` à l'intérieur d'un `atomic` non isolé par un savepoint (doc 14).

### 2.4 Ordre déterministe des verrous et interblocages

- Doc 2 : verrouiller dans un ordre cohérent ; l'interblocage est détecté, la victime est imprévisible ; `40P01` est réessayable (doc 8).
- Pour un transfert A→B, verrouiller toujours les comptes par identifiant croissant, en **une seule requête** `SELECT ... WHERE id IN (...) ORDER BY id FOR UPDATE` **[inférence : l'ordre d'acquisition d'un `FOR UPDATE` suit l'ordre de sortie, [mémoire]]**. Django : `select_for_update()` (doc 15) combiné à `order_by("pk")` ; `no_key=True` (doc 15) si d'autres tables référencent les comptes par FK, pour ne pas bloquer leurs insertions.
- Doc 9 : `SELECT FOR UPDATE` n'empêche pas à lui seul une mise à jour concurrente après coup ; pour un solde, la ligne de compte est **réellement mise à jour** dans la même transaction.
- Pas de `select_for_update` hors transaction (doc 15 : `TransactionManagementError`).

### 2.5 READ COMMITTED vs SERIALIZABLE pour ce cas

| Critère | READ COMMITTED + verrous explicites | SERIALIZABLE |
|---|---|---|
| Source | docs 1, 2, 9 | docs 1, 8, 9, 18 |
| Garantie | dépend de chaque verrou posé à la main ; Hermitage : P4 et G-single possibles | « aucun autre effort » si tous les écrivains/lecteurs concernés l'utilisent (doc 9) ; G2 empêché (doc 18, sur PG 9.3.5) |
| Coût | blocages, interblocages possibles (ordre) | échecs `40001` à réessayer ; aucun blocage ni interblocage du fait des verrous de prédicat (doc 1) |
| Réplicas | OK | la protection ne s'étend pas au hot standby ni aux réplicas logiques (doc 9) |
| Risque d'oubli | élevé : un oubli de verrou ouvre l'anomalie | élevé aussi : toute transaction à un autre niveau peut contourner, d'où la garde par trigger (doc 9) |

- **Contradiction signalée** : le doc 9 dit que Serializable ne demande « aucun autre effort », mais exige en même temps de contrôler le niveau d'isolation dans des triggers et de réessayer ; et le doc 1 avertit de violations d'unicité possibles. Le « sans effort » est donc un idéal, pas une propriété gratuite.
- **Contradiction/nuance** : le doc 8 recommande de réessayer `40001` « inconditionnellement » mais `23505` avec prudence ; la pratique idempotente exige pourtant de traiter `23505` comme un résultat normal (doc 4).
- Recommandation **[inférence]** : posting d'écriture en READ COMMITTED (défaut) avec : idempotence unique, verrous de comptes ordonnés, trigger différé d'équilibre, retry sur `40P01`. Réserver SERIALIZABLE aux transactions de contrôle global (par exemple clôture de période) **ou** l'adopter partout avec un décorateur de retry et un trigger de garde du niveau. Ne pas mélanger sans garde. Le réglage Django du niveau d'isolation (`OPTIONS["isolation_level"]`) n'a pas été lu dans cette recherche **[mémoire]**, à vérifier dans la doc Django « Databases ».

### 2.6 Verrous consultatifs

- Utiliser **uniquement** les variantes de transaction `pg_advisory_xact_lock` (doc 13) : libérées au COMMIT/ROLLBACK ; le niveau session survit au rollback (doc 2), donc dangereux.
- Clé de verrou : `hashtextextended` ou un couple `(int,int)` (espace de clés distinct du `bigint`, doc 13) ; définir un registre des classes de clés pour éviter les collisions entre usages.
- Piège du doc 2 : ne jamais appeler la fonction de verrouillage dans un `SELECT ... LIMIT` sans sous-requête.
- Pooling de connexions (mode transaction) : **[mémoire, non lu]** les verrous de niveau session y sont dangereux ; un argument de plus pour `xact_`.
- Usage cible : sérialiser l'attribution d'un numéro de séquence comptable sans trou ou la clôture d'une période ; non pour le verrouillage fin des comptes (préférer `FOR UPDATE`).

### 2.7 Reprise après panne

- Une écriture insérée dans une seule transaction est atomique : après crash, soit tout est là soit rien. Aucun état partiel à réparer **[inférence]**.
- Le client rejoue avec la même clé d'idempotence ; le `ON CONFLICT` absorbe le doublon (doc 4).
- Effets de bord (notification, événement) : `transaction.on_commit` (doc 14) n'est pas durable (perdu si le processus meurt entre COMMIT et callback) ; utiliser une **table outbox** insérée dans la même transaction **[inférence]**.
- Transactions préparées (2PC) : une transaction préparée conflictuelle peut bloquer la progression (doc 8) ; éviter `PREPARE TRANSACTION` ou surveiller `pg_prepared_xacts`.
- Migrations : `RunSQL` avec `reverse_sql` explicite, pas de `BEGIN/COMMIT` (doc 17).

### 2.8 Tests de concurrence réalistes

- Django : `TransactionTestCase` (docs 14, 15) ; un `TestCase` n'attrape ni `select_for_update` hors transaction ni les vrais COMMIT (donc pas les triggers différés).
- Scénarios : (1) N threads (une connexion DB par thread, fermer les connexions) postent la même clé d'idempotence : une seule écriture ; (2) transferts croisés A→B et B→A en boucle : zéro `40P01` avec le tri, et réapparition prouvée si on retire le tri (test négatif) ; (3) écriture déséquilibrée : l'erreur survient au COMMIT, pas à l'INSERT ; (4) UPDATE/DELETE/TRUNCATE par le rôle applicatif : refusés ; (5) tests de **limite connue** : propriétaire `DISABLE TRIGGER`, `session_replication_role = replica` par superutilisateur, documentés comme « non protégés » ; (6) `pg_terminate_backend` en pleine transaction : aucune écriture partielle ; (7) Serializable : provoquer un write skew (cf. Hermitage, doc 18) et vérifier `40001` plus retry ; (8) vérification du niveau d'isolation par le trigger de garde.
- Exécuter sur PostgreSQL 16 **et** 17, avec la même image que la production.

## 3. Contradictions et zones d'incertitude

1. Doc 9 « aucun autre effort » vs docs 1/8/9 (retry, garde du niveau, unicité) : voir 2.5.
2. Doc 8 : réessayer `23505` parfois, vs besoin d'idempotence de le traiter comme résultat normal : voir 2.3.
3. Doc 14 (Django) recommande d'attraper les erreurs hors de l'`atomic` ; la logique de retry PG (doc 8) impose de rejouer la transaction complète : le décorateur de retry doit donc **envelopper** `atomic`, jamais l'inverse.
4. Doc 18 (Hermitage) date de PG 9.3.5 : les résultats Serializable (SSI) sont pertinents mais **non revérifiés sur PG 16/17** ; Jepsen sur PG 12.3 **non lu** (hôte refusé).
5. La désactivabilité d'un `CONSTRAINT TRIGGER` utilisateur par le propriétaire n'est pas explicitée (doc 12) : à tester.

## 4. Recommandations concrètes

1. Rôles : `nevarys_owner` (migrations, propriétaire) distinct de `nevarys_app` (INSERT/SELECT uniquement sur les tables ledger, pas de TRUNCATE, pas de propriété). `REVOKE ALL ... FROM PUBLIC`.
2. Triggers : `BEFORE UPDATE/DELETE` et `BEFORE TRUNCATE` levant une exception ; les déclarer `ENABLE ALWAYS`.
3. Trigger de contrainte `DEFERRABLE INITIALLY DEFERRED` pour Σ débit = Σ crédit par écriture, plus `CHECK` de signe/montant, plus `UniqueConstraint` d'idempotence ; migrations `RunSQL` avec `reverse_sql`.
4. Service `post_entry` : décorateur de retry (`40001`, `40P01`, borné, avec jitter) **autour** de `transaction.atomic()` ; verrous de comptes triés ; `INSERT ... ON CONFLICT DO NOTHING RETURNING` ; comparaison d'empreinte en cas de rejeu.
5. Verrous consultatifs : seulement `pg_advisory_xact_lock`, registre de clés.
6. Outbox pour les effets externes ; `on_commit` seulement pour des effets non critiques.
7. Détection de falsification : chaîne de hachage + export hors hôte des empreintes ; alerte sur toute DDL touchant les tables ledger (event triggers **[non lu, à étudier]**).
8. Suite de tests de la section 2.8 en CI sur PG 16 et 17.

## 5. Limites : ce qu'un administrateur DB peut toujours faire

- Superutilisateur : désactiver ou supprimer triggers, `session_replication_role = replica`, `BYPASSRLS`, modifier le catalogue, redonner tous les droits.
- Propriétaire : `DISABLE TRIGGER`, `DROP TRIGGER`, `ALTER TABLE`, `TRUNCATE`, se re-accorder les privilèges (doc 5).
- Accès au système de fichiers / sauvegardes : réécriture hors SQL.
- Aucun mécanisme interne à PostgreSQL ne rend un ledger infalsifiable face à un administrateur ; seules la séparation des rôles, la chaîne de hachage et l'ancrage externe rendent la falsification **détectable**.

## 6. À lire ultérieurement (hôtes refusés)

brandur.org (idempotency keys), stripe.com/blog/idempotency, martin.kleppmann.com (Hermitage, puis DDIA chap. 7), jepsen.io/analyses/postgresql-12.3, cybertec-postgresql.com, crunchydata.com, wiki.postgresql.org/wiki/Serializable. Autoriser ces hôtes puis relancer R9.
