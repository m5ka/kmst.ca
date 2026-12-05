"""Relabel Wagtail's default content locale from "en" to "x-wadgaris".

Wagtail finds the default Locale by LANGUAGE_CODE, which is now "x-wadgaris".
Existing sites created their Locale as "en"; this renames it in place so every
page keeps its locale. Fresh databases already get "x-wadgaris" and are left
untouched.
"""

from django.db import migrations

OLD, NEW = "en", "x-wadgaris"


def relabel(apps, old, new):
    Locale = apps.get_model("wagtailcore", "Locale")
    if not Locale.objects.filter(language_code=new).exists():
        Locale.objects.filter(language_code=old).update(language_code=new)


def forwards(apps, schema_editor):
    relabel(apps, OLD, NEW)


def backwards(apps, schema_editor):
    relabel(apps, NEW, OLD)


class Migration(migrations.Migration):
    dependencies = [
        ("kmstca", "0009_sitesettings_subtitle"),
        ("wagtailcore", "0097_baselogentry_uuid_action_timestamp_indexes"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
