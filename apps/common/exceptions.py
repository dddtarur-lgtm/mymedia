from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """Return 'Not found' for 404s and clear per-field errors for validation failures."""
    if isinstance(exc, (Http404, NotFound)):
        return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)

    response = exception_handler(exc, context)
    return response
