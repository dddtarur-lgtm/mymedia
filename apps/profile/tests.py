from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from apps.publishing.models import SocialAccount
from apps.videos.models import Video


@override_settings(API_ACCESS_KEY="test-key")
class ProfileApiTests(APITestCase):
    def setUp(self):
        self.headers = {"HTTP_X_ACCESS_KEY": "test-key"}

    def test_profile_and_settings_update(self):
        resp = self.client.get("/api/v1/account/profile/", **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        patch_resp = self.client.patch(
            "/api/v1/account/settings/",
            {"languages": ["en", "gu", "hi"], "theme": "dark", "timezone": "Asia/Kolkata"},
            format="json",
            **self.headers,
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["theme"], "dark")
        self.assertEqual(patch_resp.data["languages"], ["en", "gu", "hi"])

    def test_export_and_delete_all_data(self):
        Video.objects.create(title="Exportable Video")
        SocialAccount.objects.create(
            ig_user_id="12345",
            username="creator",
            encrypted_token="secret-encrypted-blob",
            expires_at=timezone.now(),
        )

        export_resp = self.client.get("/api/v1/account/export/", **self.headers)
        self.assertEqual(export_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(export_resp.data["videos"]), 1)
        self.assertNotIn("encrypted_token", export_resp.data["social_accounts"][0])

        # Delete without confirm fails
        bad_del = self.client.post("/api/v1/account/delete-all/", {}, format="json", **self.headers)
        self.assertEqual(bad_del.status_code, status.HTTP_400_BAD_REQUEST)

        # Delete with confirm clears all data
        ok_del = self.client.post("/api/v1/account/delete-all/", {"confirm": True}, format="json", **self.headers)
        self.assertEqual(ok_del.status_code, status.HTTP_200_OK)
        self.assertEqual(Video.all_objects.count(), 0)
        self.assertEqual(SocialAccount.objects.count(), 0)
