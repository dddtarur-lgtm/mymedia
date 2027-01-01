from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import HookViewSet, LessonViewSet, TemplateViewSet

router = DefaultRouter()
router.register("hooks", HookViewSet, basename="hook")
router.register("templates", TemplateViewSet, basename="template")
router.register("lessons", LessonViewSet, basename="lesson")

urlpatterns = [
    path("", include(router.urls)),
]
