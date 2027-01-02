from django.conf import settings
from django.db import transaction
from rest_framework import serializers
from .models import Script, ScriptRow


def validate_rows_non_overlapping(rows_data, exclude_row_id=None, existing_rows=None):
    """Ensure every row has end_s > start_s >= 0 and no two rows overlap."""
    intervals = []
    if existing_rows is not None:
        for r in existing_rows:
            if exclude_row_id and str(r.id) == str(exclude_row_id):
                continue
            intervals.append((r.start_s, r.end_s))

    for row in rows_data:
        start_s = row["start_s"]
        end_s = row["end_s"]
        if start_s < 0:
            raise serializers.ValidationError({"start_s": "start_s must be >= 0."})
        if end_s <= start_s:
            raise serializers.ValidationError({"end_s": "end_s must be greater than start_s."})
        for ex_start, ex_end in intervals:
            if start_s < ex_end and ex_start < end_s:
                raise serializers.ValidationError(
                    {"non_field_errors": f"Script row ({start_s}s-{end_s}s) overlaps with ({ex_start}s-{ex_end}s)."}
                )
        intervals.append((start_s, end_s))


class ScriptRowSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScriptRow
        fields = [
            "id",
            "script",
            "order",
            "start_s",
            "end_s",
            "voice",
            "screen_text",
            "visual",
            "sound",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        script = attrs.get("script") or (self.instance.script if self.instance else None)
        start_s = attrs.get("start_s", self.instance.start_s if self.instance else None)
        end_s = attrs.get("end_s", self.instance.end_s if self.instance else None)
        if script and start_s is not None and end_s is not None:
            existing = script.rows.all()
            exclude_id = self.instance.id if self.instance else None
            validate_rows_non_overlapping(
                [{"start_s": start_s, "end_s": end_s}],
                exclude_row_id=exclude_id,
                existing_rows=existing,
            )
        return attrs


class ScriptRowInlineSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(required=False)

    class Meta:
        model = ScriptRow
        fields = ["id", "order", "start_s", "end_s", "voice", "screen_text", "visual", "sound"]


class ScriptSerializer(serializers.ModelSerializer):
    rows = ScriptRowInlineSerializer(many=True, required=False)

    class Meta:
        model = Script
        fields = [
            "id",
            "video",
            "language",
            "version",
            "is_final",
            "hook",
            "caption",
            "cta",
            "body",
            "links_json",
            "images_json",
            "rows",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        extra_kwargs = {
            "version": {"required": False},
        }

    def validate_caption(self, value):
        max_len = settings.VALIDATION_LIMITS["CAPTION_MAX_LENGTH"]
        if len(value) > max_len:
            raise serializers.ValidationError(f"Caption must be at most {max_len} characters.")
        return value

    def validate_rows(self, rows_data):
        validate_rows_non_overlapping(rows_data)
        return rows_data

    @transaction.atomic
    def create(self, validated_data):
        rows_data = validated_data.pop("rows", [])
        if "version" not in validated_data or not validated_data["version"]:
            last = (
                Script.objects.filter(
                    video=validated_data["video"], language=validated_data.get("language", "en")
                )
                .order_by("-version")
                .first()
            )
            validated_data["version"] = (last.version + 1) if last else 1
        script = Script.objects.create(**validated_data)
        for idx, row_data in enumerate(rows_data):
            row_data.pop("id", None)
            row_data.setdefault("order", idx)
            ScriptRow.objects.create(script=script, **row_data)
        return script

    @transaction.atomic
    def update(self, instance, validated_data):
        rows_data = validated_data.pop("rows", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if rows_data is not None:
            instance.rows.all().delete()
            for idx, row_data in enumerate(rows_data):
                row_data.pop("id", None)
                row_data.setdefault("order", idx)
                ScriptRow.objects.create(script=instance, **row_data)
        return instance
