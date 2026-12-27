"""Who may enter each admin portal.

Shared by the portals themselves, the guard middleware and any page that wants
to link to a portal only when the user can actually use it.
"""


def can_access_cms_admin(user) -> bool:
    return user.is_active and (
        user.is_superuser or user.has_perm("wagtailadmin.access_admin")
    )


def can_access_government_admin(user) -> bool:
    return (
        user.is_active
        and user.is_staff
        and user.has_perm("govadmin.access_government_admin")
    )


def can_edit_translations(user) -> bool:
    return can_access_cms_admin(user) and user.has_perm(
        "translations.edit_translations"
    )
