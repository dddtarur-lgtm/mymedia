from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import InsightViewSet, RetentionPointViewSet

router = DefaultRouter()
router.register("insights", InsightViewSet, basename="insight")
router.register("retention-points", RetentionPointViewSet, basename="retention-point")

urlpatterns = [
    path("", include(router.urls)),
]
