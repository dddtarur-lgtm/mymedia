from django.db import models
from apps.common.models import BaseModel


class PlannedPost(BaseModel):
    STATUS_PLANNED = "planned"
    STATUS_REMINDED = "reminded"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_PLANNED, "Planned"),
        (STATUS_REMINDED, "Reminded"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    video = models.ForeignKey("videos.Video", on_delete=models.CASCADE, related_name="planned_posts")
    planned_at = models.DateTimeField()
    platform = models.CharField(max_length=64, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    reminder_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PLANNED)

    class Meta:
        ordering = ["planned_at"]

    def __str__(self):
        return f"{self.video_id} @ {self.planned_at}"
