
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static


urlpatterns = [
    # BeiShamba application
    path("", include("marketplace.urls")),

    # Django administration
    path("admin/", admin.site.urls),

    # Google authentication and account URLs
    path("accounts/", include("allauth.urls")),

    # Kiswahili / English language switching
    path("i18n/", include("django.conf.urls.i18n")),
]


if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
