from rest_framework import serializers
from .models import Hook, Lesson, Template


class HookSerializer(serializers.ModelSerializer):
    class Meta:
        model = Hook
        fields = ["id", "text", "language", "type", "video", "retention_3s", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class TemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Template
        fields = ["id", "kind", "name", "body", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class LessonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lesson
        fields = ["id", "text", "video", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]
