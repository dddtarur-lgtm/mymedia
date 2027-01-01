from django.db import models
from apps.common.models import BaseModel


class Profile(BaseModel):
    THEME_SYSTEM = "system"
    THEME_LIGHT = "light"
    THEME_DARK = "dark"
    THEME_CHOICES = [
        (THEME_SYSTEM, "System"),
        (THEME_LIGHT, "Light"),
        (THEME_DARK, "Dark"),
    ]

    name = models.CharField(max_length=120, default="Creator")
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True)
    languages = models.JSONField(default=list, blank=True)
    theme = models.CharField(max_length=16, choices=THEME_CHOICES, default=THEME_SYSTEM)
    timezone = models.CharField(max_length=64, default="UTC")

    class Meta:
        ordering = ["-created_at"]

    @classmethod
    def get_solo(cls):
        obj = cls.objects.first()
        if obj is None:
            obj = cls.objects.create(name="Creator", languages=["en"])
        return obj
