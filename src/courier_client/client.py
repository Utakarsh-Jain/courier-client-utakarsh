"""
Milestone: M6 - Status Codes to Exceptions
Author: Utakarsh Jain

Purpose:
Provide a reusable FastShip client with authentication,
shipment operations and centralized HTTP error handling.
"""

import os
from dataclasses import asdict
from datetime import date
from typing import Any, Self

import requests

from .errors import (
    AuthenticationError,
    BadRequest,
    CancellationNotAllowed,
    ConflictError,
    CourierError,
    RateLimited,
    ServerError,
    ShipmentNotFound,
    UpstreamTimeout,
    UpstreamUnavailable,
    ValidationFailed,
)
from .models import Shipment, ShipmentList, ShipmentRequest, Tracking


class FastShipClient:
    """Reusable authenticated client for the FastShip API."""

    DEFAULT_BASE_URL = "https://api.fastship.example/v1"
    DEFAULT_TIMEOUT = (3.05, 10)
    USER_AGENT = "courier-client/0.1.0"

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        token: str | None = None,
        timeout: tuple[float, float] = DEFAULT_TIMEOUT,
    ) -> None:
        """Initialize the client with authentication and configuration."""

        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        # Read token from environment if it is not provided.
        self.__token = token or os.getenv("FASTSHIP_TOKEN")

        if not self.__token:
            raise ValueError("FASTSHIP_TOKEN is required")

        # Create one reusable HTTP session.
        self.session = requests.Session()

        # Configure default headers for every request.
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.__token}",
                "Accept": "application/json",
                "User-Agent": self.USER_AGENT,
            }
        )

    @classmethod
    def from_env(cls) -> "FastShipClient":
        """Create a client using the FASTSHIP_TOKEN environment variable."""

        return cls()

    def get_masked_token(self) -> str:
        """Return a masked version of the authentication token."""

        return "********"

    def close(self) -> None:
        """Close the underlying HTTP session."""

        self.session.close()

    def __enter__(self) -> Self:
        """Support usage with a context manager."""

        return self

    def __exit__(self, *args: object) -> None:
        """Close the session when leaving the context manager."""

        self.close()

    def _request(
        self,
        method: str,
        endpoint: str,
        *,
        expected_status: int | None = None,
        params: dict[str, str | int] | None = None,
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        """
        Execute an HTTP request and convert failures into custom exceptions.

        Args:
            method: HTTP method such as GET or POST.
            endpoint: API endpoint relative to the base URL.
            expected_status: Expected successful HTTP status.
            params: Optional query parameters.
            json: Optional JSON request body.
            headers: Optional request headers.

        Returns:
            requests.Response: Successful HTTP response.

        Raises:
            CourierError: If the API returns an unsuccessful response.
            UpstreamTimeout: If the request times out.
            UpstreamUnavailable: If the API cannot be reached.
        """

        # Execute the request using the reusable session.
        try:
            response = self.session.request(
                method=method,
                url=f"{self.base_url}{endpoint}",
                params=params,
                json=json,
                headers=headers,
                timeout=self.timeout,
            )

        except requests.Timeout as exc:
            raise UpstreamTimeout("FastShip API request timed out") from exc

        except requests.ConnectionError as exc:
            raise UpstreamUnavailable("Unable to connect to FastShip API") from exc

        except requests.RequestException as exc:
            raise UpstreamUnavailable("FastShip API request failed") from exc

        # Handle unsuccessful HTTP responses.
        if response.status_code >= 400:
            self._raise_api_error(response, endpoint)

        # Validate the expected success status when provided.
        if expected_status is not None and response.status_code != expected_status:
            raise CourierError(
                f"Expected HTTP {expected_status}, " f"received {response.status_code}",
                response.status_code,
            )

        return response

    def _raise_api_error(
        self,
        response: requests.Response,
        endpoint: str,
    ) -> None:
        """Convert an HTTP error response into a custom exception."""

        # Safely read the API error body.
        try:
            data = response.json()
        except ValueError:
            data = {}

        error_data = data.get("error", {}) if isinstance(data, dict) else {}

        if not isinstance(error_data, dict):
            error_data = {}

        # Extract the server error message and code.
        message = error_data.get(
            "message",
            response.text or "FastShip API request failed",
        )
        code = error_data.get("code")

        if not isinstance(message, str):
            message = "FastShip API request failed"

        if not isinstance(code, str):
            code = None

        status = response.status_code
        error: CourierError
        # Map HTTP status codes to custom exceptions.
        if status == 400:
            error = BadRequest(message, status, code)

        elif status in (401, 403):
            error = AuthenticationError(message, status, code)

        elif status == 404:
            parts = endpoint.strip("/").split("/")
            awb = parts[1] if len(parts) > 1 else endpoint
            error = ShipmentNotFound(awb, message)

        elif status == 409:
            if code == "ALREADY_PICKED_UP":
                error = CancellationNotAllowed(message, status, code)
            else:
                error = ConflictError(message, status, code)

        elif status == 422:
            raw_fields = error_data.get("fields", {})

            if not isinstance(raw_fields, dict):
                raw_fields = {}

            field_errors = {str(key): str(value) for key, value in raw_fields.items()}

            error = ValidationFailed(message, field_errors)
            error.code = code

        elif status == 429:
            retry_header = response.headers.get("Retry-After")

            try:
                retry_after = float(retry_header) if retry_header is not None else None
            except ValueError:
                retry_after = None

            error = RateLimited(message, retry_after)
            error.code = code

        elif status >= 500:
            error = ServerError(message, status, code)

        else:
            error = CourierError(message, status, code)

        raise error

    def create_shipment(
        self,
        request: ShipmentRequest,
        idempotency_key: str,
    ) -> Shipment:
        """
        Create a shipment using the FastShip API.

        Args:
            request: Shipment details required for booking.
            idempotency_key: Unique key to prevent duplicate bookings.

        Returns:
            Shipment: Created shipment details.
        """

        # Convert the request dataclass into a dictionary.
        payload = asdict(request)

        # Convert Decimal into string for JSON serialization.
        payload["cod_amount"] = str(request.cod_amount)

        # Send the booking request through the central handler.
        response = self._request(
            "POST",
            "/shipments",
            expected_status=201,
            json=payload,
            headers={"Idempotency-Key": idempotency_key},
        )

        # Read the JSON response.
        data = response.json()

        return Shipment(
            awb=data["awb"],
            status=data["status"],
            eta=date.fromisoformat(data["eta"]),
        )

    def track(self, awb: str) -> Tracking:
        """
        Retrieve tracking information for a shipment.

        Args:
            awb: Air Waybill number of the shipment.

        Returns:
            Tracking: Current shipment tracking details.
        """

        # Send the tracking request through the central handler.
        response = self._request(
            "GET",
            f"/shipments/{awb}",
            expected_status=200,
        )

        # Read the JSON response.
        data = response.json()

        # Get the latest tracking event.
        events = data["events"]
        last_event = events[-1]

        # Combine the latest event's note and location.
        event_description = f"{last_event['note']} at {last_event['location']}"

        return Tracking(
            awb=data["awb"],
            status=data["status"],
            last_event=event_description,
        )

    def list_shipments(
        self,
        status: str | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> ShipmentList:
        """
        Retrieve a paginated list of shipments.

        Args:
            status: Optional shipment status filter.
            page: Page number to retrieve.
            page_size: Number of shipments per page.

        Returns:
            ShipmentList: Paginated shipment information.
        """

        # Prepare query parameters.
        params: dict[str, str | int] = {
            "page": page,
            "page_size": page_size,
        }

        # Add status only when a filter is provided.
        if status is not None:
            params["status"] = status

        # Send the listing request through the central handler.
        response = self._request(
            "GET",
            "/shipments",
            expected_status=200,
            params=params,
        )

        # Read the JSON response.
        data = response.json()

        # Convert each shipment dictionary into a Shipment object.
        shipments = [
            Shipment(
                awb=item["awb"],
                status=item["status"],
                eta=date.fromisoformat(item["eta"]),
            )
            for item in data["shipments"]
        ]
        return ShipmentList(
            shipments=shipments,
            page=data["page"],
            page_size=data["page_size"],
            total=data["total"],
        )
