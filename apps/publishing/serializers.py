from django.conf import settings
from rest_framework import serializers
from .models import Publication, SocialAccount


class SocialAccountSerializer(serializers.ModelSerializer):
    """Never exposes encrypted_token in API responses."""

    class Meta:
        model = SocialAccount
        fields = ["id", "ig_user_id", "username", "account_type", "expires_at", "created_at", "updated_at"]
        read_only_fields = fields


class PublicationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Publication
        fields = [
            "id",
            "video",
            "files",
            "type",
            "caption",
            "state",
            "idempotency_key",
            "media_id",
            "url",
            "error",
            "scheduled_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "state", "media_id", "url", "error", "created_at", "updated_at"]

    def validate_caption(self, value):
        max_len = settings.VALIDATION_LIMITS["CAPTION_MAX_LENGTH"]
        if len(value) > max_len:
            raise serializers.ValidationError(f"Caption must be at most {max_len} characters.")
        return value
