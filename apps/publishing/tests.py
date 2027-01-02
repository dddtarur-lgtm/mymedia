from datetime import timedelta
from unittest.mock import patch
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from apps.publishing.models import Publication, SocialAccount
from apps.publishing.services import InstagramService, decrypt_token, encrypt_token
from apps.publishing.tasks import publish_publication
from apps.videos.models import Video


@override_settings(API_ACCESS_KEY="test-key")
class PublishingApiTests(APITestCase):
    def setUp(self):
        self.headers = {"HTTP_X_ACCESS_KEY": "test-key"}
        self.video = Video.objects.create(title="Publish Video")

    def test_token_encryption_and_instagram_connect_status(self):
        raw = "IG_TEST_TOKEN_12345"
        enc = encrypt_token(raw)
        self.assertNotEqual(enc, raw)
        self.assertEqual(decrypt_token(enc), raw)

        conn = self.client.get("/api/v1/instagram/connect/", **self.headers)
        self.assertEqual(conn.status_code, status.HTTP_200_OK)
        self.assertTrue(InstagramService.verify_oauth_state(conn.data["state"]))

        SocialAccount.objects.create(
            ig_user_id="999",
            username="studio",
            encrypted_token=enc,
            expires_at=timezone.now() + timedelta(days=30),
        )
        st = self.client.get("/api/v1/instagram/status/", **self.headers)
        self.assertEqual(st.status_code, status.HTTP_200_OK)
        self.assertTrue(st.data["connected"])
        self.assertNotIn("encrypted_token", st.data["account"])

    def test_publication_idempotency_and_error_mapping(self):
        payload = {
            "video": str(self.video.id),
            "type": "reel",
            "caption": "Hello world",
            "idempotency_key": "idem-123",
        }
        first = self.client.post("/api/v1/publications/", payload, format="json", **self.headers)
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        second = self.client.post("/api/v1/publications/", payload, format="json", **self.headers)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data["id"], second.data["id"])

        # Task skips already published
        pub = Publication.objects.get(id=first.data["id"])
        pub.state = Publication.STATE_PUBLISHED
        pub.save()
        self.assertEqual(publish_publication(str(pub.id)), "skipped_published")

        # Error mapping checks (Section 18)
        self.assertEqual(InstagramService.map_error(190, "expired").user_message, "Reconnect Instagram")
        self.assertEqual(InstagramService.map_error(4, "limit").code, "limit_reached")
        self.assertEqual(InstagramService.map_error(None, "timed out").code, "timeout")
        self.assertEqual(
            InstagramService.map_error(None, "", account_type="CREATOR", pub_type="story").code,
            "story_non_business",
        )

    def test_instagram_callback_get_without_access_key(self):
        # Invalid state fails with 400 (not 401) even without X-Access-Key
        bad = self.client.get("/api/v1/instagram/callback/?code=abc&state=bad-state")
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        state = InstagramService.generate_oauth_state()
        mock_token = {
            "ig_user_id": "555",
            "username": "oauth_user",
            "access_token": "long-lived-secret",
            "expires_at": timezone.now() + timedelta(days=60),
        }
        with patch.object(InstagramService, "exchange_code", return_value=mock_token):
            ok = self.client.get(f"/api/v1/instagram/callback/?code=auth-code&state={state}")
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.assertEqual(ok.data["username"], "oauth_user")
        self.assertNotIn("encrypted_token", ok.data)

    def test_publication_schedule_cancel_status_and_disconnect(self):
        created = self.client.post(
            "/api/v1/publications/",
            {"video": str(self.video.id), "type": "reel", "caption": "Cap"},
            format="json",
            **self.headers,
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        pub_id = created.data["id"]

        sched = self.client.post(
            f"/api/v1/publications/{pub_id}/schedule/",
            {"scheduled_at": (timezone.now() + timedelta(hours=2)).isoformat()},
            format="json",
            **self.headers,
        )
        self.assertEqual(sched.status_code, status.HTTP_200_OK)
        self.assertEqual(sched.data["state"], "scheduled")

        st = self.client.get(f"/api/v1/publications/{pub_id}/status/", **self.headers)
        self.assertEqual(st.status_code, status.HTTP_200_OK)

        cancelled = self.client.post(f"/api/v1/publications/{pub_id}/cancel/", {}, format="json", **self.headers)
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        self.assertEqual(cancelled.data["state"], "draft")

        disc = self.client.post("/api/v1/instagram/disconnect/", {}, format="json", **self.headers)
        self.assertEqual(disc.status_code, status.HTTP_200_OK)
