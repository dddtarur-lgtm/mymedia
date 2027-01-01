from rest_framework.pagination import PageNumberPagination


class StandardResultsPagination(PageNumberPagination):
    """20 items per page as specified in Section 15."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
