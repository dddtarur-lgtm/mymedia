from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import PartViewSet, PromptViewSet

router = DefaultRouter()
router.register("parts", PartViewSet, basename="part")
router.register("prompts", PromptViewSet, basename="prompt")

urlpatterns = [
    path("", include(router.urls)),
]
