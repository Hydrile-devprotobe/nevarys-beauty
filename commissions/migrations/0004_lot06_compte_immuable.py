"""LOT 06 (revue) : un compte du sous-ledger ne change jamais de nature ni d'affilié (déclencheurs, additif)."""

from django.db import migrations

from commissions.garde_migration import GARDE

SQL = r"""
CREATE TRIGGER commissions_compte_append_only BEFORE UPDATE OR DELETE ON commissions_compte
    FOR EACH ROW EXECUTE FUNCTION commissions_refuser_modification();
CREATE TRIGGER commissions_compte_sans_vidage BEFORE TRUNCATE ON commissions_compte
    FOR EACH STATEMENT EXECUTE FUNCTION commissions_refuser_vidage();
"""
SQL_DESINSTALLER = r"""
DROP TRIGGER IF EXISTS commissions_compte_sans_vidage ON commissions_compte;
DROP TRIGGER IF EXISTS commissions_compte_append_only ON commissions_compte;
"""


class Migration(migrations.Migration):
    dependencies = [("commissions", "0003_lot06_activation_retraits")]
    operations = [migrations.RunSQL(SQL, reverse_sql=SQL_DESINSTALLER), GARDE]
