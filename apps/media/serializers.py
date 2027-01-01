from urllib.parse import urlparse
from rest_framework import serializers
from .models import File, Link


class FileSerializer(serializers.ModelSerializer):
    class Meta:
        model = File
        fields = [
            "id",
            "video",
            "part",
            "kind",
            "role",
            "upload",
            "external_url",
            "size",
            "mime",
            "language",
            "original_name",
            "upload_status",
            "uploaded_bytes",
            "deleted_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "upload",
            "upload_status",
            "uploaded_bytes",
            "deleted_at",
            "created_at",
            "updated_at",
        ]


class StartUploadSerializer(serializers.Serializer):
    video = serializers.UUIDField()
    part = serializers.UUIDField(required=False, allow_null=True)
    kind = serializers.ChoiceField(choices=File.KIND_CHOICES)
    role = serializers.ChoiceField(choices=File.ROLE_CHOICES, default=File.ROLE_ASSET)
    original_name = serializers.CharField(max_length=255)
    size = serializers.IntegerField(min_value=1)
    mime = serializers.CharField(max_length=128, required=False, allow_blank=True, default="")
    language = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")


class LinkSerializer(serializers.ModelSerializer):
    class Meta:
        model = Link
        fields = [
            "id",
            "video",
            "kind",
            "url",
            "title",
            "platform",
            "description",
            "thumbnail_url",
            "author",
            "deleted_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "deleted_at", "created_at", "updated_at"]

    def validate_url(self, value):
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise serializers.ValidationError("Link must be a valid http or https URL.")
        return value
