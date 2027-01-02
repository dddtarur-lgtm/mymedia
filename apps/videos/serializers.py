from django.conf import settings
from rest_framework import serializers
from .models import Bookmark, Tag, Video


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class VideoSerializer(serializers.ModelSerializer):
    tags = TagSerializer(many=True, read_only=True)
    tag_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Tag.objects.all(), write_only=True, required=False, source="tags"
    )
    ready_checklist = serializers.SerializerMethodField()
    short_code = serializers.SerializerMethodField()
    cover_url = serializers.SerializerMethodField()
    published_link = serializers.SerializerMethodField()
    languages = serializers.SerializerMethodField()
    views = serializers.SerializerMethodField()
    retention_3s = serializers.SerializerMethodField()

    class Meta:
        model = Video
        fields = [
            "id",
            "short_code",
            "title",
            "topic",
            "goal",
            "platform",
            "status",
            "planned_at",
            "posted_at",
            "cover",
            "cover_url",
            "published_link",
            "languages",
            "views",
            "retention_3s",
            "audio_ok",
            "text_ok",
            "tags",
            "tag_ids",
            "ready_checklist",
            "deleted_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "short_code",
            "cover_url",
            "published_link",
            "languages",
            "views",
            "retention_3s",
            "deleted_at",
            "created_at",
            "updated_at",
            "ready_checklist",
        ]

    def validate_title(self, value):
        limits = settings.VALIDATION_LIMITS
        min_len = limits["TITLE_MIN_LENGTH"]
        max_len = limits["TITLE_MAX_LENGTH"]
        stripped = value.strip()
        if len(stripped) < min_len or len(stripped) > max_len:
            raise serializers.ValidationError(
                f"Title must be between {min_len} and {max_len} characters."
            )
        return stripped

    def get_short_code(self, obj) -> str:
        raw_id = str(obj.id)
        if not raw_id:
            return "#V-000"
        h = 0
        for ch in raw_id:
            h = (h * 31 + ord(ch)) & 0x7FFFFFFF
        return f"#V-{100 + (h % 900)}"

    def get_cover_url(self, obj) -> str | None:
        if obj.cover_id and obj.cover and obj.cover.deleted_at is None:
            if obj.cover.external_url:
                return obj.cover.external_url
            request = self.context.get("request")
            if request and obj.cover.upload:
                from apps.media.services import generate_signed_file_token
                token = generate_signed_file_token(str(obj.cover.id))
                return request.build_absolute_uri(
                    f"/api/v1/files/{obj.cover.id}/download/?token={token}"
                )
        if hasattr(obj, "links"):
            links = [
                l
                for l in obj.links.all()
                if getattr(l, "deleted_at", None) is None
                and getattr(l, "thumbnail_url", "")
            ]
            for preferred_kind in ("posted", "reference"):
                for l in links:
                    if l.kind == preferred_kind:
                        return l.thumbnail_url
            if links:
                return links[0].thumbnail_url
        return None

    def get_published_link(self, obj) -> dict | None:
        if not hasattr(obj, "links"):
            return None
        posted = [
            l
            for l in obj.links.all()
            if getattr(l, "deleted_at", None) is None and l.kind == "posted"
        ]
        if not posted:
            return None
        posted.sort(key=lambda l: l.updated_at or l.created_at, reverse=True)
        latest = posted[0]
        return {
            "url": latest.url,
            "title": latest.title,
            "description": latest.description,
            "thumbnail_url": latest.thumbnail_url,
            "author": latest.author,
            "platform": latest.platform,
        }

    def get_languages(self, obj) -> list[str]:
        langs = {s.language for s in obj.scripts.all() if s.language}
        return sorted(langs)

    def _latest_insight(self, obj):
        insights = list(obj.insights.all()) if hasattr(obj, "insights") else []
        if not insights:
            return None
        insights.sort(key=lambda i: i.captured_at or i.created_at, reverse=True)
        return insights[0]

    def get_views(self, obj) -> int | None:
        latest = self._latest_insight(obj)
        return latest.views if latest else None

    def get_retention_3s(self, obj) -> float | None:
        latest = self._latest_insight(obj)
        return latest.retention_3s if latest else None

    def get_ready_checklist(self, obj) -> dict:
        scripts = list(obj.scripts.all())
        final_script = next((s for s in scripts if s.is_final), None)
        has_final_script = final_script is not None
        has_hook = bool(final_script and final_script.hook.strip())
        has_caption = bool(final_script and final_script.caption.strip())
        has_cta = bool(final_script and final_script.cta.strip())
        has_cover = bool(obj.cover_id and obj.cover and obj.cover.deleted_at is None)

        parts = [p for p in obj.parts.all() if p.deleted_at is None]
        if parts:
            parts_output = all(
                any(
                    f.deleted_at is None and f.role == "output"
                    for f in part.files.all()
                )
                for part in parts
            )
        else:
            parts_output = False

        audio_ok = bool(obj.audio_ok)
        text_ok = bool(obj.text_ok)

        is_ready = all(
            [
                has_final_script,
                has_hook,
                has_caption,
                has_cta,
                has_cover,
                parts_output,
                audio_ok,
                text_ok,
            ]
        )
        return {
            "final_script": has_final_script,
            "hook": has_hook,
            "caption": has_caption,
            "cta": has_cta,
            "cover": has_cover,
            "parts_output": parts_output,
            "audio_ok": audio_ok,
            "text_ok": text_ok,
            "is_ready": is_ready,
        }


class BookmarkSerializer(serializers.ModelSerializer):
    video_detail = serializers.SerializerMethodField()
    script_detail = serializers.SerializerMethodField()
    hook_detail = serializers.SerializerMethodField()

    class Meta:
        model = Bookmark
        fields = [
            "id",
            "video",
            "script",
            "hook",
            "video_detail",
            "script_detail",
            "hook_detail",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def _is_expanded(self):
        request = self.context.get("request")
        return bool(request and request.query_params.get("expand") == "true")

    def get_video_detail(self, obj) -> dict | None:
        if not self._is_expanded() or not obj.video_id:
            return None
        v = obj.video
        return {
            "id": str(v.id),
            "title": v.title,
            "platform": v.platform,
            "status": v.status,
            "topic": v.topic,
        }

    def get_script_detail(self, obj) -> dict | None:
        if not self._is_expanded() or not obj.script_id:
            return None
        s = obj.script
        return {
            "id": str(s.id),
            "video": str(s.video_id),
            "language": s.language,
            "version": s.version,
            "hook": s.hook,
            "body": s.body,
        }

    def get_hook_detail(self, obj) -> dict | None:
        if not self._is_expanded() or not obj.hook_id:
            return None
        h = obj.hook
        return {
            "id": str(h.id),
            "text": h.text,
            "language": h.language,
            "type": h.type,
        }

    def validate(self, attrs):
        video = attrs.get("video", getattr(self.instance, "video", None))
        script = attrs.get("script", getattr(self.instance, "script", None))
        hook = attrs.get("hook", getattr(self.instance, "hook", None))
        set_count = sum(1 for item in (video, script, hook) if item is not None)
        if set_count != 1:
            raise serializers.ValidationError(
                "Bookmark must specify exactly one of video, script, or hook."
            )
        for field_name, target in (("video", video), ("script", script), ("hook", hook)):
            if target is not None:
                qs = Bookmark.objects.filter(**{field_name: target})
                if self.instance is not None:
                    qs = qs.exclude(pk=self.instance.pk)
                if qs.exists():
                    raise serializers.ValidationError(
                        {field_name: f"A bookmark for this {field_name} already exists."}
                    )
        return attrs
