"""The government admin portal: citizens and accounts.

A dedicated ``AdminSite``, separate from both the Wagtail CMS admin and Django's
default admin site (which is not routed at all). Only active staff users holding
``govadmin.access_government_admin`` may enter. Apps register their models here
with ``@admin.register(Model, site=government_admin)`` in their admin.py.
"""

from django.contrib import admin

from kmstca.access import can_access_government_admin


class GovernmentAdminSite(admin.AdminSite):
    site_header = "Kmstaimar Kasnanīs — Government administration"
    site_title = "Government administration"
    index_title = "Citizens and accounts"
    enable_nav_sidebar = True

    def has_permission(self, request):
        return can_access_government_admin(request.user)

    def get_app_list(self, request, app_label=None):
        app_list = super().get_app_list(request, app_label)
        for app in app_list:
            if app["app_label"] == "kmstca":  # the User model
                app["name"] = "Accounts"
        return app_list


government_admin = GovernmentAdminSite(name="government_admin")
