from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import PlannedPostViewSet

router = DefaultRouter()
router.register("calendar", PlannedPostViewSet, basename="planned-post")

urlpatterns = [
    path("", include(router.urls)),
]
