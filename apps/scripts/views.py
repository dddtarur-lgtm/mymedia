from django.db import transaction
from django.db.models import Max
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Script, ScriptRow
from .serializers import ScriptRowSerializer, ScriptSerializer


class ScriptViewSet(viewsets.ModelViewSet):
    serializer_class = ScriptSerializer
    filterset_fields = ["video", "language", "is_final"]
    ordering_fields = ["version", "updated_at", "created_at"]

    def get_queryset(self):
        return Script.objects.prefetch_related("rows").all()

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def autosave(self, request, pk=None):
        script = self.get_object()
        expected_updated_at = request.data.get("expected_updated_at")
        has_conflict = False

        if expected_updated_at and expected_updated_at != script.updated_at.isoformat():
            has_conflict = True
        elif script.is_final:
            has_conflict = True

        payload = {
            "hook": request.data.get("hook", script.hook),
            "caption": request.data.get("caption", script.caption),
            "cta": request.data.get("cta", script.cta),
            "body": request.data.get("body", script.body),
            "links_json": request.data.get("links_json", script.links_json),
            "images_json": request.data.get("images_json", script.images_json),
        }
        if "rows" in request.data:
            payload["rows"] = request.data["rows"]

        if has_conflict:
            max_ver = (
                Script.objects.filter(video=script.video, language=script.language).aggregate(
                    Max("version")
                )["version__max"]
                or script.version
            )
            new_data = {
                "video": script.video_id,
                "language": script.language,
                "version": max_ver + 1,
                "is_final": False,
                **payload,
            }
            if "rows" not in new_data:
                new_data["rows"] = [
                    {
                        "order": r.order,
                        "start_s": r.start_s,
                        "end_s": r.end_s,
                        "voice": r.voice,
                        "screen_text": r.screen_text,
                        "visual": r.visual,
                        "sound": r.sound,
                    }
                    for r in script.rows.all()
                ]
            serializer = self.get_serializer(data=new_data)
            serializer.is_valid(raise_exception=True)
            new_script = serializer.save()
            return Response(
                {
                    "conflict_resolved": True,
                    "message": "Saved as a new version due to concurrent edit.",
                    "script": self.get_serializer(new_script).data,
                },
                status=status.HTTP_201_CREATED,
            )

        serializer = self.get_serializer(script, data=payload, partial=True)
        serializer.is_valid(raise_exception=True)
        updated_script = serializer.save()
        return Response(
            {
                "conflict_resolved": False,
                "script": self.get_serializer(updated_script).data,
            }
        )

    @action(detail=True, methods=["post"], url_path="new-version")
    @transaction.atomic
    def new_version(self, request, pk=None):
        source = self.get_object()
        max_ver = (
            Script.objects.filter(video=source.video, language=source.language).aggregate(
                Max("version")
            )["version__max"]
            or source.version
        )
        new_script = Script.objects.create(
            video=source.video,
            language=source.language,
            version=max_ver + 1,
            is_final=False,
            hook=source.hook,
            caption=source.caption,
            cta=source.cta,
            body=source.body,
            links_json=source.links_json,
            images_json=source.images_json,
        )
        for row in source.rows.all():
            ScriptRow.objects.create(
                script=new_script,
                order=row.order,
                start_s=row.start_s,
                end_s=row.end_s,
                voice=row.voice,
                screen_text=row.screen_text,
                visual=row.visual,
                sound=row.sound,
            )
        return Response(self.get_serializer(new_script).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="mark-final")
    @transaction.atomic
    def mark_final(self, request, pk=None):
        script = self.get_object()
        Script.objects.filter(video=script.video, language=script.language).update(is_final=False)
        script.is_final = True
        script.save(update_fields=["is_final", "updated_at"])
        return Response(self.get_serializer(script).data)

    @action(detail=True, methods=["post"], url_path="reorder-rows")
    @transaction.atomic
    def reorder_rows(self, request, pk=None):
        script = self.get_object()
        row_ids = request.data.get("row_ids", [])
        if not isinstance(row_ids, list):
            return Response({"row_ids": ["Must be a list of row IDs."]}, status=status.HTTP_400_BAD_REQUEST)
        for idx, row_id in enumerate(row_ids):
            ScriptRow.objects.filter(script=script, id=row_id).update(order=idx)
        script.refresh_from_db()
        return Response(self.get_serializer(script).data)


class ScriptRowViewSet(viewsets.ModelViewSet):
    queryset = ScriptRow.objects.all()
    serializer_class = ScriptRowSerializer
    filterset_fields = ["script"]
