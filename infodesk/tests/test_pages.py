from home.models import HomePage
from infodesk.models import ContentPage


def test_content_page_allowed_under_homepage():
    assert ContentPage in HomePage.allowed_subpage_models()
    assert HomePage in ContentPage.allowed_parent_page_models()


def test_static_page_under_homepage_renders(client, db):
    home = HomePage.objects.get()
    page = ContentPage(title="Terms of use", slug="terms-of-use")
    home.add_child(instance=page)
    page.save_revision().publish()

    response = client.get(page.url)
    assert response.status_code == 200
    assert "Terms of use" in response.content.decode()

