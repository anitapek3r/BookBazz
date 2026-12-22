from django.urls import path

from .views import AgentAskView, AgentSuggestView, ReadCoverView

urlpatterns = [
    path("agent/suggest/", AgentSuggestView.as_view(), name="agent-suggest"),
    path("agent/ask/", AgentAskView.as_view(), name="agent-ask"),
    path("ai/read-cover/", ReadCoverView.as_view(), name="read-cover"),
]
