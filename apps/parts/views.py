from django.db.models import Max
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Part, Prompt
from .serializers import PartSerializer, PromptSerializer


class PartViewSet(viewsets.ModelViewSet):
    serializer_class = PartSerializer
    filterset_fields = ["video", "status"]
    ordering_fields = ["order", "created_at"]

    def get_queryset(self):
        return Part.objects.prefetch_related("prompts").all()

    def perform_destroy(self, instance):
        instance.soft_delete()

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        part = Part.all_objects.filter(id=pk, deleted_at__isnull=False).first()
        if not part:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        part.restore()
        return Response(self.get_serializer(part).data)


class PromptViewSet(viewsets.ModelViewSet):
    queryset = Prompt.objects.all()
    serializer_class = PromptSerializer
    filterset_fields = ["part", "kind"]

    @action(detail=True, methods=["post"], url_path="new-version")
    def new_version(self, request, pk=None):
        source = self.get_object()
        max_ver = (
            Prompt.objects.filter(part=source.part, kind=source.kind).aggregate(Max("version"))[
                "version__max"
            ]
            or source.version
        )
        new_prompt = Prompt.objects.create(
            part=source.part,
            kind=source.kind,
            version=max_ver + 1,
            text=request.data.get("text", source.text),
            tool=request.data.get("tool", source.tool),
            result_note=request.data.get("result_note", ""),
        )
        return Response(self.get_serializer(new_prompt).data, status=status.HTTP_201_CREATED)
