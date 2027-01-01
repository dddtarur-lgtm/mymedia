from rest_framework import serializers
from .models import Profile


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ["id", "name", "avatar", "languages", "theme", "timezone", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class SettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ["languages", "theme", "timezone", "updated_at"]
        read_only_fields = ["updated_at"]
