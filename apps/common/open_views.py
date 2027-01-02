import ipaddress
import json
import re
import socket
import urllib.parse
import urllib.request
import uuid
from django.core.files.base import ContentFile
from django.db.models import Max
from django.http import Http404
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.calendar_plan.models import PlannedPost
from apps.calendar_plan.serializers import PlannedPostSerializer
from apps.insights.models import Insight
from apps.insights.serializers import InsightSerializer
from apps.library.models import Hook, Lesson, Template
from apps.library.serializers import HookSerializer, LessonSerializer, TemplateSerializer
from apps.media.models import File, Link
from apps.media.serializers import FileSerializer, LinkSerializer
from apps.media.services import generate_signed_file_token, validate_file_metadata
from apps.parts.models import Part
from apps.parts.serializers import PartSerializer
from apps.profile.models import Profile
from apps.profile.serializers import ProfileSerializer
from apps.scripts.models import Script
from apps.scripts.serializers import ScriptSerializer
from apps.videos.models import Video
from apps.videos.serializers import VideoSerializer
from .models import AINotification


def _log_ai_activity(
    *,
    action: str,
    entity_type: str,
    title: str,
    message: str = "",
    entity_id: str = "",
    video_id: str = "",
    platform: str = "",
):
    try:
        AINotification.objects.create(
            action=action,
            entity_type=entity_type,
            title=title[:200],
            message=message,
            entity_id=str(entity_id),
            video_id=str(video_id),
            platform=platform[:40],
        )
    except Exception:
        pass


def _video_short_code(video_id) -> str:
    raw_id = str(video_id)
    h = 0
    for ch in raw_id:
        h = (h * 31 + ord(ch)) & 0x7FFFFFFF
    return f"V-{100 + (h % 900)}"


def _resolve_video(video_ref, queryset=None):
    qs = queryset if queryset is not None else Video.objects.all()
    raw = str(video_ref).strip()
    try:
        parsed_uuid = uuid.UUID(raw)
        return get_object_or_404(qs, id=parsed_uuid)
    except ValueError:
        normalized = raw.lstrip("#").upper()
        for vid in qs.values_list("id", flat=True):
            if _video_short_code(vid) == normalized:
                return qs.get(id=vid)
        raise Http404(f"Video {video_ref} not found")


class _OpenAPIView(APIView):
    """Base view for open ingestion & fetch endpoints (no X-Access-Key required)."""

    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser, MultiPartParser, FormParser]


def _save_uploaded_media(
    request,
    *,
    video,
    part=None,
    uploaded_file=None,
    external_url="",
    kind=File.KIND_IMAGE,
    role=File.ROLE_ASSET,
):
    if uploaded_file is not None:
        raw = uploaded_file.read()
        orig_name = uploaded_file.name or f"{kind}.bin"
        detected_mime = validate_file_metadata(
            kind, orig_name, len(raw), header=raw[:32]
        )
        file_obj = File.objects.create(
            video=video,
            part=part,
            kind=kind,
            role=role,
            original_name=orig_name,
            size=len(raw),
            mime=detected_mime or getattr(uploaded_file, "content_type", "") or "",
            upload_status=File.UPLOAD_COMPLETED,
            uploaded_bytes=len(raw),
        )
        file_obj.upload.save(file_obj.original_name, ContentFile(raw), save=True)
    elif external_url:
        file_obj = File.objects.create(
            video=video,
            part=part,
            kind=kind,
            role=role,
            external_url=external_url,
            original_name=external_url.split("/")[-1][:200] or f"{kind}_link",
            size=0,
            upload_status=File.UPLOAD_COMPLETED,
            uploaded_bytes=0,
        )
    else:
        return None, None

    token = generate_signed_file_token(str(file_obj.id))
    download_url = request.build_absolute_uri(
        f"/api/v1/files/{file_obj.id}/download/?token={token}"
    )
    return file_obj, download_url


@extend_schema(responses=OpenApiTypes.OBJECT)
class OpenOverviewView(_OpenAPIView):
    """Single-call overview of studio profile, videos, calendar, and library."""

    def get(self, request):
        profile = Profile.objects.first()
        videos = Video.objects.select_related("cover").prefetch_related(
            "tags", "scripts", "parts__files", "insights", "links"
        )[:25]
        upcoming = PlannedPost.objects.all().order_by("planned_at")[:20]
        return Response(
            {
                "profile": ProfileSerializer(profile).data if profile else None,
                "videos_count": Video.objects.count(),
                "videos": VideoSerializer(
                    videos, many=True, context={"request": request}
                ).data,
                "upcoming_posts": PlannedPostSerializer(upcoming, many=True).data,
                "library_counts": {
                    "hooks": Hook.objects.count(),
                    "templates": Template.objects.count(),
                    "lessons": Lesson.objects.count(),
                },
            }
        )


@extend_schema_view(
    get=extend_schema(operation_id="open_videos_list", responses=OpenApiTypes.OBJECT),
    post=extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT),
)
class OpenVideosView(_OpenAPIView):
    """List or create videos directly without auth."""

    def get(self, request):
        from apps.common.pagination import StandardResultsPagination

        qs = Video.objects.select_related("cover").prefetch_related(
            "tags", "scripts", "parts__files", "insights", "links"
        )
        paginator = StandardResultsPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        if page is not None:
            serializer = VideoSerializer(page, many=True, context={"request": request})
            return paginator.get_paginated_response(serializer.data)
        return Response(
            {
                "results": VideoSerializer(
                    qs[:50], many=True, context={"request": request}
                ).data
            }
        )

    def post(self, request):
        serializer = VideoSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        video = serializer.save()
        _log_ai_activity(
            action="created",
            entity_type="video",
            title=f"AI added video: {video.title}",
            message=f"{_video_short_code(video.id)} • {video.status.title()}",
            entity_id=video.id,
            video_id=video.id,
            platform=video.platform,
        )
        return Response(
            VideoSerializer(video, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
class OpenVideoDetailView(_OpenAPIView):
    """Get full bundle (video + script + parts + links + files + insights), update, or delete."""

    def get(self, request, video_id):
        video = _resolve_video(
            video_id,
            Video.objects.select_related("cover").prefetch_related(
                "tags", "scripts", "parts__files", "parts__prompts", "insights", "links"
            ),
        )
        script = Script.objects.filter(video=video).order_by("-version").first()
        parts = Part.objects.filter(video=video).prefetch_related("prompts").order_by("order")
        links = Link.objects.filter(video=video)
        files = File.objects.filter(video=video)
        insights = Insight.objects.filter(video=video)
        planned_posts = PlannedPost.objects.filter(video=video)

        return Response(
            {
                "video": VideoSerializer(video, context={"request": request}).data,
                "script": ScriptSerializer(script).data if script else None,
                "parts": PartSerializer(parts, many=True).data,
                "links": LinkSerializer(links, many=True).data,
                "files": FileSerializer(files, many=True).data,
                "insights": InsightSerializer(insights, many=True).data,
                "planned_posts": PlannedPostSerializer(planned_posts, many=True).data,
            }
        )

    def patch(self, request, video_id):
        video = _resolve_video(video_id)
        serializer = VideoSerializer(
            video, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        _log_ai_activity(
            action="updated",
            entity_type="video",
            title=f"AI updated video: {updated.title}",
            message=f"#{_video_short_code(updated.id)} • {updated.status.title()}",
            entity_id=updated.id,
            video_id=updated.id,
            platform=updated.platform,
        )
        return Response(VideoSerializer(updated, context={"request": request}).data)

    def delete(self, request, video_id):
        video = _resolve_video(video_id)
        video.soft_delete()
        return Response({"detail": "Moved to trash", "id": str(video.id)})


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
class OpenVideoScriptView(_OpenAPIView):
    """Get or upsert a video's script (body, links, images) in one call."""

    def get(self, request, video_id):
        video = _resolve_video(video_id)
        script = Script.objects.filter(video=video).order_by("-version").first()
        if script is None:
            return Response(
                {"video": str(video.id), "body": "", "links_json": [], "images_json": []}
            )
        return Response(ScriptSerializer(script).data)

    def post(self, request, video_id):
        video = _resolve_video(video_id)
        language = str(request.data.get("language") or "en")
        script = Script.objects.filter(video=video, language=language).order_by("-version").first()
        if script is None:
            script = Script.objects.create(video=video, language=language, version=1)

        if "body" in request.data:
            script.body = str(request.data.get("body") or "")
        elif "text" in request.data:
            script.body = str(request.data.get("text") or "")

        if "hook" in request.data:
            script.hook = str(request.data.get("hook") or "")
        if "caption" in request.data:
            script.caption = str(request.data.get("caption") or "")
        if "cta" in request.data:
            script.cta = str(request.data.get("cta") or "")
        if "is_final" in request.data:
            raw_is_final = request.data.get("is_final")
            script.is_final = (
                raw_is_final.strip().lower() in ("1", "true", "yes")
                if isinstance(raw_is_final, str)
                else bool(raw_is_final)
            )

        raw_links = request.data.get("links") or request.data.get("links_json")
        if isinstance(raw_links, list):
            normalized_links = []
            for item in raw_links:
                if isinstance(item, str):
                    normalized_links.append({"url": item, "title": "", "platform": "Web"})
                elif isinstance(item, dict) and item.get("url"):
                    normalized_links.append(item)
            script.links_json = normalized_links

        images = list(script.images_json or [])
        raw_images = request.data.get("images") or request.data.get("images_json")
        if isinstance(raw_images, list):
            images = [str(x) for x in raw_images if str(x).strip()]

        for uploaded in request.FILES.getlist("image") + request.FILES.getlist("images"):
            _, download_url = _save_uploaded_media(
                request,
                video=video,
                uploaded_file=uploaded,
                kind=File.KIND_IMAGE,
                role=File.ROLE_REFERENCE,
            )
            if download_url:
                images.append(download_url)

        script.images_json = images
        script.save()
        _log_ai_activity(
            action="updated",
            entity_type="script",
            title=f"AI updated script for {video.title}",
            message=f"Language: {script.language.upper()} • v{script.version}",
            entity_id=script.id,
            video_id=video.id,
            platform=video.platform,
        )
        return Response(ScriptSerializer(script).data, status=status.HTTP_200_OK)


def _attach_part_media(request, video, part):
    ref_file = request.FILES.get("reference_image")
    ref_url = str(request.data.get("reference_image_url") or "")
    if ref_file or ref_url:
        _save_uploaded_media(
            request,
            video=video,
            part=part,
            uploaded_file=ref_file,
            external_url=ref_url,
            kind=File.KIND_IMAGE,
            role=File.ROLE_REFERENCE,
        )

    out_img = request.FILES.get("output_image")
    out_img_url = str(request.data.get("output_image_url") or "")
    if out_img or out_img_url:
        _save_uploaded_media(
            request,
            video=video,
            part=part,
            uploaded_file=out_img,
            external_url=out_img_url,
            kind=File.KIND_IMAGE,
            role=File.ROLE_OUTPUT,
        )

    out_vid = request.FILES.get("output_video")
    out_vid_url = str(request.data.get("output_video_url") or "")
    if out_vid or out_vid_url:
        _save_uploaded_media(
            request,
            video=video,
            part=part,
            uploaded_file=out_vid,
            external_url=out_vid_url,
            kind=File.KIND_VIDEO,
            role=File.ROLE_OUTPUT,
        )


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
class OpenVideoPartsView(_OpenAPIView):
    """List or add parts (with text, status, link_url, reference_image, output_image, output_video)."""

    def get(self, request, video_id):
        video = _resolve_video(video_id)
        parts = Part.objects.filter(video=video).order_by("order")
        return Response({"results": PartSerializer(parts, many=True).data})

    def post(self, request, video_id):
        video = _resolve_video(video_id)
        max_order = Part.objects.filter(video=video).aggregate(Max("order"))["order__max"] or 0
        try:
            order = int(request.data.get("order") or (max_order + 1))
            duration_s = int(request.data.get("duration_s") or 8)
        except (TypeError, ValueError):
            return Response(
                {"detail": "order and duration_s must be integers."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        part_status = str(request.data.get("status") or Part.STATUS_PENDING)
        valid_statuses = {choice[0] for choice in Part.STATUS_CHOICES}
        if part_status not in valid_statuses:
            return Response(
                {"status": [f'"{part_status}" is not a valid choice.']},
                status=status.HTTP_400_BAD_REQUEST,
            )
        notes = str(request.data.get("problem_notes") or request.data.get("text") or "")
        link_url = str(request.data.get("link_url") or request.data.get("link") or "")

        part = Part.objects.create(
            video=video,
            order=order,
            duration_s=max(1, min(60, duration_s)),
            status=part_status,
            problem_notes=notes,
            link_url=link_url,
        )
        _attach_part_media(request, video, part)
        _log_ai_activity(
            action="created",
            entity_type="part",
            title=f"AI added Part {part.order} to {video.title}",
            message=f"{part.duration_s}s • {part.status}",
            entity_id=part.id,
            video_id=video.id,
            platform=video.platform,
        )
        return Response(PartSerializer(part).data, status=status.HTTP_201_CREATED)


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
class OpenVideoPartDetailView(_OpenAPIView):
    """Update or delete a specific part by ID."""

    def patch(self, request, video_id, part_id):
        video = _resolve_video(video_id)
        part = get_object_or_404(Part, id=part_id, video=video)

        if "order" in request.data:
            try:
                part.order = int(request.data["order"])
            except (TypeError, ValueError):
                return Response({"detail": "order must be an integer."}, status=status.HTTP_400_BAD_REQUEST)
        if "duration_s" in request.data:
            try:
                part.duration_s = max(1, min(60, int(request.data["duration_s"])))
            except (TypeError, ValueError):
                return Response({"detail": "duration_s must be an integer."}, status=status.HTTP_400_BAD_REQUEST)
        if "status" in request.data:
            new_status = str(request.data["status"])
            valid_statuses = {choice[0] for choice in Part.STATUS_CHOICES}
            if new_status not in valid_statuses:
                return Response(
                    {"status": [f'"{new_status}" is not a valid choice.']},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            part.status = new_status
        if "problem_notes" in request.data or "text" in request.data:
            part.problem_notes = str(request.data.get("problem_notes") or request.data.get("text") or "")
        if "link_url" in request.data or "link" in request.data:
            part.link_url = str(request.data.get("link_url") or request.data.get("link") or "")

        part.save()
        _attach_part_media(request, video, part)
        _log_ai_activity(
            action="updated",
            entity_type="part",
            title=f"AI updated Part {part.order} of {video.title}",
            message=f"{part.duration_s}s • {part.status}",
            entity_id=part.id,
            video_id=video.id,
            platform=video.platform,
        )
        return Response(PartSerializer(part).data)

    def delete(self, request, video_id, part_id):
        video = _resolve_video(video_id)
        part = get_object_or_404(Part, id=part_id, video=video)
        part.soft_delete()
        return Response({"detail": "Moved to trash", "id": str(part.id)})


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
class OpenVideoImagesView(_OpenAPIView):
    """List or directly upload an image (or external image URL) for a video/part."""

    def get(self, request, video_id):
        video = _resolve_video(video_id)
        files = File.objects.filter(video=video, kind=File.KIND_IMAGE)
        return Response({"results": FileSerializer(files, many=True).data})

    def post(self, request, video_id):
        video = _resolve_video(video_id)
        part = None
        part_id = request.data.get("part") or request.data.get("part_id")
        if part_id:
            part = get_object_or_404(Part, id=part_id, video=video)

        role = str(request.data.get("role") or File.ROLE_REFERENCE)
        uploaded = request.FILES.get("file") or request.FILES.get("image")
        ext_url = str(request.data.get("image_url") or request.data.get("external_url") or "")

        file_obj, download_url = _save_uploaded_media(
            request,
            video=video,
            part=part,
            uploaded_file=uploaded,
            external_url=ext_url,
            kind=File.KIND_IMAGE,
            role=role,
        )
        if file_obj is None:
            return Response(
                {"error": "Provide multipart 'file'/'image' or 'image_url'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = FileSerializer(file_obj).data
        data["download_url"] = download_url
        _log_ai_activity(
            action="created",
            entity_type="image",
            title=f"AI added image to {video.title}",
            message=file_obj.original_name,
            entity_id=file_obj.id,
            video_id=video.id,
            platform=video.platform,
        )
        return Response(data, status=status.HTTP_201_CREATED)


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
class OpenVideoLinksView(_OpenAPIView):
    """List or add links directly to a video."""

    def get(self, request, video_id):
        video = _resolve_video(video_id)
        links = Link.objects.filter(video=video)
        return Response({"results": LinkSerializer(links, many=True).data})

    def post(self, request, video_id):
        video = _resolve_video(video_id)
        payload = dict(request.data)
        payload["video"] = str(video.id)
        serializer = LinkSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        link = serializer.save()
        _log_ai_activity(
            action="created",
            entity_type="link",
            title=f"AI added link to {video.title}",
            message=link.title or link.url,
            entity_id=link.id,
            video_id=video.id,
            platform=link.platform or video.platform,
        )
        return Response(LinkSerializer(link).data, status=status.HTTP_201_CREATED)


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
class OpenVideoInsightsView(_OpenAPIView):
    """List or enter insights/analytics for a video."""

    def get(self, request, video_id):
        video = _resolve_video(video_id)
        insights = Insight.objects.filter(video=video)
        return Response({"results": InsightSerializer(insights, many=True).data})

    def post(self, request, video_id):
        video = _resolve_video(video_id)
        payload = dict(request.data)
        payload["video"] = str(video.id)
        serializer = InsightSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        insight = serializer.save()
        _log_ai_activity(
            action="created",
            entity_type="insight",
            title=f"AI added insights for {video.title}",
            message=f"{insight.views} views • {insight.retention_3s}% 3s retention",
            entity_id=insight.id,
            video_id=video.id,
            platform=video.platform,
        )
        return Response(InsightSerializer(insight).data, status=status.HTTP_201_CREATED)


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
class OpenCalendarView(_OpenAPIView):
    """List planned posts or schedule a video."""

    def get(self, request):
        posts = PlannedPost.objects.all().order_by("planned_at")[:50]
        return Response({"results": PlannedPostSerializer(posts, many=True).data})

    def post(self, request):
        serializer = PlannedPostSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = serializer.save()
        _log_ai_activity(
            action="created",
            entity_type="calendar",
            title=f"AI scheduled {post.video.title}",
            message=f"{post.planned_at.strftime('%b %d, %H:%M')} • {post.platform}",
            entity_id=post.id,
            video_id=post.video_id,
            platform=post.platform,
        )
        return Response(PlannedPostSerializer(post).data, status=status.HTTP_201_CREATED)


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
class OpenLibraryView(_OpenAPIView):
    """Fetch all hooks, templates, and lessons, or create a new library item."""

    def get(self, request):
        return Response(
            {
                "hooks": HookSerializer(Hook.objects.all(), many=True).data,
                "templates": TemplateSerializer(Template.objects.all(), many=True).data,
                "lessons": LessonSerializer(Lesson.objects.all(), many=True).data,
            }
        )

    def post(self, request):
        item_type = str(request.data.get("item_type") or "hook").lower()
        if item_type == "hook":
            serializer = HookSerializer(data=request.data)
        elif item_type in ("prompt_template", "text_style", "template"):
            payload = dict(request.data)
            if "kind" not in payload:
                if item_type == "prompt_template":
                    payload["kind"] = Template.KIND_PROMPT
                elif item_type == "text_style":
                    payload["kind"] = Template.KIND_TEXT_STYLE
            serializer = TemplateSerializer(data=payload)
        elif item_type == "lesson":
            serializer = LessonSerializer(data=request.data)
        else:
            return Response(
                {"detail": "item_type must be hook, prompt_template, text_style, or lesson."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer.is_valid(raise_exception=True)
        created = serializer.save()
        _log_ai_activity(
            action="created",
            entity_type="library",
            title=f"AI added {item_type.replace('_', ' ')} to Library",
            message=str(getattr(created, "name", "") or getattr(created, "text", ""))[:120],
            entity_id=getattr(created, "id", ""),
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


@extend_schema(responses=OpenApiTypes.OBJECT)
class OpenNotificationsView(_OpenAPIView):
    """List recent AI activity notifications for the mobile app."""

    def get(self, request):
        items = AINotification.objects.all()[:50]
        return Response(
            {
                "results": [
                    {
                        "id": str(n.id),
                        "action": n.action,
                        "entity_type": n.entity_type,
                        "entity_id": n.entity_id,
                        "video_id": n.video_id or None,
                        "title": n.title,
                        "message": n.message,
                        "platform": n.platform,
                        "created_at": n.created_at.isoformat(),
                    }
                    for n in items
                ]
            }
        )


def _validate_public_http_url(url: str):
    """Ensure URL is http/https and does not resolve to private/loopback/link-local IPs."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Invalid URL scheme or host.")
    infos = socket.getaddrinfo(parsed.hostname, None)
    if not infos:
        raise ValueError("Unable to resolve host.")
    for info in infos:
        ip_str = info[4][0]
        ip_obj = ipaddress.ip_address(ip_str)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
            or ip_obj.is_unspecified
        ):
            raise ValueError("Disallowed target IP address.")


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_public_http_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


@extend_schema(responses=OpenApiTypes.OBJECT)
class OpenUnfurlView(_OpenAPIView):
    """Server-side link metadata unfurling (Instagram, YouTube, TikTok, Web)."""

    def get(self, request):
        url = str(request.query_params.get("url") or "").strip()
        if not url:
            return Response({"detail": "Query param 'url' is required."}, status=status.HTTP_400_BAD_REQUEST)
        if not url.startswith(("http://", "https://")):
            url = f"https://{url}"

        try:
            _validate_public_http_url(url)
        except (ValueError, socket.gaierror):
            return Response({"detail": "Invalid or disallowed URL."}, status=status.HTTP_400_BAD_REQUEST)

        lower = url.lower()
        platform = (
            "Instagram" if "instagram.com" in lower or "instagr.am" in lower
            else "YouTube" if "youtube.com" in lower or "youtu.be" in lower
            else "TikTok" if "tiktok.com" in lower
            else "Web"
        )

        title = ""
        description = ""
        thumbnail_url = ""
        author = ""

        # 1. Try Microlink API
        try:
            ml_url = "https://api.microlink.io?" + urllib.parse.urlencode({"url": url})
            req = urllib.request.Request(ml_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                body = json.loads(resp.read().decode("utf-8", "ignore"))
            if body.get("status") == "success" and isinstance(body.get("data"), dict):
                d = body["data"]
                title = str(d.get("title") or "").strip()
                description = str(d.get("description") or "").strip()
                author = str(d.get("author") or d.get("publisher") or "").strip()
                img = d.get("image")
                if isinstance(img, dict) and img.get("url"):
                    thumbnail_url = str(img["url"]).strip()
        except Exception:
            pass

        # 2. Direct OG fallback if anything is missing
        if not title or not thumbnail_url:
            try:
                ua = (
                    "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)"
                    if platform == "Instagram"
                    else "Mozilla/5.0 (compatible; MyMediaBot/1.0)"
                )
                req = urllib.request.Request(url, headers={"User-Agent": ua})
                opener = urllib.request.build_opener(_SafeRedirectHandler())
                with opener.open(req, timeout=8) as resp:
                    html = resp.read().decode("utf-8", "ignore")
                if not title:
                    m = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']*)', html, re.I)
                    if m:
                        title = m.group(1).strip()
                if not description:
                    m = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']*)', html, re.I)
                    if m:
                        description = m.group(1).strip()
                if not thumbnail_url:
                    m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']*)', html, re.I)
                    if m:
                        thumbnail_url = m.group(1).strip()
            except Exception:
                pass

        return Response(
            {
                "url": url,
                "platform": platform,
                "title": title,
                "description": description,
                "thumbnail_url": thumbnail_url or None,
                "author": author,
            }
        )
