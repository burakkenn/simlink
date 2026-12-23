"""The error every route raises for the page."""


class ApiError(Exception):
    """An error the UI shows next to a field."""

    def __init__(self, message: str, field: str = "genel", status: int = 422):
        super().__init__(message)
        self.field, self.status = field, status
