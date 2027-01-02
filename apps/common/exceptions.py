from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """Return 'Not found' for 404s and clear per-field errors for validation failures."""
    if isinstance(exc, (Http404, NotFound)):
        return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)

    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, "message_dict"):
            return Response(exc.message_dict, status=status.HTTP_400_BAD_REQUEST)
        messages = exc.messages if hasattr(exc, "messages") else [str(exc)]
        return Response({"detail": messages}, status=status.HTTP_400_BAD_REQUEST)

    response = exception_handler(exc, context)
    return response
