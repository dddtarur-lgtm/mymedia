from django.core.files.base import ContentFile
from django.db.models import Max
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.media.models import File, Link
from apps.media.serializers import FileSerializer, LinkSerializer
from apps.media.services import generate_signed_file_token
from apps.parts.models import Part
from apps.parts.serializers import PartSerializer
from apps.scripts.models import Script
from apps.scripts.serializers import ScriptSerializer
from apps.videos.models import Video
from apps.videos.serializers import VideoSerializer


class _OpenAPIView(APIView):
    """Base view for open ingestion endpoints (no X-Access-Key required)."""

    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser, MultiPartParser, FormParser]


def _save_uploaded_media(request, *, video, part=None, uploaded_file=None, external_url="", kind=File.KIND_IMAGE, role=File.ROLE_ASSET):
    if uploaded_file is not None:
        raw = uploaded_file.read()
        file_obj = File.objects.create(
            video=video,
            part=part,
            kind=kind,
            role=role,
            original_name=uploaded_file.name or f"{kind}.bin",
            size=len(raw),
            mime=getattr(uploaded_file, "content_type", "") or "",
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


class OpenVideosView(_OpenAPIView):
    """List or create videos directly without auth."""

    def get(self, request):
        videos = Video.objects.all()[:50]
        return Response({"results": VideoSerializer(videos, many=True).data})

    def post(self, request):
        serializer = VideoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        video = serializer.save()
        return Response(VideoSerializer(video).data, status=status.HTTP_201_CREATED)


class OpenVideoScriptView(_OpenAPIView):
    """Get or upsert a video's script (body, links, images) in one call."""

    def get(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
        script = Script.objects.filter(video=video).order_by("-version").first()
        if script is None:
            return Response({"video": str(video.id), "body": "", "links_json": [], "images_json": []})
        return Response(ScriptSerializer(script).data)

    def post(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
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

        # Accept links as list of dicts or URLs
        raw_links = request.data.get("links") or request.data.get("links_json")
        if isinstance(raw_links, list):
            normalized_links = []
            for item in raw_links:
                if isinstance(item, str):
                    normalized_links.append({"url": item, "title": "", "platform": "Web"})
                elif isinstance(item, dict) and item.get("url"):
                    normalized_links.append(item)
            script.links_json = normalized_links

        # Accept images as list of URLs and/or uploaded multipart image(s)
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
        return Response(ScriptSerializer(script).data, status=status.HTTP_200_OK)


class OpenVideoPartsView(_OpenAPIView):
    """List or add parts (with text, status, link_url, reference_image, output_image, output_video)."""

    def get(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
        parts = Part.objects.filter(video=video).order_by("order")
        return Response({"results": PartSerializer(parts, many=True).data})

    def post(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
        max_order = Part.objects.filter(video=video).aggregate(Max("order"))["order__max"] or 0
        order = int(request.data.get("order") or (max_order + 1))
        duration_s = int(request.data.get("duration_s") or 8)
        part_status = str(request.data.get("status") or Part.STATUS_PENDING)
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

        # Optional attached reference image, output image, or output video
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

        return Response(PartSerializer(part).data, status=status.HTTP_201_CREATED)


class OpenVideoImagesView(_OpenAPIView):
    """List or directly upload an image (or external image URL) for a video/part."""

    def get(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
        files = File.objects.filter(video=video, kind=File.KIND_IMAGE)
        return Response({"results": FileSerializer(files, many=True).data})

    def post(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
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
        return Response(data, status=status.HTTP_201_CREATED)


class OpenVideoLinksView(_OpenAPIView):
    """List or add links directly to a video."""

    def get(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
        links = Link.objects.filter(video=video)
        return Response({"results": LinkSerializer(links, many=True).data})

    def post(self, request, video_id):
        video = get_object_or_404(Video, id=video_id)
        payload = dict(request.data)
        payload["video"] = str(video.id)
        serializer = LinkSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        link = serializer.save()
        return Response(LinkSerializer(link).data, status=status.HTTP_201_CREATED)
