from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from apps.videos.models import Video


@override_settings(API_ACCESS_KEY="test-key")
class InsightsApiTests(APITestCase):
    def setUp(self):
        self.headers = {"HTTP_X_ACCESS_KEY": "test-key"}
        self.video = Video.objects.create(title="Insights Video")

    def test_create_insight_with_retention_points(self):
        resp = self.client.post(
            "/api/v1/insights/",
            {
                "video": str(self.video.id),
                "language": "en",
                "captured_at": timezone.now().isoformat(),
                "views": 1200,
                "avg_watch_s": 14.5,
                "retention_3s": 72.5,
                "likes": 90,
                "sends": 25,
                "saves": 40,
                "retention_points": [
                    {"second": 0, "percent": 100.0},
                    {"second": 3, "percent": 72.5},
                    {"second": 10, "percent": 50.0},
                ],
            },
            format="json",
            **self.headers,
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(resp.data["retention_points"]), 3)

    def test_compare_insights_endpoint(self):
        v2 = Video.objects.create(title="Second Video")
        self.client.post(
            "/api/v1/insights/",
            {"video": str(self.video.id), "captured_at": timezone.now().isoformat(), "views": 500},
            format="json",
            **self.headers,
        )
        comp = self.client.get(
            f"/api/v1/insights/compare/?video_a={self.video.id}&video_b={v2.id}",
            **self.headers,
        )
        self.assertEqual(comp.status_code, status.HTTP_200_OK)
        self.assertEqual(comp.data["video_a"]["views"], 500)
        self.assertIsNone(comp.data["video_b"])
