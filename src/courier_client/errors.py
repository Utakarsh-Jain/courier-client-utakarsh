"""
Custom exception hierarchy for the Courier Client.

Name: Utakarsh Jain
"""


class CourierError(Exception):
    """Base exception for all courier client errors."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        code: str | None = None,
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.code = code
        super().__init__(message)


class BadRequest(CourierError):
    """Raised when the server rejects a malformed request."""


class AuthenticationError(CourierError):
    """Raised when authentication or authorisation fails."""


class ShipmentNotFound(CourierError):
    """Raised when the requested shipment does not exist."""

    def __init__(
        self,
        awb: str,
        message: str | None = None,
    ) -> None:
        self.awb = awb
        super().__init__(message or f"AWB {awb} not found", 404)


class ConflictError(CourierError):
    """Raised when an operation conflicts with the shipment's current state."""


class CancellationNotAllowed(ConflictError):
    """Raised when a shipment cannot be cancelled."""


class ValidationFailed(CourierError):
    """Raised when the server rejects request data during validation."""

    def __init__(
        self,
        message: str,
        field_errors: dict[str, str] | None = None,
    ) -> None:
        self.field_errors = field_errors or {}
        super().__init__(message, 422)


class RateLimited(CourierError):
    """Raised when the API rate limit has been exceeded."""

    def __init__(
        self,
        message: str,
        retry_after: float | None = None,
    ) -> None:
        self.retry_after = retry_after
        super().__init__(message, 429)


class ServerError(CourierError):
    """Raised when the courier API returns a server-side error."""


class UpstreamTimeout(CourierError):
    """Raised when the courier API request times out."""


class UpstreamUnavailable(CourierError):
    """Raised when the courier API cannot be reached."""
