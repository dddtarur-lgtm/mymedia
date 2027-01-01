from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    InstagramCallbackView,
    InstagramConnectView,
    InstagramDisconnectView,
    InstagramStatusView,
    PublicationViewSet,
)

router = DefaultRouter()
router.register("publications", PublicationViewSet, basename="publication")

urlpatterns = [
    path("instagram/connect/", InstagramConnectView.as_view(), name="instagram-connect"),
    path("instagram/callback/", InstagramCallbackView.as_view(), name="instagram-callback"),
    path("instagram/disconnect/", InstagramDisconnectView.as_view(), name="instagram-disconnect"),
    path("instagram/status/", InstagramStatusView.as_view(), name="instagram-status"),
    path("", include(router.urls)),
]
