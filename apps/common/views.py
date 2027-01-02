from datetime import timedelta
from django.apps import apps
from django.conf import settings
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


TRASH_MODELS = {
    "video": ("videos", "Video"),
    "part": ("parts", "Part"),
    "file": ("media", "File"),
    "link": ("media", "Link"),
}


def _get_trash_model(item_type: str):
    target = TRASH_MODELS.get(item_type)
    if not target:
        return None
    return apps.get_model(*target)


@extend_schema(responses=OpenApiTypes.OBJECT)
class HealthCheckView(APIView):
    """Verifies server health and X-Access-Key validity."""

    def get(self, request):
        return Response({"status": "ok", "version": "v1"})


@extend_schema(responses=OpenApiTypes.OBJECT)
class TrashListView(APIView):
    """Lists all soft-deleted items across Video, Part, File, and Link."""

    def get(self, request):
        retention_days = settings.VALIDATION_LIMITS.get("TRASH_RETENTION_DAYS", 30)
        items = []
        for item_type, (app_label, model_name) in TRASH_MODELS.items():
            model = apps.get_model(app_label, model_name)
            for obj in model.all_objects.filter(deleted_at__isnull=False).order_by("-deleted_at"):
                label = (
                    getattr(obj, "title", None)
                    or getattr(obj, "original_name", None)
                    or getattr(obj, "url", None)
                    or f"{item_type.title()} #{getattr(obj, 'order', obj.id)}"
                )
                items.append(
                    {
                        "type": item_type,
                        "id": str(obj.id),
                        "label": label,
                        "deleted_at": obj.deleted_at,
                        "expires_at": obj.deleted_at + timedelta(days=retention_days),
                    }
                )
        items.sort(key=lambda x: x["deleted_at"], reverse=True)
        from apps.common.pagination import StandardResultsPagination
        paginator = StandardResultsPagination()
        page = paginator.paginate_queryset(items, request, view=self)
        if page is not None:
            return paginator.get_paginated_response(page)
        return Response({"results": items, "count": len(items)})


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
class TrashRestoreView(APIView):
    """Restores a soft-deleted item from Trash."""

    def post(self, request):
        item_type = request.data.get("type")
        item_id = request.data.get("id")
        model = _get_trash_model(item_type)
        if not model:
            return Response({"type": ["Invalid trash item type."]}, status=status.HTTP_400_BAD_REQUEST)
        obj = model.all_objects.filter(id=item_id, deleted_at__isnull=False).first()
        if not obj:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        obj.restore()
        return Response({"detail": "Restored", "type": item_type, "id": str(obj.id)})


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
class TrashPurgeView(APIView):
    """Permanently deletes a soft-deleted item or all expired items (>30 days)."""

    def post(self, request):
        item_type = request.data.get("type")
        item_id = request.data.get("id")
        if bool(item_type) != bool(item_id):
            return Response(
                {"detail": "Both 'type' and 'id' are required to purge a single item."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if item_type and item_id:
            model = _get_trash_model(item_type)
            if not model:
                return Response({"type": ["Invalid trash item type."]}, status=status.HTTP_400_BAD_REQUEST)
            obj = model.all_objects.filter(id=item_id, deleted_at__isnull=False).first()
            if not obj:
                return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
            if item_type == "file" and getattr(obj, "upload", None):
                obj.upload.delete(save=False)
            obj.delete()
            return Response({"detail": "Permanently deleted"})

        # Purge all items older than retention period
        retention_days = settings.VALIDATION_LIMITS.get("TRASH_RETENTION_DAYS", 30)
        cutoff = timezone.now() - timedelta(days=retention_days)
        purged_count = 0
        for item_type, (app_label, model_name) in TRASH_MODELS.items():
            model = apps.get_model(app_label, model_name)
            qs = model.all_objects.filter(deleted_at__lte=cutoff)
            if item_type == "file":
                for f_obj in qs:
                    if getattr(f_obj, "upload", None):
                        f_obj.upload.delete(save=False)
            deleted_count, _ = qs.delete()
            purged_count += deleted_count
        return Response({"detail": "Purged expired trash", "purged_count": purged_count})
