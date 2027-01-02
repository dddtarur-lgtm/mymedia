from django.db import transaction
from rest_framework import serializers
from .models import Insight, RetentionPoint


class RetentionPointInlineSerializer(serializers.ModelSerializer):
    class Meta:
        model = RetentionPoint
        fields = ["id", "second", "percent"]
        read_only_fields = ["id"]


class RetentionPointSerializer(serializers.ModelSerializer):
    class Meta:
        model = RetentionPoint
        fields = ["id", "insight", "second", "percent", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class InsightSerializer(serializers.ModelSerializer):
    retention_points = RetentionPointInlineSerializer(many=True, required=False)

    class Meta:
        model = Insight
        fields = [
            "id",
            "video",
            "language",
            "captured_at",
            "views",
            "avg_watch_s",
            "retention_3s",
            "likes",
            "sends",
            "saves",
            "retention_points",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    @transaction.atomic
    def create(self, validated_data):
        points_data = validated_data.pop("retention_points", [])
        insight = Insight.objects.create(**validated_data)
        for pt in points_data:
            RetentionPoint.objects.create(insight=insight, **pt)
        return insight

    @transaction.atomic
    def update(self, instance, validated_data):
        points_data = validated_data.pop("retention_points", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if points_data is not None:
            instance.retention_points.all().delete()
            for pt in points_data:
                RetentionPoint.objects.create(insight=instance, **pt)
        return instance
