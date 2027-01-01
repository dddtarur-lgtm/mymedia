from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from apps.media.models import File
from apps.parts.models import Part
from apps.scripts.models import Script
from apps.videos.models import Bookmark, Tag, Video


@override_settings(API_ACCESS_KEY="test-key")
class VideosApiTests(APITestCase):
    def setUp(self):
        self.headers = {"HTTP_X_ACCESS_KEY": "test-key"}

    def test_video_crud_validation_duplicate_and_ready_checklist(self):
        # Title > 120 chars rejected
        bad = self.client.post(
            "/api/v1/videos/",
            {"title": "A" * 121},
            format="json",
            **self.headers,
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        tag = Tag.objects.create(name="reels")
        create = self.client.post(
            "/api/v1/videos/",
            {"title": "My First Reel", "platform": "instagram", "tag_ids": [str(tag.id)]},
            format="json",
            **self.headers,
        )
        self.assertEqual(create.status_code, status.HTTP_201_CREATED)
        vid_id = create.data["id"]
        self.assertFalse(create.data["ready_checklist"]["is_ready"])

        # Complete ready checklist requirements
        video = Video.objects.get(id=vid_id)
        cover = File.objects.create(video=video, kind="image", role="asset", original_name="cover.png", size=100)
        video.cover = cover
        video.audio_ok = True
        video.text_ok = True
        video.save()
        Script.objects.create(video=video, language="en", is_final=True, hook="Hook!", caption="Cap", cta="Follow")
        part = Part.objects.create(video=video, order=1, duration_s=10)
        File.objects.create(video=video, part=part, kind="video", role="output", original_name="out.mp4", size=500)

        detail = self.client.get(f"/api/v1/videos/{vid_id}/", **self.headers)
        self.assertTrue(detail.data["ready_checklist"]["is_ready"])

        # Duplicate
        dup = self.client.post(f"/api/v1/videos/{vid_id}/duplicate/", {}, format="json", **self.headers)
        self.assertEqual(dup.status_code, status.HTTP_201_CREATED)
        self.assertIn("(Copy)", dup.data["title"])

        # Dashboard & Search
        dash = self.client.get("/api/v1/dashboard/", **self.headers)
        self.assertEqual(dash.status_code, status.HTTP_200_OK)
        self.assertEqual(dash.data["counts"]["total"], 2)

        search = self.client.get("/api/v1/search/?q=First", **self.headers)
        self.assertEqual(search.status_code, status.HTTP_200_OK)
        self.assertEqual(search.data["count"], 2)

    def test_bookmark_requires_exactly_one_target(self):
        v = Video.objects.create(title="Vid")
        bad = self.client.post("/api/v1/bookmarks/", {}, format="json", **self.headers)
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        ok = self.client.post("/api/v1/bookmarks/", {"video": str(v.id)}, format="json", **self.headers)
        self.assertEqual(ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Bookmark.objects.count(), 1)

    def test_search_date_range_and_ordering(self):
        from datetime import timedelta
        from django.utils import timezone

        v1 = Video.objects.create(title="Alpha Video")
        v2 = Video.objects.create(title="Zeta Video")
        old_dt = timezone.now() - timedelta(days=10)
        Video.objects.filter(id=v1.id).update(updated_at=old_dt)

        today = timezone.now().date().isoformat()
        recent = self.client.get(f"/api/v1/search/?date_from={today}", **self.headers)
        self.assertEqual(recent.status_code, status.HTTP_200_OK)
        self.assertEqual(recent.data["count"], 1)
        self.assertEqual(recent.data["results"][0]["id"], str(v2.id))

        ordered_asc = self.client.get("/api/v1/search/?ordering=title", **self.headers)
        self.assertEqual([r["title"] for r in ordered_asc.data["results"]], ["Alpha Video", "Zeta Video"])

        ordered_desc = self.client.get("/api/v1/search/?ordering=-title", **self.headers)
        self.assertEqual([r["title"] for r in ordered_desc.data["results"]], ["Zeta Video", "Alpha Video"])
