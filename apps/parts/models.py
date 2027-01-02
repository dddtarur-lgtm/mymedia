from django.db import models
from django.db.models import Q
from apps.common.models import BaseModel, SoftDeleteModel


class Part(SoftDeleteModel):
    STATUS_PENDING = "pending"
    STATUS_GENERATING = "generating"
    STATUS_GENERATED = "generated"
    STATUS_EDITING = "editing"
    STATUS_DONE = "done"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_GENERATING, "Generating"),
        (STATUS_GENERATED, "Generated"),
        (STATUS_EDITING, "Editing"),
        (STATUS_DONE, "Done"),
    ]

    video = models.ForeignKey("videos.Video", on_delete=models.CASCADE, related_name="parts")
    order = models.PositiveIntegerField(default=0)
    duration_s = models.PositiveIntegerField(default=5)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default=STATUS_PENDING)
    problem_notes = models.TextField(blank=True, default="")
    link_url = models.URLField(max_length=1000, blank=True, default="")

    class Meta:
        ordering = ["order", "created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(duration_s__gte=1) & Q(duration_s__lte=60),
                name="part_duration_1_to_60",
            )
        ]

    def __str__(self):
        return f"Part {self.order} ({self.duration_s}s)"


class Prompt(BaseModel):
    KIND_GENERATE = "generate"
    KIND_EDIT = "edit"
    KIND_COVER = "cover"

    KIND_CHOICES = [
        (KIND_GENERATE, "Generate"),
        (KIND_EDIT, "Edit"),
        (KIND_COVER, "Cover"),
    ]

    part = models.ForeignKey(Part, on_delete=models.CASCADE, related_name="prompts")
    kind = models.CharField(max_length=16, choices=KIND_CHOICES, default=KIND_GENERATE)
    version = models.PositiveIntegerField(default=1)
    text = models.TextField()
    tool = models.CharField(max_length=64, blank=True, default="")
    result_note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["kind", "-version"]
        constraints = [
            models.UniqueConstraint(
                fields=["part", "kind", "version"],
                name="unique_prompt_part_kind_version",
            )
        ]

    def __str__(self):
        return f"{self.kind} v{self.version}"
