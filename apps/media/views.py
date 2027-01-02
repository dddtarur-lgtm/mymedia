import mimetypes
import os
import tempfile
from django.conf import settings
from django.core.files import File as DjangoFile
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from apps.common.throttling import UploadRateThrottle
from apps.parts.models import Part
from apps.videos.models import Video
from .models import File, Link, random_upload_path
from .serializers import FileSerializer, LinkSerializer, StartUploadSerializer
from .services import (
    generate_signed_file_token,
    validate_file_metadata,
    verify_signed_file_token,
)


class FileViewSet(viewsets.ModelViewSet):
    serializer_class = FileSerializer
    filterset_fields = ["video", "part", "kind", "role", "language", "upload_status"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        return File.objects.all()

    def perform_destroy(self, instance):
        instance.soft_delete()

    @action(detail=False, methods=["post"], url_path="start-upload", throttle_classes=[UploadRateThrottle])
    def start_upload(self, request):
        serializer = StartUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        video = get_object_or_404(Video, id=data["video"])
        part = None
        if data.get("part"):
            part = get_object_or_404(Part, id=data["part"], video=video)

        validate_file_metadata(data["kind"], data["original_name"], data["size"])

        file_obj = File.objects.create(
            video=video,
            part=part,
            kind=data["kind"],
            role=data["role"],
            original_name=data["original_name"],
            size=data["size"],
            mime=data.get("mime", ""),
            language=data.get("language", ""),
            upload_status=File.UPLOAD_PENDING,
            uploaded_bytes=0,
        )
        return Response(FileSerializer(file_obj).data, status=status.HTTP_201_CREATED)

    def _staging_path(self, file_id) -> str:
        staging_dir = os.path.join(tempfile.gettempdir(), "mymedia_uploads")
        os.makedirs(staging_dir, exist_ok=True)
        return os.path.join(staging_dir, f"{file_id}.part")

    @action(detail=True, methods=["post"], url_path="resume-upload", throttle_classes=[UploadRateThrottle])
    def resume_upload(self, request, pk=None):
        file_obj = self.get_object()
        chunk = request.FILES.get("file")
        if not chunk:
            return Response({"file": ["No file chunk provided."]}, status=status.HTTP_400_BAD_REQUEST)

        chunk_bytes = chunk.read()
        limits = settings.VALIDATION_LIMITS
        max_bytes = (
            limits.get("VIDEO_MAX_BYTES", 200 * 1024 * 1024)
            if file_obj.kind == File.KIND_VIDEO
            else limits.get("AUDIO_MAX_BYTES", 50 * 1024 * 1024)
            if file_obj.kind == File.KIND_AUDIO
            else limits.get("IMAGE_MAX_BYTES", 20 * 1024 * 1024)
        )
        if (file_obj.uploaded_bytes + len(chunk_bytes)) > max_bytes:
            return Response(
                {"file": ["Upload exceeds maximum allowed file size."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        staging_path = self._staging_path(file_obj.id)
        with open(staging_path, "ab") as staging_file:
            staging_file.write(chunk_bytes)

        file_obj.uploaded_bytes += len(chunk_bytes)
        file_obj.upload_status = File.UPLOAD_UPLOADING
        file_obj.save(update_fields=["uploaded_bytes", "upload_status", "updated_at"])
        return Response(FileSerializer(file_obj).data)

    @action(detail=True, methods=["post"], url_path="finish-upload", throttle_classes=[UploadRateThrottle])
    def finish_upload(self, request, pk=None):
        file_obj = self.get_object()
        staging_path = self._staging_path(file_obj.id)

        if os.path.exists(staging_path):
            actual_size = os.path.getsize(staging_path)
            with open(staging_path, "rb") as staging_file:
                header = staging_file.read(32)
            detected_mime = validate_file_metadata(
                file_obj.kind,
                file_obj.original_name or "upload.bin",
                actual_size,
                header=header,
            )
            rel_path = random_upload_path(file_obj, file_obj.original_name or "upload.bin")
            try:
                with open(staging_path, "rb") as staging_file:
                    file_obj.upload.save(
                        rel_path.split("/")[-1],
                        DjangoFile(staging_file),
                        save=False,
                    )
            finally:
                if os.path.exists(staging_path):
                    os.remove(staging_path)
        elif file_obj.upload:
            file_obj.upload.open("rb")
            try:
                header = file_obj.upload.read(32)
                actual_size = file_obj.upload.size
            finally:
                file_obj.upload.close()
            detected_mime = validate_file_metadata(
                file_obj.kind, file_obj.original_name or file_obj.upload.name, actual_size, header=header
            )
        else:
            return Response({"file": ["No uploaded data found."]}, status=status.HTTP_400_BAD_REQUEST)

        file_obj.size = actual_size
        file_obj.uploaded_bytes = actual_size
        if detected_mime:
            file_obj.mime = detected_mime
        file_obj.upload_status = File.UPLOAD_COMPLETED
        file_obj.save(update_fields=["upload", "size", "uploaded_bytes", "mime", "upload_status", "updated_at"])
        return Response(FileSerializer(file_obj).data)

    @action(detail=True, methods=["get"], url_path="signed-link")
    def signed_link(self, request, pk=None):
        file_obj = self.get_object()
        token = generate_signed_file_token(str(file_obj.id))
        expires_in = settings.VALIDATION_LIMITS.get("SIGNED_LINK_EXPIRY_SECONDS", 3600)
        download_url = request.build_absolute_uri(
            f"/api/v1/files/{file_obj.id}/download/?token={token}"
        )
        return Response({"url": download_url, "token": token, "expires_in": expires_in})

    @action(
        detail=True,
        methods=["get"],
        url_path="download",
        authentication_classes=[],
        permission_classes=[AllowAny],
    )
    def download(self, request, pk=None):
        file_obj = self.get_object()
        token = request.query_params.get("token", "")
        if not token or not verify_signed_file_token(token, str(file_obj.id)):
            return Response(
                {"detail": "Invalid or expired signed link."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not file_obj.upload:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        content_type = file_obj.mime or mimetypes.guess_type(file_obj.original_name)[0] or "application/octet-stream"
        try:
            return FileResponse(file_obj.upload.open("rb"), content_type=content_type)
        except FileNotFoundError:
            return Response({"detail": "File blob missing"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        file_obj = File.all_objects.filter(id=pk, deleted_at__isnull=False).first()
        if not file_obj:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        file_obj.restore()
        return Response(FileSerializer(file_obj).data)


class LinkViewSet(viewsets.ModelViewSet):
    queryset = Link.objects.all()
    serializer_class = LinkSerializer
    filterset_fields = ["video", "kind"]

    def perform_destroy(self, instance):
        instance.soft_delete()

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        link = Link.all_objects.filter(id=pk, deleted_at__isnull=False).first()
        if not link:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        link.restore()
        return Response(LinkSerializer(link).data)
