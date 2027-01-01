from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from apps.videos.models import Video


@override_settings(API_ACCESS_KEY="test-key")
class CalendarPlanApiTests(APITestCase):
    def setUp(self):
        self.headers = {"HTTP_X_ACCESS_KEY": "test-key"}
        self.video = Video.objects.create(title="Calendar Video")

    def test_planned_post_create_and_month_filter(self):
        resp = self.client.post(
            "/api/v1/calendar/",
            {
                "video": str(self.video.id),
                "planned_at": "2026-05-15T10:00:00Z",
                "platform": "instagram",
                "notes": "Morning reel",
            },
            format="json",
            **self.headers,
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        match = self.client.get("/api/v1/calendar/?month=2026-05", **self.headers)
        self.assertEqual(match.status_code, status.HTTP_200_OK)
        self.assertEqual(match.data["count"], 1)

        empty = self.client.get("/api/v1/calendar/?month=2026-06", **self.headers)
        self.assertEqual(empty.data["count"], 0)
