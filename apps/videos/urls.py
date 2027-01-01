from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import BookmarkViewSet, DashboardView, SearchView, TagViewSet, VideoViewSet

router = DefaultRouter()
router.register("videos", VideoViewSet, basename="video")
router.register("tags", TagViewSet, basename="tag")
router.register("bookmarks", BookmarkViewSet, basename="bookmark")

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("search/", SearchView.as_view(), name="search"),
    path("", include(router.urls)),
]
