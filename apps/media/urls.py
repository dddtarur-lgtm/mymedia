from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import FileViewSet, LinkViewSet

router = DefaultRouter()
router.register("files", FileViewSet, basename="file")
router.register("links", LinkViewSet, basename="link")

urlpatterns = [
    path("", include(router.urls)),
]
