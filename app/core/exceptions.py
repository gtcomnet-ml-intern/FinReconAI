class FinReconException(Exception):
    """Base exception for FinRecon AI."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
    ) -> None:
        self.message = message
        self.status_code = status_code

        super().__init__(message)

class ResourceNotFoundException(FinReconException):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(
            message=message,
            status_code=404,
        )

class BusinessRuleViolationException(FinReconException):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=422,
        )

class ExternalServiceException(FinReconException):
    def __init__(self, message: str = "External service unavailable") -> None:
        super().__init__(
            message=message,
            status_code=502,
        )