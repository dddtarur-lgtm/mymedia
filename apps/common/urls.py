from django.urls import path
from .open_views import (
    OpenVideoImagesView,
    OpenVideoLinksView,
    OpenVideoPartsView,
    OpenVideoScriptView,
    OpenVideosView,
)
from .views import HealthCheckView, TrashListView, TrashPurgeView, TrashRestoreView

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("trash/", TrashListView.as_view(), name="trash-list"),
    path("trash/restore/", TrashRestoreView.as_view(), name="trash-restore"),
    path("trash/purge/", TrashPurgeView.as_view(), name="trash-purge"),
    # Open ingestion APIs (for direct automation / Antigravity)
    path("open/videos/", OpenVideosView.as_view(), name="open-videos"),
    path("open/videos/<uuid:video_id>/script/", OpenVideoScriptView.as_view(), name="open-video-script"),
    path("open/videos/<uuid:video_id>/parts/", OpenVideoPartsView.as_view(), name="open-video-parts"),
    path("open/videos/<uuid:video_id>/images/", OpenVideoImagesView.as_view(), name="open-video-images"),
    path("open/videos/<uuid:video_id>/links/", OpenVideoLinksView.as_view(), name="open-video-links"),
]
