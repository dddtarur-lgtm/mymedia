from django.db import models
from django.db.models import F, Q
from apps.common.models import BaseModel


class Script(BaseModel):
    video = models.ForeignKey("videos.Video", on_delete=models.CASCADE, related_name="scripts")
    language = models.CharField(max_length=16, default="en")
    version = models.PositiveIntegerField(default=1)
    is_final = models.BooleanField(default=False)
    hook = models.TextField(blank=True, default="")
    caption = models.TextField(blank=True, default="")
    cta = models.TextField(blank=True, default="")
    body = models.TextField(blank=True, default="")
    links_json = models.JSONField(default=list, blank=True)
    images_json = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["language", "-version"]
        constraints = [
            models.UniqueConstraint(
                fields=["video", "language", "version"],
                name="unique_script_video_lang_version",
            )
        ]

    def __str__(self):
        return f"{self.video_id} [{self.language} v{self.version}]"


class ScriptRow(BaseModel):
    script = models.ForeignKey(Script, on_delete=models.CASCADE, related_name="rows")
    order = models.PositiveIntegerField(default=0)
    start_s = models.FloatField()
    end_s = models.FloatField()
    voice = models.TextField(blank=True, default="")
    screen_text = models.TextField(blank=True, default="")
    visual = models.TextField(blank=True, default="")
    sound = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["order", "start_s"]
        constraints = [
            models.CheckConstraint(
                condition=Q(start_s__gte=0) & Q(end_s__gt=F("start_s")),
                name="scriptrow_valid_time_range",
            )
        ]

    def __str__(self):
        return f"Row {self.order} ({self.start_s}s-{self.end_s}s)"
