from django.db import models


class TranslationAccess(models.Model):
    """Holder for the translation editor's access permission. Has no table."""

    class Meta:
        managed = False
        default_permissions = ()
        permissions = [("edit_translations", "Can edit website translations")]
