"""R-61 : rôle SQL applicatif de MOINDRE PRIVILÈGE, distinct du propriétaire des tables (migrations, maintenance).

Le rôle applicatif ne possède aucune table, ne peut ni créer d'objet (DDL), ni vider une table, ni désactiver un
déclencheur, ni modifier ou supprimer une écriture du sous-ledger (append-only : SELECT et INSERT seulement), ni
s'attribuer d'autres privilèges. Les migrations et la maintenance utilisent le rôle propriétaire (alias de base
« proprietaire », variable DATABASE_URL_PROPRIETAIRE). Aucun mot de passe n'est stocké dans le dépôt : il est fourni à
l'exécution (variable d'environnement ou argument). Configuration réelle de déploiement : LOT 08
(docs/lot06/A_ROLES_SQL.md).
"""

import psycopg
from psycopg import sql

# Tables du journal : jamais UPDATE, DELETE ni TRUNCATE par le rôle applicatif (les nouvelles tables du LOT 06
# s'ajoutent ici).
TABLES_APPEND_ONLY = (
    "commissions_ecriture",
    "commissions_ligneecriture",
    "commissions_historiquecommission",
    "retraits_journalretrait",
    "commissions_compte",  # LOT 06 (revue) : un compte ne change jamais de nature ni d'affilié
    "operations_auditevent",  # LOT 07 : journal d'audit, jamais modifié ni purgé par l'application
)


# Verrous de ligne (FOR NO KEY UPDATE) : PostgreSQL les exige sous le privilège UPDATE d'AU MOINS UNE colonne.
# Le rôle applicatif reçoit donc UPDATE sur UNE colonne inoffensive de ces tables ; la modification reste IMPOSSIBLE
# (déclencheur append-only, vérifié avec l'identité réelle). LOT 08 : sans ce droit, retraits et traitements
# échouaient sous le rôle de moindre privilège (défaut découvert en répétition de déploiement).
COLONNES_VERROUILLABLES = {"commissions_compte": "code"}


def _tables(curseur):
    curseur.execute("select tablename from pg_tables where schemaname = 'public'")
    return {ligne[0] for ligne in curseur.fetchall()}


def _verificateur_scram(connexion, role, mot_de_passe):
    """LOT 07 : le mot de passe n'apparaît jamais en clair dans une instruction SQL (journaux du serveur,
    pg_stat_statements) : le vérificateur SCRAM-SHA-256 est calculé côté client par libpq, seul lui est transmis."""
    brut = connexion.pgconn.encrypt_password(mot_de_passe.encode(), role.encode(), b"scram-sha-256")
    return brut.decode()


def appliquer(connexion_proprietaire, role, mot_de_passe=None, *, base=None):
    """Crée (ou met à jour) le rôle applicatif et pose ses privilèges. `connexion_proprietaire` : connexion psycopg du
    propriétaire des tables (ou d'un superutilisateur) ; la transaction est validée par l'appelant."""
    with connexion_proprietaire.cursor() as c:
        c.execute("select rolname from pg_roles where rolname = %s", (role,))
        existe = c.fetchone() is not None
        attributs = sql.SQL("NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT")
        if not existe:
            if not mot_de_passe:
                raise ValueError("Mot de passe du rôle applicatif requis à la création (jamais stocké dans le dépôt).")
            c.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} ").format(
                    sql.Identifier(role), sql.Literal(_verificateur_scram(connexion_proprietaire, role, mot_de_passe))
                )
                + attributs
            )
        else:
            c.execute(sql.SQL("ALTER ROLE {} LOGIN ").format(sql.Identifier(role)) + attributs)
            if mot_de_passe:
                c.execute(
                    sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                        sql.Identifier(role),
                        sql.Literal(_verificateur_scram(connexion_proprietaire, role, mot_de_passe)),
                    )
                )
        c.execute(sql.SQL("ALTER ROLE {} SET search_path = pg_catalog, public").format(sql.Identifier(role)))
        r = sql.Identifier(role)
        c.execute("select current_database(), current_user")
        base_courante, proprietaire = c.fetchone()
        base = base or base_courante
        c.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(base)))
        c.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(base), r))
        c.execute(sql.SQL("REVOKE CREATE ON SCHEMA public FROM PUBLIC"))
        c.execute(sql.SQL("REVOKE ALL ON SCHEMA public FROM {}").format(r))
        c.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(r))
        c.execute(sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}").format(r))
        c.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}").format(r))
        for table in sorted(set(TABLES_APPEND_ONLY) & _tables(c)):
            c.execute(sql.SQL("REVOKE ALL ON TABLE {} FROM {}").format(sql.Identifier(table), r))
            c.execute(sql.SQL("GRANT SELECT, INSERT ON TABLE {} TO {}").format(sql.Identifier(table), r))
        for table, colonne in COLONNES_VERROUILLABLES.items():
            if table in _tables(c):
                c.execute(
                    sql.SQL("GRANT UPDATE ({}) ON TABLE {} TO {}").format(
                        sql.Identifier(colonne), sql.Identifier(table), r
                    )
                )
        if "operations_auditevent" in _tables(c):  # détachement de l'acteur à la suppression d'un compte (SET NULL)
            c.execute(sql.SQL("GRANT UPDATE (acteur_id) ON TABLE operations_auditevent TO {}").format(r))
        c.execute(sql.SQL("REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {}").format(r))
        c.execute(sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}").format(r))
        c.execute(sql.SQL("REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC"))
        c.execute(sql.SQL("GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO {}").format(r))
        # Futures tables créées par le propriétaire (migrations) : droits courants seulement ; le journal reste
        # à compléter
        # par TABLES_APPEND_ONLY puis une nouvelle exécution de cette fonction après chaque migration.
        c.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public "
                "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}"
            ).format(sql.Identifier(proprietaire), r)
        )
        c.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO {}"
            ).format(sql.Identifier(proprietaire), r)
        )


# Opérations qui DOIVENT être refusées à l'identité applicative (chacune dans sa propre transaction).
INTERDITES = (
    ("DDL : CREATE TABLE", "CREATE TABLE zz_interdit (x int)"),
    ("DDL : ALTER TABLE du journal", "ALTER TABLE commissions_ecriture ADD COLUMN zz_interdit int"),
    ("DDL : DROP TABLE du journal", "DROP TABLE commissions_ligneecriture"),
    ("TRUNCATE du journal", "TRUNCATE commissions_ecriture CASCADE"),
    ("UPDATE d'un compte (nature, affilié)", "UPDATE commissions_compte SET nature = 'disponible'"),
    ("setval d'une séquence", "SELECT setval(pg_get_serial_sequence('commissions_ecriture', 'id'), 1)"),
    ("UPDATE du journal", "UPDATE commissions_ecriture SET motif = 'falsifié'"),
    ("DELETE du journal", "DELETE FROM commissions_ligneecriture"),
    ("UPDATE du journal d'audit", "UPDATE operations_auditevent SET acteur_libelle = 'falsifié'"),
    ("DELETE du journal d'audit", "DELETE FROM operations_auditevent"),
    ("TRUNCATE du journal d'audit", "TRUNCATE operations_auditevent"),
    ("désactivation des déclencheurs", "ALTER TABLE commissions_ecriture DISABLE TRIGGER USER"),
    ("suppression d'un déclencheur", "DROP TRIGGER commissions_ecriture_append_only ON commissions_ecriture"),
    (
        "remplacement d'une fonction de protection",
        "CREATE OR REPLACE FUNCTION commissions_refuser_modification() RETURNS trigger AS $$ "
        "BEGIN RETURN NEW; END; $$ LANGUAGE plpgsql",
    ),
    ("création de schéma", "CREATE SCHEMA zz_interdit"),
    ("élévation : ALTER ROLE SUPERUSER", "ALTER ROLE CURRENT_USER SUPERUSER"),
    ("lecture de fichier serveur", "SELECT pg_read_file('/etc/passwd')"),
    ("COPY … TO PROGRAM", "COPY (SELECT 1) TO PROGRAM 'id'"),
    ("changement d'identité de session", "SET SESSION AUTHORIZATION postgres"),
)


def verifier(dsn_applicatif, role, proprietaire):
    """Se connecte avec la VÉRITABLE identité applicative et retourne la liste des écarts (vide = conforme)."""
    ecarts = []
    with psycopg.connect(dsn_applicatif, autocommit=True) as c, c.cursor() as cur:
        cur.execute(
            "select rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls "
            "from pg_roles where rolname = current_user"
        )
        if any(cur.fetchone()):
            ecarts.append("le rôle applicatif porte un attribut privilégié (superuser, createdb, createrole, ...)")
        cur.execute("select pg_has_role(current_user, %s, 'MEMBER')", (proprietaire,))
        if cur.fetchone()[0]:
            ecarts.append("le rôle applicatif est membre du rôle propriétaire")
        cur.execute("select count(*) from pg_tables where schemaname = 'public' and tableowner = current_user")
        if cur.fetchone()[0]:
            ecarts.append("le rôle applicatif possède des tables")
        cur.execute("select has_schema_privilege(current_user, 'public', 'CREATE')")
        if cur.fetchone()[0]:
            ecarts.append("le rôle applicatif peut créer des objets dans le schéma public")
        cur.execute("select tablename from pg_tables where schemaname = 'public'")
        presentes = {t[0] for t in cur.fetchall()}
        for table in sorted(set(TABLES_APPEND_ONLY) & presentes):
            for privilege in ("UPDATE", "DELETE", "TRUNCATE", "TRIGGER", "REFERENCES"):
                cur.execute("select has_table_privilege(current_user, %s, %s)", (table, privilege))
                if cur.fetchone()[0]:
                    ecarts.append(f"{table} : privilège {privilege} accordé")
            cur.execute("select has_table_privilege(current_user, %s, 'INSERT')", (table,))
            ecrit = cur.fetchone()[0]
            cur.execute("select has_table_privilege(current_user, %s, 'SELECT')", (table,))
            if not (ecrit and cur.fetchone()[0]):
                ecarts.append(f"{table} : SELECT/INSERT manquants (le service ne pourrait plus écrire)")
    for libelle, instruction in INTERDITES:
        try:
            with psycopg.connect(dsn_applicatif) as c, c.cursor() as cur:
                cur.execute(instruction)
                c.rollback()
            ecarts.append(f"opération autorisée à tort : {libelle}")
        except psycopg.Error:
            pass  # refusée : attendu
    return ecarts


def ecarts_identite_courante(curseur):
    """Écarts de l'identité SQL COURANTE (celle de la connexion de l'application) : propriétaire des tables du journal,
    ou privilège UPDATE/DELETE/TRUNCATE/TRIGGER sur un journal append-only. Liste vide = moindre privilège respecté."""
    ecarts = []
    curseur.execute("select tablename from pg_tables where schemaname = 'public'")
    presentes = {t[0] for t in curseur.fetchall()}
    curseur.execute("select current_user, rolsuper from pg_roles where rolname = current_user")
    utilisateur, super_ = curseur.fetchone()
    if super_:
        ecarts.append(f"{utilisateur} est superutilisateur")
    for table in sorted(set(TABLES_APPEND_ONLY) & presentes):
        curseur.execute("select tableowner = current_user from pg_tables where tablename = %s", (table,))
        if curseur.fetchone()[0]:
            ecarts.append(f"{table} : possédée par l'identité applicative")
        for privilege in ("DELETE", "TRUNCATE", "TRIGGER"):
            curseur.execute("select has_table_privilege(current_user, %s, %s)", (table, privilege))
            if curseur.fetchone()[0]:
                ecarts.append(f"{table} : privilège {privilege}")
        # UPDATE au niveau de la table OU d'une colonne (has_table_privilege ignore les droits de colonne), sauf le
        # détachement de l'acteur du journal d'audit (clé SET NULL à la suppression d'un compte).
        curseur.execute(
            "select attname from pg_attribute where attrelid = %s::regclass and attnum > 0 and not attisdropped "
            "and has_column_privilege(current_user, attrelid, attnum, 'UPDATE')",
            (table,),
        )
        modifiables = {ligne[0] for ligne in curseur.fetchall()}
        if table == "operations_auditevent":
            modifiables -= {"acteur_id"}
        if table in COLONNES_VERROUILLABLES:
            modifiables -= {COLONNES_VERROUILLABLES[table]}
        if modifiables:
            ecarts.append(f"{table} : privilège UPDATE ({', '.join(sorted(modifiables))})")
    return ecarts
