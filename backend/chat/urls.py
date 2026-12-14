from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import ConversationViewSet, TradeViewSet

router = DefaultRouter()
router.register("conversations", ConversationViewSet, basename="conversation")
router.register("trades", TradeViewSet, basename="trade")

urlpatterns = [path("", include(router.urls))]
