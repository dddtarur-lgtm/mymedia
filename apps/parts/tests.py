from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from apps.videos.models import Video


@override_settings(API_ACCESS_KEY="test-key")
class PartsApiTests(APITestCase):
    def setUp(self):
        self.headers = {"HTTP_X_ACCESS_KEY": "test-key"}
        self.video = Video.objects.create(title="Parts Video")

    def test_part_duration_validation_and_prompt_versioning(self):
        bad = self.client.post(
            "/api/v1/parts/",
            {"video": str(self.video.id), "order": 1, "duration_s": 61},
            format="json",
            **self.headers,
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        part_resp = self.client.post(
            "/api/v1/parts/",
            {"video": str(self.video.id), "order": 1, "duration_s": 15},
            format="json",
            **self.headers,
        )
        self.assertEqual(part_resp.status_code, status.HTTP_201_CREATED)
        part_id = part_resp.data["id"]

        prompt_resp = self.client.post(
            "/api/v1/prompts/",
            {"part": part_id, "kind": "generate", "text": "Cinematic shot", "tool": "Runway"},
            format="json",
            **self.headers,
        )
        self.assertEqual(prompt_resp.status_code, status.HTTP_201_CREATED)
        prompt_id = prompt_resp.data["id"]

        v2 = self.client.post(
            f"/api/v1/prompts/{prompt_id}/new-version/",
            {"text": "Cinematic shot v2"},
            format="json",
            **self.headers,
        )
        self.assertEqual(v2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(v2.data["version"], 2)
