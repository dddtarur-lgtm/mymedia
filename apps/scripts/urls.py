from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import ScriptRowViewSet, ScriptViewSet

router = DefaultRouter()
router.register("scripts", ScriptViewSet, basename="script")
router.register("script-rows", ScriptRowViewSet, basename="script-row")

urlpatterns = [
    path("", include(router.urls)),
]
