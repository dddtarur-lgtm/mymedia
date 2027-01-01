import uuid
from django.db import models
from apps.common.models import BaseModel


class SocialAccount(BaseModel):
    ACCOUNT_BUSINESS = "BUSINESS"
    ACCOUNT_CREATOR = "CREATOR"
    ACCOUNT_PERSONAL = "PERSONAL"
    ACCOUNT_TYPE_CHOICES = [
        (ACCOUNT_BUSINESS, "Business"),
        (ACCOUNT_CREATOR, "Creator"),
        (ACCOUNT_PERSONAL, "Personal"),
    ]

    ig_user_id = models.CharField(max_length=128, unique=True)
    username = models.CharField(max_length=128)
    encrypted_token = models.TextField()
    expires_at = models.DateTimeField()
    account_type = models.CharField(
        max_length=24, choices=ACCOUNT_TYPE_CHOICES, default=ACCOUNT_BUSINESS
    )

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"@{self.username} ({self.ig_user_id})"


class Publication(BaseModel):
    TYPE_REEL = "reel"
    TYPE_STORY = "story"
    TYPE_POST = "post"
    TYPE_CHOICES = [
        (TYPE_REEL, "Reel"),
        (TYPE_STORY, "Story"),
        (TYPE_POST, "Post"),
    ]

    STATE_DRAFT = "draft"
    STATE_SCHEDULED = "scheduled"
    STATE_PROCESSING = "processing"
    STATE_PUBLISHED = "published"
    STATE_FAILED = "failed"
    STATE_CHOICES = [
        (STATE_DRAFT, "Draft"),
        (STATE_SCHEDULED, "Scheduled"),
        (STATE_PROCESSING, "Processing"),
        (STATE_PUBLISHED, "Published"),
        (STATE_FAILED, "Failed"),
    ]

    video = models.ForeignKey("videos.Video", on_delete=models.CASCADE, related_name="publications")
    files = models.ManyToManyField("media.File", blank=True, related_name="publications")
    type = models.CharField(max_length=16, choices=TYPE_CHOICES, default=TYPE_REEL)
    caption = models.TextField(blank=True, default="")
    state = models.CharField(max_length=16, choices=STATE_CHOICES, default=STATE_DRAFT)
    idempotency_key = models.CharField(max_length=128, unique=True, default=uuid.uuid4)
    media_id = models.CharField(max_length=128, blank=True, default="")
    url = models.URLField(max_length=1000, blank=True, default="")
    error = models.TextField(blank=True, default="")
    scheduled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.type} [{self.state}] ({self.idempotency_key})"
