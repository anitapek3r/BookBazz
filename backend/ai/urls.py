from django.urls import path

from .views import AgentSuggestView, IsbnDetailsView

urlpatterns = [
    path("agent/suggest/", AgentSuggestView.as_view(), name="agent-suggest"),
    path("isbn/<str:isbn>/details/", IsbnDetailsView.as_view(), name="isbn-details"),
]
