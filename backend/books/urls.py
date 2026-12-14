from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import GenreListView, ListingViewSet

router = DefaultRouter()
router.register("listings", ListingViewSet, basename="listing")

urlpatterns = [
    path("genres/", GenreListView.as_view(), name="genres"),
    path("", include(router.urls)),
]
