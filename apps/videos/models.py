from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from apps.common.models import BaseModel, SoftDeleteModel


class Tag(BaseModel):
    name = models.CharField(max_length=64, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Video(SoftDeleteModel):
    STATUS_IDEA = "idea"
    STATUS_SCRIPT = "script"
    STATUS_PROMPTS = "prompts"
    STATUS_GENERATING = "generating"
    STATUS_EDITING = "editing"
    STATUS_READY = "ready"
    STATUS_POSTED = "posted"

    STATUS_CHOICES = [
        (STATUS_IDEA, "Idea"),
        (STATUS_SCRIPT, "Script"),
        (STATUS_PROMPTS, "Prompts"),
        (STATUS_GENERATING, "Generating"),
        (STATUS_EDITING, "Editing"),
        (STATUS_READY, "Ready"),
        (STATUS_POSTED, "Posted"),
    ]

    title = models.CharField(max_length=120)
    topic = models.CharField(max_length=255, blank=True, default="")
    goal = models.TextField(blank=True, default="")
    platform = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_IDEA)
    planned_at = models.DateTimeField(null=True, blank=True)
    posted_at = models.DateTimeField(null=True, blank=True)
    cover = models.ForeignKey(
        "media.File",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cover_for_videos",
    )
    audio_ok = models.BooleanField(default=False)
    text_ok = models.BooleanField(default=False)
    tags = models.ManyToManyField(Tag, blank=True, related_name="videos")

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["status", "updated_at"], name="video_status_updated_idx"),
        ]

    def __str__(self):
        return self.title


class Bookmark(BaseModel):
    video = models.ForeignKey(
        Video, null=True, blank=True, on_delete=models.CASCADE, related_name="bookmarks"
    )
    script = models.ForeignKey(
        "scripts.Script", null=True, blank=True, on_delete=models.CASCADE, related_name="bookmarks"
    )
    hook = models.ForeignKey(
        "library.Hook", null=True, blank=True, on_delete=models.CASCADE, related_name="bookmarks"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["video"],
                condition=Q(video__isnull=False),
                name="unique_bookmark_video",
            ),
            models.UniqueConstraint(
                fields=["script"],
                condition=Q(script__isnull=False),
                name="unique_bookmark_script",
            ),
            models.UniqueConstraint(
                fields=["hook"],
                condition=Q(hook__isnull=False),
                name="unique_bookmark_hook",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(video__isnull=False) & Q(script__isnull=True) & Q(hook__isnull=True))
                    | (Q(video__isnull=True) & Q(script__isnull=False) & Q(hook__isnull=True))
                    | (Q(video__isnull=True) & Q(script__isnull=True) & Q(hook__isnull=False))
                ),
                name="bookmark_exactly_one_target",
            ),
        ]

    def clean(self):
        set_count = sum(1 for f in (self.video_id, self.script_id, self.hook_id) if f is not None)
        if set_count != 1:
            raise ValidationError("Bookmark must reference exactly one of video, script, or hook.")

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)
