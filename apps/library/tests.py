from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase


@override_settings(API_ACCESS_KEY="test-key")
class LibraryApiTests(APITestCase):
    def setUp(self):
        self.headers = {"HTTP_X_ACCESS_KEY": "test-key"}

    def test_hooks_templates_and_lessons_crud(self):
        h = self.client.post(
            "/api/v1/hooks/",
            {"text": "Stop scrolling if...", "language": "en", "type": "curiosity"},
            format="json",
            **self.headers,
        )
        self.assertEqual(h.status_code, status.HTTP_201_CREATED)

        t = self.client.post(
            "/api/v1/templates/",
            {"kind": "prompt", "name": "Cinematic B-Roll", "body": "4k vertical shot..."},
            format="json",
            **self.headers,
        )
        self.assertEqual(t.status_code, status.HTTP_201_CREATED)

        l = self.client.post(
            "/api/v1/lessons/",
            {"text": "Keep first 3 seconds under 8 words."},
            format="json",
            **self.headers,
        )
        self.assertEqual(l.status_code, status.HTTP_201_CREATED)
