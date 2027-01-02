from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from apps.scripts.models import Script
from apps.videos.models import Video


@override_settings(API_ACCESS_KEY="test-key")
class ScriptsApiTests(APITestCase):
    def setUp(self):
        self.headers = {"HTTP_X_ACCESS_KEY": "test-key"}
        self.video = Video.objects.create(title="Script Video")

    def test_script_row_overlap_and_caption_limit(self):
        bad_cap = self.client.post(
            "/api/v1/scripts/",
            {"video": str(self.video.id), "language": "en", "caption": "x" * 2201},
            format="json",
            **self.headers,
        )
        self.assertEqual(bad_cap.status_code, status.HTTP_400_BAD_REQUEST)

        bad_overlap = self.client.post(
            "/api/v1/scripts/",
            {
                "video": str(self.video.id),
                "language": "en",
                "rows": [
                    {"order": 0, "start_s": 0, "end_s": 5, "voice": "A"},
                    {"order": 1, "start_s": 4, "end_s": 8, "voice": "B"},
                ],
            },
            format="json",
            **self.headers,
        )
        self.assertEqual(bad_overlap.status_code, status.HTTP_400_BAD_REQUEST)

    def test_autosave_conflict_creates_new_version_and_mark_final(self):
        resp = self.client.post(
            "/api/v1/scripts/",
            {
                "video": str(self.video.id),
                "language": "gu",
                "hook": "Initial hook",
                "rows": [{"order": 0, "start_s": 0, "end_s": 5, "voice": "Namaste"}],
            },
            format="json",
            **self.headers,
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        script_id = resp.data["id"]

        # Concurrent edit with stale expected_updated_at creates v2
        conflict_resp = self.client.post(
            f"/api/v1/scripts/{script_id}/autosave/",
            {
                "expected_updated_at": "2020-01-01T00:00:00+00:00",
                "hook": "Second device hook",
            },
            format="json",
            **self.headers,
        )
        self.assertEqual(conflict_resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(conflict_resp.data["conflict_resolved"])
        self.assertEqual(conflict_resp.data["script"]["version"], 2)

        # Mark v2 final
        v2_id = conflict_resp.data["script"]["id"]
        final_resp = self.client.post(f"/api/v1/scripts/{v2_id}/mark-final/", {}, format="json", **self.headers)
        self.assertEqual(final_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(final_resp.data["is_final"])
        self.assertFalse(Script.objects.get(id=script_id).is_final)

        # New version & reorder rows
        nv = self.client.post(f"/api/v1/scripts/{v2_id}/new-version/", {}, format="json", **self.headers)
        self.assertEqual(nv.status_code, status.HTTP_201_CREATED)
        self.assertEqual(nv.data["version"], 3)
        row_ids = [r["id"] for r in nv.data["rows"]]
        reordered = self.client.post(
            f"/api/v1/scripts/{nv.data['id']}/reorder-rows/",
            {"row_ids": list(reversed(row_ids))},
            format="json",
            **self.headers,
        )
        self.assertEqual(reordered.status_code, status.HTTP_200_OK)
