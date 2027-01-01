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

    class Meta:
        model = Video
        fields = [
            "id",
            "title",
            "topic",
            "goal",
            "platform",
            "status",
            "planned_at",
            "posted_at",
            "cover",
            "audio_ok",
            "text_ok",
            "tags",
            "tag_ids",
            "ready_checklist",
            "deleted_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "deleted_at", "created_at", "updated_at", "ready_checklist"]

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

    def get_ready_checklist(self, obj):
        final_script = obj.scripts.filter(is_final=True).first()
        has_final_script = final_script is not None
        has_hook = bool(final_script and final_script.hook.strip())
        has_caption = bool(final_script and final_script.caption.strip())
        has_cta = bool(final_script and final_script.cta.strip())
        has_cover = bool(obj.cover_id and obj.cover and obj.cover.deleted_at is None)

        parts = list(obj.parts.filter(deleted_at__isnull=True))
        if parts:
            parts_output = all(
                part.files.filter(deleted_at__isnull=True, role="output").exists()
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
    class Meta:
        model = Bookmark
        fields = ["id", "video", "script", "hook", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        video = attrs.get("video")
        script = attrs.get("script")
        hook = attrs.get("hook")
        set_count = sum(1 for item in (video, script, hook) if item is not None)
        if set_count != 1:
            raise serializers.ValidationError(
                "Bookmark must specify exactly one of video, script, or hook."
            )
        return attrs
