from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from users.views import PublicProfileView


def health(request):
    return JsonResponse({"status": "ok", "app": "BookBazz"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/auth/", include("users.urls")),
    path("api/users/<int:pk>/", PublicProfileView.as_view(), name="public-profile"),
    path("api/", include("books.urls")),
    path("api/", include("chat.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
