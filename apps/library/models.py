from django.db import models
from apps.common.models import BaseModel


class Hook(BaseModel):
    text = models.TextField()
    language = models.CharField(max_length=16, default="en")
    type = models.CharField(max_length=64, blank=True, default="")
    video = models.ForeignKey(
        "videos.Video", null=True, blank=True, on_delete=models.SET_NULL, related_name="library_hooks"
    )
    retention_3s = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.text[:60]


class Template(BaseModel):
    KIND_PROMPT = "prompt"
    KIND_TEXT_STYLE = "text_style"
    KIND_CHOICES = [
        (KIND_PROMPT, "Prompt"),
        (KIND_TEXT_STYLE, "Text Style"),
    ]

    kind = models.CharField(max_length=24, choices=KIND_CHOICES, default=KIND_PROMPT)
    name = models.CharField(max_length=120)
    body = models.TextField()

    class Meta:
        ordering = ["kind", "name"]

    def __str__(self):
        return f"[{self.kind}] {self.name}"


class Lesson(BaseModel):
    text = models.TextField()
    video = models.ForeignKey(
        "videos.Video", null=True, blank=True, on_delete=models.SET_NULL, related_name="lessons"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.text[:60]
