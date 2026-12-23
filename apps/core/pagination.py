from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardResultsPagination(PageNumberPagination):
    """
    ?page=2&page_size=20

    page_size defaults to REST_FRAMEWORK["PAGE_SIZE"]; clients may ask for
    up to max_page_size items so nobody can request the whole table.
    """

    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response(
            {
                "count": self.page.paginator.count,
                "total_pages": self.page.paginator.num_pages,
                "current_page": self.page.number,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                "results": data,
            }
        )

    def get_paginated_response_schema(self, schema):
        """Keeps Swagger in sync with the fields returned above."""
        base = super().get_paginated_response_schema(schema)
        base["properties"]["total_pages"] = {"type": "integer", "example": 7}
        base["properties"]["current_page"] = {"type": "integer", "example": 2}
        base["required"] = ["count", "total_pages", "current_page", "results"]
        return base
