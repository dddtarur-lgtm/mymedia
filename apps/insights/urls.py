from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import CompareInsightsView, InsightViewSet, RetentionPointViewSet

router = DefaultRouter()
router.register("insights", InsightViewSet, basename="insight")
router.register("retention-points", RetentionPointViewSet, basename="retention-point")

urlpatterns = [
    path("insights/compare/", CompareInsightsView.as_view(), name="insights-compare"),
    path("", include(router.urls)),
]
