from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import GenreListView, ListingViewSet, StatsView

router = DefaultRouter()
router.register("listings", ListingViewSet, basename="listing")

urlpatterns = [
    path("genres/", GenreListView.as_view(), name="genres"),
    path("profile/stats/", StatsView.as_view(), name="profile-stats"),
    path("", include(router.urls)),
]
