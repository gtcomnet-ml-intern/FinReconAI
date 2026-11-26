class FintechAPIException(Exception):
    """Base exception for fintech API integration errors."""

class FintechAPIConnectionError(FintechAPIException):
    """Raise when the fintech API cannot be reached."""

class FintechAPIAuthenticationError(FintechAPIException):
    """Raised when authentication with the fintech API fails."""

class FintechAPIRequestError(FintechAPIException):
    """Raised when the fintech API returns an unsuccessful response."""

class FintechAPIResponseError(FintechAPIException):
    """Raised when the fintech API returns an invalid response."""