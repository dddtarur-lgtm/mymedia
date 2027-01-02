import uuid
from datetime import timedelta
from django.conf import settings
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from apps.videos.models import Video


@override_settings(API_ACCESS_KEY="test-secret-access-key")
class AccessKeyAndTrashTests(APITestCase):
    def setUp(self):
        self.valid_headers = {"HTTP_X_ACCESS_KEY": "test-secret-access-key"}
        self.invalid_headers = {"HTTP_X_ACCESS_KEY": "wrong-key"}

    def test_all_endpoints_reject_missing_or_invalid_access_key(self):
        fake_id = uuid.uuid4()
        endpoints = [
            ("get", "/api/v1/health/"),
            ("get", "/api/v1/trash/"),
            ("get", "/api/v1/account/profile/"),
            ("get", "/api/v1/account/settings/"),
            ("get", "/api/v1/account/export/"),
            ("post", "/api/v1/account/delete-all/"),
            ("get", "/api/v1/dashboard/"),
            ("get", "/api/v1/search/"),
            ("get", "/api/v1/videos/"),
            ("post", "/api/v1/videos/"),
            ("get", "/api/v1/tags/"),
            ("get", "/api/v1/bookmarks/"),
            ("get", "/api/v1/scripts/"),
            ("get", "/api/v1/script-rows/"),
            ("get", "/api/v1/parts/"),
            ("get", "/api/v1/prompts/"),
            ("get", "/api/v1/files/"),
            ("post", "/api/v1/files/start-upload/"),
            ("get", f"/api/v1/files/{fake_id}/signed-link/"),
            ("get", "/api/v1/links/"),
            ("get", "/api/v1/insights/"),
            ("get", "/api/v1/retention-points/"),
            ("get", "/api/v1/hooks/"),
            ("get", "/api/v1/templates/"),
            ("get", "/api/v1/lessons/"),
            ("get", "/api/v1/calendar/"),
            ("get", "/api/v1/instagram/connect/"),
            ("get", "/api/v1/instagram/status/"),
            ("get", "/api/v1/publications/"),
        ]
        for method, url in endpoints:
            resp_missing = getattr(self.client, method)(url)
            self.assertEqual(
                resp_missing.status_code,
                status.HTTP_401_UNAUTHORIZED,
                f"Expected 401 for missing key on {method.upper()} {url}, got {resp_missing.status_code}",
            )
            resp_invalid = getattr(self.client, method)(url, **self.invalid_headers)
            self.assertEqual(
                resp_invalid.status_code,
                status.HTTP_401_UNAUTHORIZED,
                f"Expected 401 for invalid key on {method.upper()} {url}, got {resp_invalid.status_code}",
            )

    def test_valid_access_key_succeeds_and_404_returns_not_found(self):
        resp = self.client.get("/api/v1/health/", **self.valid_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["status"], "ok")

        resp_404 = self.client.get(f"/api/v1/videos/{uuid.uuid4()}/", **self.valid_headers)
        self.assertEqual(resp_404.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(resp_404.data["detail"], "Not found")

    def test_trash_list_restore_and_purge(self):
        video = Video.objects.create(title="Trashed Video")
        video.soft_delete()

        list_resp = self.client.get("/api/v1/trash/", **self.valid_headers)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data["count"], 1)

        restore_resp = self.client.post(
            "/api/v1/trash/restore/",
            {"type": "video", "id": str(video.id)},
            format="json",
            **self.valid_headers,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(Video.objects.filter(id=video.id).exists())

        # Expired trash purge (>30 days)
        old_video = Video.objects.create(title="Expired Video")
        old_video.deleted_at = timezone.now() - timedelta(days=31)
        old_video.save()

        purge_resp = self.client.post("/api/v1/trash/purge/", {}, format="json", **self.valid_headers)
        self.assertEqual(purge_resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(purge_resp.data["purged_count"], 1)
        self.assertFalse(Video.all_objects.filter(id=old_video.id).exists())

    def test_root_endpoint_public_status(self):
        html_resp = self.client.get("/")
        self.assertEqual(html_resp.status_code, status.HTTP_200_OK)
        self.assertIn("MyMedia Content Studio", html_resp.content.decode("utf-8"))

        resp = self.client.get("/?format=json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["status"], "ok")
        self.assertEqual(resp.data["api_base"], "/api/v1/")
        self.assertEqual(resp.data["docs_url"], "/api/docs/")
        self.assertEqual(resp.data["schema_url"], "/api/schema/")

    def test_api_docs_public_only_when_debug_true(self):
        with override_settings(DEBUG=True):
            docs_resp = self.client.get("/api/docs/")
            self.assertEqual(docs_resp.status_code, status.HTTP_200_OK)
            schema_resp = self.client.get("/api/schema/")
            self.assertEqual(schema_resp.status_code, status.HTTP_200_OK)

        with override_settings(DEBUG=False):
            docs_blocked = self.client.get("/api/docs/")
            self.assertEqual(docs_blocked.status_code, status.HTTP_401_UNAUTHORIZED)


class OpenApiEndpointsTests(APITestCase):
    def test_open_endpoints_are_publicly_accessible_and_crud_flow(self):
        ov = self.client.get("/api/v1/open/overview/")
        self.assertEqual(ov.status_code, status.HTTP_200_OK)

        created = self.client.post(
            "/api/v1/open/videos/",
            {"title": "Open Video", "platform": "instagram"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        vid_id = created.data["id"]
        short_code = created.data["short_code"]

        # Detail by UUID and short_code
        self.assertEqual(self.client.get(f"/api/v1/open/videos/{vid_id}/").status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.get(f"/api/v1/open/videos/{short_code.lstrip('#')}/").status_code,
            status.HTTP_200_OK,
        )

        # Script upsert
        sc = self.client.post(
            f"/api/v1/open/videos/{vid_id}/script/",
            {"body": "Hello script", "hook": "Hook"},
            format="json",
        )
        self.assertEqual(sc.status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(f"/api/v1/open/videos/{vid_id}/script/").status_code, status.HTTP_200_OK)

        # Parts create, update, delete
        pt = self.client.post(
            f"/api/v1/open/videos/{vid_id}/parts/",
            {"text": "Part 1", "duration_s": 10},
            format="json",
        )
        self.assertEqual(pt.status_code, status.HTTP_201_CREATED)
        part_id = pt.data["id"]
        self.assertEqual(
            self.client.patch(
                f"/api/v1/open/videos/{vid_id}/parts/{part_id}/",
                {"duration_s": 12},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.delete(f"/api/v1/open/videos/{vid_id}/parts/{part_id}/").status_code,
            status.HTTP_200_OK,
        )

        # Links, Insights, Calendar, Library, Notifications
        self.assertEqual(
            self.client.post(
                f"/api/v1/open/videos/{vid_id}/links/",
                {"url": "https://example.com/ref", "kind": "reference"},
                format="json",
            ).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            self.client.post(
                f"/api/v1/open/videos/{vid_id}/insights/",
                {"captured_at": timezone.now().isoformat(), "views": 100},
                format="json",
            ).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/open/calendar/",
                {"video": vid_id, "planned_at": timezone.now().isoformat(), "platform": "instagram"},
                format="json",
            ).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/open/library/",
                {"item_type": "hook", "text": "Open hook"},
                format="json",
            ).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(self.client.get("/api/v1/open/library/").status_code, status.HTTP_200_OK)
        notif = self.client.get("/api/v1/open/notifications/")
        self.assertEqual(notif.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(notif.data["results"]), 1)

        # Delete video
        self.assertEqual(self.client.delete(f"/api/v1/open/videos/{vid_id}/").status_code, status.HTTP_200_OK)
