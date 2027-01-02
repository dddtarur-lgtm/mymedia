from django.conf import settings
from rest_framework import serializers
from .models import Part, Prompt


class PromptSerializer(serializers.ModelSerializer):
    class Meta:
        model = Prompt
        fields = [
            "id",
            "part",
            "kind",
            "version",
            "text",
            "tool",
            "result_note",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        extra_kwargs = {"version": {"required": False}}

    def validate(self, attrs):
        part = attrs.get("part", getattr(self.instance, "part", None))
        kind = attrs.get("kind", getattr(self.instance, "kind", Prompt.KIND_GENERATE))
        version = attrs.get("version", getattr(self.instance, "version", None))
        if part is not None and version is not None:
            qs = Prompt.objects.filter(part=part, kind=kind, version=version)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {"version": "A prompt with this part, kind, and version already exists."}
                )
        return attrs

    def create(self, validated_data):
        if "version" not in validated_data or not validated_data["version"]:
            last = (
                Prompt.objects.filter(part=validated_data["part"], kind=validated_data.get("kind", "generate"))
                .order_by("-version")
                .first()
            )
            validated_data["version"] = (last.version + 1) if last else 1
        return super().create(validated_data)


class PartSerializer(serializers.ModelSerializer):
    prompts = PromptSerializer(many=True, read_only=True)

    class Meta:
        model = Part
        fields = [
            "id",
            "video",
            "order",
            "duration_s",
            "status",
            "problem_notes",
            "link_url",
            "prompts",
            "deleted_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "deleted_at", "created_at", "updated_at"]

    def validate_duration_s(self, value):
        limits = settings.VALIDATION_LIMITS
        min_s = limits["PART_DURATION_MIN_S"]
        max_s = limits["PART_DURATION_MAX_S"]
        if value < min_s or value > max_s:
            raise serializers.ValidationError(
                f"Part duration must be between {min_s} and {max_s} seconds."
            )
        return value
