from rest_framework import viewsets
from .models import PlannedPost
from .serializers import PlannedPostSerializer


class PlannedPostViewSet(viewsets.ModelViewSet):
    serializer_class = PlannedPostSerializer
    filterset_fields = ["video", "platform", "status"]
    ordering_fields = ["planned_at", "created_at"]

    def get_queryset(self):
        qs = PlannedPost.objects.select_related("video").all()
        month = self.request.query_params.get("month")
        if month and "-" in month:
            try:
                year_str, month_str = month.split("-", 1)
                qs = qs.filter(planned_at__year=int(year_str), planned_at__month=int(month_str))
            except ValueError:
                pass
        return qs
