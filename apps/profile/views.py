from django.apps import apps
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Profile
from .serializers import ProfileSerializer, SettingsSerializer


class ProfileView(APIView):
    """Retrieve or update the single user's profile."""

    serializer_class = ProfileSerializer

    def get(self, request):
        profile = Profile.get_solo()
        return Response(ProfileSerializer(profile, context={"request": request}).data)

    def put(self, request):
        profile = Profile.get_solo()
        serializer = ProfileSerializer(profile, data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def patch(self, request):
        profile = Profile.get_solo()
        serializer = ProfileSerializer(profile, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class SettingsView(APIView):
    """Retrieve or update app settings (languages, theme, timezone)."""

    serializer_class = SettingsSerializer

    def get(self, request):
        profile = Profile.get_solo()
        return Response(SettingsSerializer(profile).data)

    def patch(self, request):
        profile = Profile.get_solo()
        serializer = SettingsSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ExportDataView(APIView):
    """Export all user data as JSON (excluding encrypted tokens)."""

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        export_specs = [
            ("profile", "profile", "Profile", ["id", "name", "languages", "theme", "timezone", "created_at", "updated_at"]),
            ("tags", "videos", "Tag", ["id", "name", "created_at", "updated_at"]),
            ("videos", "videos", "Video", ["id", "title", "topic", "goal", "platform", "status", "planned_at", "posted_at", "cover_id", "audio_ok", "text_ok", "deleted_at", "created_at", "updated_at"]),
            ("bookmarks", "videos", "Bookmark", ["id", "video_id", "script_id", "hook_id", "created_at", "updated_at"]),
            ("scripts", "scripts", "Script", ["id", "video_id", "language", "version", "is_final", "hook", "caption", "cta", "body", "links_json", "images_json", "created_at", "updated_at"]),
            ("script_rows", "scripts", "ScriptRow", ["id", "script_id", "order", "start_s", "end_s", "voice", "screen_text", "visual", "sound", "created_at", "updated_at"]),
            ("parts", "parts", "Part", ["id", "video_id", "order", "duration_s", "status", "problem_notes", "link_url", "deleted_at", "created_at", "updated_at"]),
            ("prompts", "parts", "Prompt", ["id", "part_id", "kind", "version", "text", "tool", "result_note", "created_at", "updated_at"]),
            ("files", "media", "File", ["id", "video_id", "part_id", "kind", "role", "external_url", "size", "mime", "language", "original_name", "upload_status", "deleted_at", "created_at", "updated_at"]),
            ("links", "media", "Link", ["id", "video_id", "kind", "url", "title", "platform", "description", "thumbnail_url", "author", "deleted_at", "created_at", "updated_at"]),
            ("insights", "insights", "Insight", ["id", "video_id", "language", "captured_at", "views", "avg_watch_s", "retention_3s", "likes", "sends", "saves", "created_at", "updated_at"]),
            ("retention_points", "insights", "RetentionPoint", ["id", "insight_id", "second", "percent", "created_at", "updated_at"]),
            ("hooks", "library", "Hook", ["id", "text", "language", "type", "video_id", "retention_3s", "created_at", "updated_at"]),
            ("templates", "library", "Template", ["id", "kind", "name", "body", "created_at", "updated_at"]),
            ("lessons", "library", "Lesson", ["id", "text", "video_id", "created_at", "updated_at"]),
            ("planned_posts", "calendar_plan", "PlannedPost", ["id", "video_id", "planned_at", "platform", "notes", "reminder_at", "status", "created_at", "updated_at"]),
            ("social_accounts", "publishing", "SocialAccount", ["id", "ig_user_id", "username", "account_type", "expires_at", "created_at", "updated_at"]),
            ("publications", "publishing", "Publication", ["id", "video_id", "type", "caption", "state", "idempotency_key", "media_id", "url", "error", "scheduled_at", "created_at", "updated_at"]),
        ]

        payload = {}
        for key, app_label, model_name, fields in export_specs:
            model = apps.get_model(app_label, model_name)
            manager = getattr(model, "all_objects", model.objects)
            payload[key] = list(manager.values(*fields))

        return Response(payload)


class DeleteAllDataView(APIView):
    """Permanently delete all records, uploaded files, and Instagram tokens."""

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    @transaction.atomic
    def post(self, request):
        if request.data.get("confirm") is not True:
            return Response(
                {"confirm": ["Must be true to permanently delete all data."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Delete stored files from disk first
        FileModel = apps.get_model("media", "File")
        for f in FileModel.all_objects.all():
            if f.upload:
                f.upload.delete(save=False)

        for profile in Profile.objects.all():
            if profile.avatar:
                profile.avatar.delete(save=False)

        models_to_clear = [
            ("publishing", "Publication"),
            ("publishing", "SocialAccount"),
            ("calendar_plan", "PlannedPost"),
            ("insights", "RetentionPoint"),
            ("insights", "Insight"),
            ("videos", "Bookmark"),
            ("library", "Lesson"),
            ("library", "Template"),
            ("library", "Hook"),
            ("media", "Link"),
            ("media", "File"),
            ("parts", "Prompt"),
            ("parts", "Part"),
            ("scripts", "ScriptRow"),
            ("scripts", "Script"),
            ("videos", "Video"),
            ("videos", "Tag"),
            ("profile", "Profile"),
        ]
        for app_label, model_name in models_to_clear:
            model = apps.get_model(app_label, model_name)
            manager = getattr(model, "all_objects", model.objects)
            manager.all().delete()

        return Response({"detail": "All data deleted."})
