from rest_framework import serializers
from .models import PlannedPost


class PlannedPostSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlannedPost
        fields = [
            "id",
            "video",
            "planned_at",
            "platform",
            "notes",
            "reminder_at",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
