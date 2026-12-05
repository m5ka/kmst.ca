from django.db import models


class GovernmentAdminAccess(models.Model):
    """Holder for the portal's access permission. Has no table."""

    class Meta:
        managed = False
        default_permissions = ()
        permissions = [
            ("access_government_admin", "Can access the government admin portal")
        ]
