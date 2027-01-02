import tempfile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from apps.videos.models import Video


@override_settings(API_ACCESS_KEY="test-key")
class MediaApiTests(APITestCase):
    def setUp(self):
        self.headers = {"HTTP_X_ACCESS_KEY": "test-key"}
        self.video = Video.objects.create(title="Media Video")
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp_dir.cleanup)

    def test_upload_flow_signed_link_and_access_key_enforcement(self):
        with override_settings(MEDIA_ROOT=self.tmp_dir.name):
            png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
            start = self.client.post(
                "/api/v1/files/start-upload/",
                {
                    "video": str(self.video.id),
                    "kind": "image",
                    "role": "asset",
                    "original_name": "cover.png",
                    "size": len(png_bytes),
                },
                format="json",
                **self.headers,
            )
            self.assertEqual(start.status_code, status.HTTP_201_CREATED)
            file_id = start.data["id"]

            chunk = SimpleUploadedFile("cover.png", png_bytes, content_type="image/png")
            resume = self.client.post(
                f"/api/v1/files/{file_id}/resume-upload/",
                {"file": chunk},
                format="multipart",
                **self.headers,
            )
            self.assertEqual(resume.status_code, status.HTTP_200_OK)

            finish = self.client.post(
                f"/api/v1/files/{file_id}/finish-upload/",
                {},
                format="json",
                **self.headers,
            )
            self.assertEqual(finish.status_code, status.HTTP_200_OK)
            self.assertEqual(finish.data["upload_status"], "completed")
            self.assertEqual(finish.data["mime"], "image/png")

            # Signed link generation
            link_resp = self.client.get(f"/api/v1/files/{file_id}/signed-link/", **self.headers)
            self.assertEqual(link_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(link_resp.data["expires_in"], 3600)
            token = link_resp.data["token"]

            # Download without X-Access-Key succeeds with valid signed token
            no_key = self.client.get(f"/api/v1/files/{file_id}/download/?token={token}")
            self.assertEqual(no_key.status_code, status.HTTP_200_OK)
            no_key.close()

            # Download with bad token must be refused (403) even without X-Access-Key
            bad_token = self.client.get(f"/api/v1/files/{file_id}/download/?token=invalid")
            self.assertEqual(bad_token.status_code, status.HTTP_403_FORBIDDEN)

            # Download with valid key + valid token succeeds
            ok_dl = self.client.get(f"/api/v1/files/{file_id}/download/?token={token}", **self.headers)
            self.assertEqual(ok_dl.status_code, status.HTTP_200_OK)
            ok_dl.close()

    def test_spoofed_extension_and_invalid_link_rejected(self):
        bad_start = self.client.post(
            "/api/v1/files/start-upload/",
            {
                "video": str(self.video.id),
                "kind": "image",
                "original_name": "script.exe",
                "size": 100,
            },
            format="json",
            **self.headers,
        )
        self.assertEqual(bad_start.status_code, status.HTTP_400_BAD_REQUEST)

        bad_link = self.client.post(
            "/api/v1/links/",
            {"video": str(self.video.id), "kind": "reference", "url": "ftp://example.com/file"},
            format="json",
            **self.headers,
        )
        self.assertEqual(bad_link.status_code, status.HTTP_400_BAD_REQUEST)

        ok_link = self.client.post(
            "/api/v1/links/",
            {"video": str(self.video.id), "kind": "reference", "url": "https://example.com/ref"},
            format="json",
            **self.headers,
        )
        self.assertEqual(ok_link.status_code, status.HTTP_201_CREATED)
