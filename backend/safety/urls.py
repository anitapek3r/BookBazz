from django.urls import path

from .views import BlockDeleteView, BlockListView, ReportView

urlpatterns = [
    path("blocks/", BlockListView.as_view(), name="blocks"),
    path("blocks/<int:user_id>/", BlockDeleteView.as_view(), name="block-delete"),
    path("reports/", ReportView.as_view(), name="reports"),
]
