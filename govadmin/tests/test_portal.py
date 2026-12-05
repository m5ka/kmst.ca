def test_portal_uses_kmstca_theme(client, db, settings):
    """govadmin's admin/base_site.html must win over Django's (app order)."""
    response = client.get(f"/{settings.GOV_ADMIN_PATH}/login/")
    assert response.status_code == 200
    assert "govadmin/css/government_admin.css" in response.content.decode()


def test_letters_template_exists():
    from django.template.loader import get_template

    get_template("citizenship/admin/registration_letters.html")
