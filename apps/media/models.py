import os
import uuid
from django.db import models
from apps.common.models import SoftDeleteModel


def random_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"uploads/{instance.kind}/{uuid.uuid4().hex}{ext}"


class File(SoftDeleteModel):
    KIND_IMAGE = "image"
    KIND_VIDEO = "video"
    KIND_AUDIO = "audio"
    KIND_CHOICES = [
        (KIND_IMAGE, "Image"),
        (KIND_VIDEO, "Video"),
        (KIND_AUDIO, "Audio"),
    ]

    ROLE_REFERENCE = "reference"
    ROLE_OUTPUT = "output"
    ROLE_ASSET = "asset"
    ROLE_CHOICES = [
        (ROLE_REFERENCE, "Reference"),
        (ROLE_OUTPUT, "Output"),
        (ROLE_ASSET, "Asset"),
    ]

    UPLOAD_PENDING = "pending"
    UPLOAD_UPLOADING = "uploading"
    UPLOAD_COMPLETED = "completed"
    UPLOAD_STATUS_CHOICES = [
        (UPLOAD_PENDING, "Pending"),
        (UPLOAD_UPLOADING, "Uploading"),
        (UPLOAD_COMPLETED, "Completed"),
    ]

    video = models.ForeignKey("videos.Video", on_delete=models.CASCADE, related_name="files")
    part = models.ForeignKey(
        "parts.Part", null=True, blank=True, on_delete=models.SET_NULL, related_name="files"
    )
    kind = models.CharField(max_length=16, choices=KIND_CHOICES)
    role = models.CharField(max_length=16, choices=ROLE_CHOICES, default=ROLE_ASSET)
    upload = models.FileField(upload_to=random_upload_path, null=True, blank=True)
    external_url = models.URLField(max_length=1000, null=True, blank=True)
    size = models.BigIntegerField(default=0)
    mime = models.CharField(max_length=128, blank=True, default="")
    language = models.CharField(max_length=16, blank=True, default="")
    original_name = models.CharField(max_length=255, blank=True, default="")
    upload_status = models.CharField(
        max_length=16, choices=UPLOAD_STATUS_CHOICES, default=UPLOAD_COMPLETED
    )
    uploaded_bytes = models.BigIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.original_name or str(self.id)


class Link(SoftDeleteModel):
    KIND_TOOL = "tool"
    KIND_REFERENCE = "reference"
    KIND_POSTED = "posted"
    KIND_CHOICES = [
        (KIND_TOOL, "Tool"),
        (KIND_REFERENCE, "Reference"),
        (KIND_POSTED, "Posted"),
    ]

    video = models.ForeignKey("videos.Video", on_delete=models.CASCADE, related_name="links")
    kind = models.CharField(max_length=16, choices=KIND_CHOICES, default=KIND_REFERENCE)
    url = models.URLField(max_length=1000)
    title = models.CharField(max_length=200, blank=True, default="")
    platform = models.CharField(max_length=64, blank=True, default="")
    description = models.TextField(blank=True, default="")
    thumbnail_url = models.URLField(max_length=1000, blank=True, default="")
    author = models.CharField(max_length=120, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title or self.url
