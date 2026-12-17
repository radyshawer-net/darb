"""
Creates the small PostgreSQL table that stores the rate-limit counters (settings.CACHES uses the
database as a cache, so the counters are shared by every Gunicorn worker).

Why a migration: the one command everybody already runs, `python manage.py migrate`, is then enough.
Without this, the first rate-limited request on a fresh server crashes with
"relation darb_cache does not exist" until somebody remembers `createcachetable`.
The command is safe to run twice: it skips a table that already exists.
"""
from django.core.management import call_command
from django.db import migrations


def create_cache_table(apps, schema_editor):
    call_command("createcachetable", database=schema_editor.connection.alias, verbosity=0)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]

    operations = [migrations.RunPython(create_cache_table, migrations.RunPython.noop)]
