from rest_framework import viewsets
from .models import Insight, RetentionPoint
from .serializers import InsightSerializer, RetentionPointSerializer


class InsightViewSet(viewsets.ModelViewSet):
    serializer_class = InsightSerializer
    filterset_fields = ["video", "language"]
    ordering_fields = ["captured_at", "views", "retention_3s"]

    def get_queryset(self):
        return Insight.objects.prefetch_related("retention_points").all()


class RetentionPointViewSet(viewsets.ModelViewSet):
    queryset = RetentionPoint.objects.all()
    serializer_class = RetentionPointSerializer
    filterset_fields = ["insight"]
