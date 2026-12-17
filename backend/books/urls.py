from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AlertDismissView,
    AlertListView,
    AlertReadView,
    CoverSearchView,
    GenreListView,
    InsightsView,
    IsbnLookupView,
    ListingViewSet,
    MarketView,
    StatsView,
    UserLibraryView,
)

router = DefaultRouter()
router.register("listings", ListingViewSet, basename="listing")

urlpatterns = [
    path("genres/", GenreListView.as_view(), name="genres"),
    path("covers/search/", CoverSearchView.as_view(), name="cover-search"),
    path("profile/stats/", StatsView.as_view(), name="profile-stats"),
    path("profile/insights/", InsightsView.as_view(), name="profile-insights"),
    path("market/", MarketView.as_view(), name="market"),
    path("alerts/", AlertListView.as_view(), name="alerts"),
    path("alerts/read/", AlertReadView.as_view(), name="alerts-read"),
    path("alerts/<int:pk>/", AlertDismissView.as_view(), name="alert-dismiss"),
    path("isbn/<str:isbn>/", IsbnLookupView.as_view(), name="isbn-lookup"),
    path("users/<int:user_id>/listings/", UserLibraryView.as_view(), name="user-library"),
    path("", include(router.urls)),
]
