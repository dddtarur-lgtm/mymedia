from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.common.pagination import StandardResultsPagination
from .models import Bookmark, Tag, Video
from .serializers import BookmarkSerializer, TagSerializer, VideoSerializer


class VideoViewSet(viewsets.ModelViewSet):
    serializer_class = VideoSerializer
    filterset_fields = ["status", "platform"]
    search_fields = ["title", "topic", "goal"]
    ordering_fields = ["updated_at", "created_at", "planned_at", "title"]

    def get_queryset(self):
        return (
            Video.objects.select_related("cover")
            .prefetch_related("tags", "scripts", "parts__files", "insights", "links")
            .all()
        )

    def perform_destroy(self, instance):
        instance.soft_delete()

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def duplicate(self, request, pk=None):
        source = self.get_object()
        max_len = settings.VALIDATION_LIMITS["TITLE_MAX_LENGTH"]
        suffix = " (Copy)"
        new_title = f"{source.title[: max_len - len(suffix)]}{suffix}"

        copy_video = Video.objects.create(
            title=new_title,
            topic=source.topic,
            goal=source.goal,
            platform=source.platform,
            status=Video.STATUS_IDEA,
            planned_at=source.planned_at,
            cover=source.cover,
            audio_ok=False,
            text_ok=False,
        )
        copy_video.tags.set(source.tags.all())

        for part in source.parts.filter(deleted_at__isnull=True):
            new_part = part.__class__.objects.create(
                video=copy_video,
                order=part.order,
                duration_s=part.duration_s,
                status="pending",
                problem_notes=part.problem_notes,
                link_url=part.link_url,
            )
            for prompt in part.prompts.all():
                prompt.__class__.objects.create(
                    part=new_part,
                    kind=prompt.kind,
                    version=prompt.version,
                    text=prompt.text,
                    tool=prompt.tool,
                    result_note=prompt.result_note,
                )

        for script in source.scripts.all():
            new_script = script.__class__.objects.create(
                video=copy_video,
                language=script.language,
                version=script.version,
                is_final=script.is_final,
                hook=script.hook,
                caption=script.caption,
                cta=script.cta,
                body=script.body,
                links_json=script.links_json,
                images_json=script.images_json,
            )
            for row in script.rows.all():
                row.__class__.objects.create(
                    script=new_script,
                    order=row.order,
                    start_s=row.start_s,
                    end_s=row.end_s,
                    voice=row.voice,
                    screen_text=row.screen_text,
                    visual=row.visual,
                    sound=row.sound,
                )

        return Response(self.get_serializer(copy_video).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def trash(self, request, pk=None):
        video = self.get_object()
        video.soft_delete()
        return Response({"detail": "Moved to trash", "id": str(video.id)})

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        video = Video.all_objects.filter(id=pk, deleted_at__isnull=False).first()
        if not video:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        video.restore()
        return Response(self.get_serializer(video).data)


class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    search_fields = ["name"]


class BookmarkViewSet(viewsets.ModelViewSet):
    queryset = Bookmark.objects.select_related("video", "script", "hook").all()
    serializer_class = BookmarkSerializer
    filterset_fields = ["video", "script", "hook"]


@extend_schema(responses=OpenApiTypes.OBJECT)
class DashboardView(APIView):
    """Returns dashboard counts by status and recent videos."""

    def get(self, request):
        counts_qs = Video.objects.values("status").annotate(count=Count("id"))
        status_counts = {choice[0]: 0 for choice in Video.STATUS_CHOICES}
        total = 0
        for row in counts_qs:
            status_counts[row["status"]] = row["count"]
            total += row["count"]

        trash_count = Video.all_objects.filter(deleted_at__isnull=False).count()
        recent = (
            Video.objects.select_related("cover")
            .prefetch_related("tags", "scripts", "parts__files", "insights", "links")[:5]
        )

        return Response(
            {
                "counts": {
                    **status_counts,
                    "total": total,
                    "trash": trash_count,
                },
                "recent_videos": VideoSerializer(recent, many=True, context={"request": request}).data,
            }
        )


@extend_schema(responses=OpenApiTypes.OBJECT)
class SearchView(APIView):
    """Filtered search across videos, 20 per page."""

    def get(self, request):
        qs = Video.objects.select_related("cover").prefetch_related(
            "tags", "scripts", "parts__files", "insights", "links"
        ).all()
        q = request.query_params.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(title__icontains=q)
                | Q(topic__icontains=q)
                | Q(goal__icontains=q)
                | Q(tags__name__icontains=q)
            ).distinct()

        status_param = request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)

        platform = request.query_params.get("platform")
        if platform:
            qs = qs.filter(platform=platform)

        tag = request.query_params.get("tag")
        if tag:
            qs = qs.filter(tags__name__iexact=tag)

        language = request.query_params.get("language")
        if language:
            qs = qs.filter(scripts__language=language).distinct()

        date_from = request.query_params.get("date_from")
        if date_from:
            dt = parse_datetime(date_from)
            if dt is not None:
                if timezone.is_naive(dt):
                    dt = timezone.make_aware(dt)
                qs = qs.filter(updated_at__gte=dt)
            else:
                d = parse_date(date_from)
                if d is not None:
                    qs = qs.filter(updated_at__date__gte=d)

        date_to = request.query_params.get("date_to")
        if date_to:
            dt = parse_datetime(date_to)
            if dt is not None:
                if timezone.is_naive(dt):
                    dt = timezone.make_aware(dt)
                qs = qs.filter(updated_at__lte=dt)
            else:
                d = parse_date(date_to)
                if d is not None:
                    qs = qs.filter(updated_at__date__lte=d)

        allowed_orderings = {
            "updated_at",
            "-updated_at",
            "created_at",
            "-created_at",
            "planned_at",
            "-planned_at",
            "title",
            "-title",
        }
        ordering = request.query_params.get("ordering")
        if ordering in allowed_orderings:
            qs = qs.order_by(ordering)

        paginator = StandardResultsPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = VideoSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)
