from django.urls import path
from .open_views import (
    OpenCalendarView,
    OpenLibraryView,
    OpenNotificationsView,
    OpenOverviewView,
    OpenUnfurlView,
    OpenVideoDetailView,
    OpenVideoImagesView,
    OpenVideoInsightsView,
    OpenVideoLinksView,
    OpenVideoPartDetailView,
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
    # Open full-access APIs (for AI tools / Antigravity; video_id accepts UUID or #V-XXX / V-XXX)
    path("open/overview/", OpenOverviewView.as_view(), name="open-overview"),
    path("open/unfurl/", OpenUnfurlView.as_view(), name="open-unfurl"),
    path("open/videos/", OpenVideosView.as_view(), name="open-videos"),
    path("open/videos/<str:video_id>/", OpenVideoDetailView.as_view(), name="open-video-detail"),
    path("open/videos/<str:video_id>/script/", OpenVideoScriptView.as_view(), name="open-video-script"),
    path("open/videos/<str:video_id>/parts/", OpenVideoPartsView.as_view(), name="open-video-parts"),
    path("open/videos/<str:video_id>/parts/<uuid:part_id>/", OpenVideoPartDetailView.as_view(), name="open-video-part-detail"),
    path("open/videos/<str:video_id>/images/", OpenVideoImagesView.as_view(), name="open-video-images"),
    path("open/videos/<str:video_id>/links/", OpenVideoLinksView.as_view(), name="open-video-links"),
    path("open/videos/<str:video_id>/insights/", OpenVideoInsightsView.as_view(), name="open-video-insights"),
    path("open/calendar/", OpenCalendarView.as_view(), name="open-calendar"),
    path("open/library/", OpenLibraryView.as_view(), name="open-library"),
    path("open/notifications/", OpenNotificationsView.as_view(), name="open-notifications"),
]
