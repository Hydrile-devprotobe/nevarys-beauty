"""Protections PostgreSQL du sous-ledger (append-only, équilibre différé, immutabilité des règles approuvées).

Limites documentées : le propriétaire des tables ou un superutilisateur peut toujours désactiver un trigger ou
modifier les données ; ces protections empêchent les erreurs et les écritures applicatives, pas un administrateur.
"""

SQL_INSTALLER = r"""
CREATE OR REPLACE FUNCTION commissions_refuser_modification() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'ledger append-only : % interdit sur %', TG_OP, TG_TABLE_NAME
        USING ERRCODE = 'integrity_constraint_violation';
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION commissions_refuser_vidage() RETURNS trigger AS $$
BEGIN
    IF coalesce(current_setting('nevarys.vidage_test_autorise', true), '') = 'oui' THEN
        RETURN NULL;
    END IF;
    RAISE EXCEPTION 'ledger append-only : TRUNCATE interdit sur %', TG_TABLE_NAME
        USING ERRCODE = 'integrity_constraint_violation';
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION commissions_ecriture_marquer_transaction() RETURNS trigger AS $$
BEGIN
    NEW.transaction_id := txid_current();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION commissions_ligne_meme_transaction() RETURNS trigger AS $$
DECLARE
    tx bigint;
BEGIN
    SELECT transaction_id INTO tx FROM commissions_ecriture WHERE id = NEW.ecriture_id;
    IF tx IS DISTINCT FROM txid_current() THEN
        RAISE EXCEPTION 'ledger : une ligne ne peut être ajoutée qu''avec son écriture (écriture %)', NEW.ecriture_id
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION commissions_verifier_equilibre() RETURNS trigger AS $$
DECLARE
    nb integer;
    desequilibre integer;
BEGIN
    SELECT count(*) INTO nb FROM commissions_ligneecriture WHERE ecriture_id = NEW.ecriture_id;
    IF nb < 2 THEN
        RAISE EXCEPTION 'ledger : écriture % avec moins de deux lignes', NEW.ecriture_id
            USING ERRCODE = 'check_violation';
    END IF;
    SELECT count(*) INTO desequilibre FROM (
        SELECT devise
        FROM commissions_ligneecriture
        WHERE ecriture_id = NEW.ecriture_id
        GROUP BY devise
        HAVING sum(CASE WHEN sens = 'debit' THEN montant ELSE -montant END) <> 0
    ) d;
    IF desequilibre > 0 THEN
        RAISE EXCEPTION 'ledger : écriture % déséquilibrée (débits ≠ crédits)', NEW.ecriture_id
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION commissions_ecriture_avec_lignes() RETURNS trigger AS $$
BEGIN
    IF (SELECT count(*) FROM commissions_ligneecriture WHERE ecriture_id = NEW.id) < 2 THEN
        RAISE EXCEPTION 'ledger : écriture % sans lignes équilibrées', NEW.id USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION commissions_regle_immuable() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.statut <> 'brouillon' THEN
            RAISE EXCEPTION 'règle de commission % : suppression interdite après proposition approuvée', OLD.version
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        RETURN OLD;
    END IF;
    IF OLD.statut <> 'brouillon' AND (
        NEW.version, NEW.taux_pour_dix_mille, NEW.inclure_livraison, NEW.base_hors_taxes, NEW.exclure_carte_cadeau,
        NEW.plafond_par_vente, NEW.delai_validation_jours, NEW.arrondi, NEW.effet_le, NEW.proposee_par_id,
        NEW.approuvee_par_id, NEW.approuvee_le
    ) IS DISTINCT FROM (
        OLD.version, OLD.taux_pour_dix_mille, OLD.inclure_livraison, OLD.base_hors_taxes, OLD.exclure_carte_cadeau,
        OLD.plafond_par_vente, OLD.delai_validation_jours, OLD.arrondi, OLD.effet_le, OLD.proposee_par_id,
        OLD.approuvee_par_id, OLD.approuvee_le
    ) THEN
        RAISE EXCEPTION 'règle de commission % : paramètres immuables après approbation (nouvelle version requise)',
            OLD.version USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF OLD.statut = 'retiree' AND NEW.statut <> 'retiree' THEN
        RAISE EXCEPTION 'règle de commission % : une règle retirée ne revient pas', OLD.version
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF OLD.statut = 'approuvee' AND NEW.statut NOT IN ('approuvee', 'retiree') THEN
        RAISE EXCEPTION 'règle de commission % : transition interdite', OLD.version
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER commissions_ecriture_append_only BEFORE UPDATE OR DELETE ON commissions_ecriture
    FOR EACH ROW EXECUTE FUNCTION commissions_refuser_modification();
CREATE TRIGGER commissions_ligne_append_only BEFORE UPDATE OR DELETE ON commissions_ligneecriture
    FOR EACH ROW EXECUTE FUNCTION commissions_refuser_modification();
CREATE TRIGGER commissions_historique_append_only BEFORE UPDATE OR DELETE ON commissions_historiquecommission
    FOR EACH ROW EXECUTE FUNCTION commissions_refuser_modification();
CREATE TRIGGER commissions_ecriture_sans_vidage BEFORE TRUNCATE ON commissions_ecriture
    FOR EACH STATEMENT EXECUTE FUNCTION commissions_refuser_vidage();
CREATE TRIGGER commissions_ligne_sans_vidage BEFORE TRUNCATE ON commissions_ligneecriture
    FOR EACH STATEMENT EXECUTE FUNCTION commissions_refuser_vidage();
CREATE TRIGGER commissions_historique_sans_vidage BEFORE TRUNCATE ON commissions_historiquecommission
    FOR EACH STATEMENT EXECUTE FUNCTION commissions_refuser_vidage();
CREATE TRIGGER commissions_ecriture_transaction BEFORE INSERT ON commissions_ecriture
    FOR EACH ROW EXECUTE FUNCTION commissions_ecriture_marquer_transaction();
CREATE TRIGGER commissions_ligne_transaction BEFORE INSERT ON commissions_ligneecriture
    FOR EACH ROW EXECUTE FUNCTION commissions_ligne_meme_transaction();
CREATE CONSTRAINT TRIGGER commissions_equilibre AFTER INSERT ON commissions_ligneecriture
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION commissions_verifier_equilibre();
CREATE CONSTRAINT TRIGGER commissions_ecriture_complete AFTER INSERT ON commissions_ecriture
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION commissions_ecriture_avec_lignes();
CREATE TRIGGER commissions_regle_immuable BEFORE UPDATE OR DELETE ON commissions_reglecommission
    FOR EACH ROW EXECUTE FUNCTION commissions_regle_immuable();
"""

SQL_DESINSTALLER = r"""
DROP TRIGGER IF EXISTS commissions_regle_immuable ON commissions_reglecommission;
DROP TRIGGER IF EXISTS commissions_ecriture_complete ON commissions_ecriture;
DROP TRIGGER IF EXISTS commissions_equilibre ON commissions_ligneecriture;
DROP TRIGGER IF EXISTS commissions_ligne_transaction ON commissions_ligneecriture;
DROP TRIGGER IF EXISTS commissions_ecriture_transaction ON commissions_ecriture;
DROP TRIGGER IF EXISTS commissions_historique_sans_vidage ON commissions_historiquecommission;
DROP TRIGGER IF EXISTS commissions_ligne_sans_vidage ON commissions_ligneecriture;
DROP TRIGGER IF EXISTS commissions_ecriture_sans_vidage ON commissions_ecriture;
DROP TRIGGER IF EXISTS commissions_historique_append_only ON commissions_historiquecommission;
DROP TRIGGER IF EXISTS commissions_ligne_append_only ON commissions_ligneecriture;
DROP TRIGGER IF EXISTS commissions_ecriture_append_only ON commissions_ecriture;
DROP FUNCTION IF EXISTS commissions_regle_immuable();
DROP FUNCTION IF EXISTS commissions_ecriture_avec_lignes();
DROP FUNCTION IF EXISTS commissions_verifier_equilibre();
DROP FUNCTION IF EXISTS commissions_ligne_meme_transaction();
DROP FUNCTION IF EXISTS commissions_ecriture_marquer_transaction();
DROP FUNCTION IF EXISTS commissions_refuser_vidage();
DROP FUNCTION IF EXISTS commissions_refuser_modification();
"""


def autoriser_vidage_de_test(sender, connection, **kwargs):
    """NEVARYS_ENV=test uniquement (voir apps.py) : permet au moteur de tests de vider les tables entre deux tests."""
    if connection.vendor == "postgresql":
        with connection.cursor() as curseur:
            curseur.execute("SET nevarys.vidage_test_autorise = 'oui'")


def verifier_equilibre_maintenant(connection):
    """Force l'exécution des contrôles différés à ce point (sinon ils ont lieu au COMMIT), puis les rediffère."""
    with connection.cursor() as curseur:
        curseur.execute("SET CONSTRAINTS commissions_equilibre, commissions_ecriture_complete IMMEDIATE")
        curseur.execute("SET CONSTRAINTS commissions_equilibre, commissions_ecriture_complete DEFERRED")
