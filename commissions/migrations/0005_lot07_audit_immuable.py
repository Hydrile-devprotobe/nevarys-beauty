"""LOT 07 : le journal d'audit (operations_auditevent) devient append-only (déclencheurs, additif).

UPDATE (hors détachement de l'acteur à la suppression de son compte) et TRUNCATE sont refusés. DELETE n'est admis qu'à travers la procédure de rétention, séparée de l'application :
exécutée par le propriétaire seulement (le rôle applicatif n'a ni DELETE ni TRUNCATE sur la table), avec le réglage de
session `nevarys.retention_audit = 'oui'`, posé par la décision écrite du propriétaire. La durée de conservation est
une décision juridique NON prise (aucune durée en dur)."""

from django.db import migrations

from commissions.garde_migration import GARDE

SQL = r"""
CREATE OR REPLACE FUNCTION operations_audit_refuser() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' AND coalesce(current_setting('nevarys.retention_audit', true), '') = 'oui' THEN
        RETURN OLD;
    END IF;
    -- Seule modification admise : la suppression d'un compte d'équipe détache l'acteur (clé SET NULL) ; le libellé
    -- de l'acteur, l'action, la cible, les détails et l'horodatage restent intacts.
    IF TG_OP = 'UPDATE' AND NEW.acteur_id IS NULL AND OLD.acteur_id IS NOT NULL
       AND (NEW.id, NEW.cree_le, NEW.acteur_libelle, NEW.action, NEW.cible_type, NEW.cible_id, NEW.details::text)
           IS NOT DISTINCT FROM
           (OLD.id, OLD.cree_le, OLD.acteur_libelle, OLD.action, OLD.cible_type, OLD.cible_id, OLD.details::text) THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'journal d''audit append-only : % interdit sur %', TG_OP, TG_TABLE_NAME
        USING ERRCODE = 'integrity_constraint_violation';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER operations_audit_append_only BEFORE UPDATE OR DELETE ON operations_auditevent
    FOR EACH ROW EXECUTE FUNCTION operations_audit_refuser();
CREATE TRIGGER operations_audit_sans_vidage BEFORE TRUNCATE ON operations_auditevent
    FOR EACH STATEMENT EXECUTE FUNCTION commissions_refuser_vidage();
"""
SQL_DESINSTALLER = r"""
DROP TRIGGER IF EXISTS operations_audit_sans_vidage ON operations_auditevent;
DROP TRIGGER IF EXISTS operations_audit_append_only ON operations_auditevent;
DROP FUNCTION IF EXISTS operations_audit_refuser();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("commissions", "0004_lot06_compte_immuable"),
        ("operations", "0024_lot05_commissions"),
    ]
    operations = [migrations.RunSQL(SQL, reverse_sql=SQL_DESINSTALLER), GARDE]
