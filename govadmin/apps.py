from django.apps import AppConfig


class GovAdminConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "govadmin"
    verbose_name = "Government admin"

    def ready(self):
        # Django's default admin autodiscovery is off (SimpleAdminConfig), so
        # import every app's admin.py here; they register onto government_admin.
        from django.utils.module_loading import autodiscover_modules

        from govadmin.sites import government_admin

        autodiscover_modules("admin", register_to=government_admin)
