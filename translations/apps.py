from pathlib import Path

from django.apps import AppConfig


class TranslationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "translations"

    def ready(self):
        from rosetta.signals import post_save

        post_save.connect(reload_catalogues, dispatch_uid="reload_catalogues")


def reload_catalogues(**kwargs):
    """Make this process re-read the compiled catalogues after an edit.

    Django loads them once, so edits would otherwise only show after a restart.
    This is the reset runserver does when a .mo file changes. It only reaches the
    current process: running more than one gunicorn worker needs another signal.
    """
    from django.utils.translation.reloader import translation_file_changed

    translation_file_changed(sender=None, file_path=Path("django.mo"))
