from django.conf import settings
from django.urls import include, path
from wagtail import urls as wagtail_urls
from wagtail.admin import urls as wagtailadmin_urls
from wagtail.documents import urls as wagtaildocs_urls

from govadmin.sites import government_admin
from search import views as search_views

# Django's default admin site is intentionally not routed.
urlpatterns = [
    path(f"{settings.CMS_ADMIN_PATH}/", include(wagtailadmin_urls)),
    path(f"{settings.GOV_ADMIN_PATH}/", government_admin.urls),
    path("samitis/", include("citizenship.urls")),
    path("documents/", include(wagtaildocs_urls)),
    path("sagitis/", search_views.search, name="search"),
]

if settings.DEBUG:
    from django.conf.urls.static import static
    from django.contrib.staticfiles.urls import staticfiles_urlpatterns

    # Serve static and media files in development
    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns = urlpatterns + [path("", include(wagtail_urls))]
