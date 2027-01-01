from django.db import models
from apps.common.models import BaseModel


class Insight(BaseModel):
    video = models.ForeignKey("videos.Video", on_delete=models.CASCADE, related_name="insights")
    language = models.CharField(max_length=16, default="en")
    captured_at = models.DateTimeField()
    views = models.PositiveIntegerField(default=0)
    avg_watch_s = models.FloatField(default=0.0)
    retention_3s = models.FloatField(default=0.0)
    likes = models.PositiveIntegerField(default=0)
    sends = models.PositiveIntegerField(default=0)
    saves = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-captured_at"]

    def __str__(self):
        return f"Insight {self.video_id} ({self.language}) @ {self.captured_at}"


class RetentionPoint(BaseModel):
    insight = models.ForeignKey(Insight, on_delete=models.CASCADE, related_name="retention_points")
    second = models.PositiveIntegerField()
    percent = models.FloatField()

    class Meta:
        ordering = ["second"]

    def __str__(self):
        return f"{self.second}s: {self.percent}%"
