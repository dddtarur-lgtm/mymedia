from rest_framework import viewsets
from .models import Hook, Lesson, Template
from .serializers import HookSerializer, LessonSerializer, TemplateSerializer


class HookViewSet(viewsets.ModelViewSet):
    queryset = Hook.objects.all()
    serializer_class = HookSerializer
    filterset_fields = ["language", "type", "video"]
    search_fields = ["text", "type"]


class TemplateViewSet(viewsets.ModelViewSet):
    queryset = Template.objects.all()
    serializer_class = TemplateSerializer
    filterset_fields = ["kind"]
    search_fields = ["name", "body"]


class LessonViewSet(viewsets.ModelViewSet):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer
    filterset_fields = ["video"]
    search_fields = ["text"]
