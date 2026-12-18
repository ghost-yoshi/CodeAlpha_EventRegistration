"""Pagination des listes de l'API (UC1, UC6, UC11, UC12, UC14)."""
from rest_framework.pagination import PageNumberPagination


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 20


class PaginatedResponseMixin:
    """Ajoute une réponse paginée standard à une APIView."""

    pagination_class = StandardResultsSetPagination

    def paginated_response(self, queryset, serializer_class):
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, self.request, view=self)
        serializer = serializer_class(page, many=True)
        return paginator.get_paginated_response(serializer.data)
