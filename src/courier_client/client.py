"""
FastShip API client for courier operations.

Name: Utakarsh Jain
"""

import logging
import os
import time
import uuid
from collections.abc import Iterator
from dataclasses import asdict
from datetime import date
from types import TracebackType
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
from .retry import request_with_retry

# Logger for FastShip API requests.
logger = logging.getLogger(__name__)


class FastShipClient:
    """Client for communicating with the FastShip courier API."""

    def __init__(
        self,
        token: str | None = None,
        base_url: str = "https://api.fastship.example/v1",
        timeout: int = 10,
    ) -> None:
        """Initialize the API client with authentication and session settings."""

        self.token = token or os.getenv("FASTSHIP_API_TOKEN")

        if not self.token:
            raise ValueError("FASTSHIP_API_TOKEN is not configured.")

        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        # Create a reusable HTTP session.
        self.session = requests.Session()

        # Configure common headers for every request.
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": "courier-client/1.0",
            }
        )

    def close(self) -> None:
        """Close the underlying HTTP session."""
        self.session.close()

    def __enter__(self) -> Self:
        """Support using the client as a context manager."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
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
        """Send an HTTP request with retries, logging and error handling."""

        url = f"{self.base_url}{endpoint}"

        # Generate a unique ID for this API request.
        request_id = str(uuid.uuid4())

        # Add request ID without exposing authentication or personal data.
        request_headers = {"X-Request-ID": request_id}

        if headers:
            request_headers.update(headers)

        # Measure the complete request duration, including retries.
        start_time = time.perf_counter()
        status_code: int | str = "ERROR"

        try:
            response = request_with_retry(
                self.session.request,
                method=method,
                headers=request_headers,
                url=url,
                params=params,
                json=json,
                timeout=self.timeout,
            )

            status_code = response.status_code

        except requests.Timeout as exc:
            raise UpstreamTimeout("The FastShip API request timed out.") from exc

        except requests.ConnectionError as exc:
            raise UpstreamUnavailable("Unable to connect to the FastShip API.") from exc

        except requests.RequestException as exc:
            raise UpstreamUnavailable(f"An HTTP request error occurred: {exc}") from exc

        finally:
            duration_ms = (time.perf_counter() - start_time) * 1000

            # Never log tokens, phone numbers or request body contents.
            logger.info(
                "HTTP request method=%s path=%s status=%s "
                "duration_ms=%.2f request_id=%s",
                method.upper(),
                endpoint,
                status_code,
                duration_ms,
                request_id,
            )

        # Handle unsuccessful HTTP responses centrally.
        if response.status_code >= 400:
            self._raise_api_error(response, endpoint)

        # Verify the expected success status when specified.
        if expected_status is not None and response.status_code != expected_status:
            raise CourierError(
                f"Unexpected HTTP status: {response.status_code}",
                response.status_code,
            )

        return response

    def _raise_api_error(
        self,
        response: requests.Response,
        endpoint: str,
    ) -> None:
        """Convert API error responses into custom exceptions."""

        status = response.status_code

        # Start with a safe fallback in case the response is not JSON.
        message = f"FastShip API returned HTTP {status}."
        code: str | None = None
        error_data: dict[str, Any] = {}

        try:
            response_data = response.json()

            if isinstance(response_data, dict):
                raw_error = response_data.get("error")

                if isinstance(raw_error, dict):
                    error_data = raw_error
                    message = str(error_data.get("message", message))

                    raw_code = error_data.get("code")

                    if raw_code is not None:
                        code = str(raw_code)

        except ValueError:
            # Keep the fallback message if the error body is invalid JSON.
            pass

        error: CourierError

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
                error = CancellationNotAllowed(
                    message,
                    status,
                    code,
                )
            else:
                error = ConflictError(message, status, code)

        elif status == 422:
            raw_fields = error_data.get("fields", {})

            field_errors = (
                {str(key): str(value) for key, value in raw_fields.items()}
                if isinstance(raw_fields, dict)
                else {}
            )

            error = ValidationFailed(message, field_errors)
            error.code = code

        elif status == 429:
            retry_after: float | None = None
            retry_header = response.headers.get("Retry-After")

            if retry_header:
                try:
                    retry_after = float(retry_header)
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
        shipment_request: ShipmentRequest,
        idempotency_key: str,
    ) -> Shipment:
        """Create a shipment using the FastShip API."""

        # Convert the dataclass request into a dictionary.
        payload = asdict(shipment_request)

        # Convert date objects into ISO-formatted strings.
        for key, value in payload.items():
            if isinstance(value, date):
                payload[key] = value.isoformat()

        # POST can be retried because an idempotency key is provided.
        response = self._request(
            "POST",
            "/shipments",
            expected_status=201,
            json=payload,
            headers={"Idempotency-Key": idempotency_key},
        )

        data = response.json()

        return Shipment(
            awb=data["awb"],
            status=data["status"],
            eta=date.fromisoformat(data["estimated_delivery"]),
        )

    def track(self, awb: str) -> Tracking:
        """Retrieve tracking information for a shipment."""

        response = self._request(
            "GET",
            f"/shipments/{awb}",
            expected_status=200,
        )

        data = response.json()

        return Tracking(
            awb=data["awb"],
            status=data["status"],
            last_event=data["last_event"],
        )

    def list_shipments(
        self,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ShipmentList:
        """Retrieve a paginated list of shipments."""

        # Prepare pagination and optional status query parameters.
        params: dict[str, str | int] = {
            "page": page,
            "page_size": page_size,
        }

        if status:
            params["status"] = status

        response = self._request(
            "GET",
            "/shipments",
            expected_status=200,
            params=params,
        )

        data = response.json()

        # Convert each shipment dictionary into a Shipment object.
        shipments = [
            Shipment(
                awb=item["awb"],
                status=item["status"],
                eta=date.fromisoformat(item["estimated_delivery"]),
            )
            for item in data["shipments"]
        ]

        return ShipmentList(
            shipments=shipments,
            page=data["page"],
            page_size=data["page_size"],
            total=data["total"],
        )

    def iter_shipments(
        self,
        status: str | None = None,
        page_size: int = 100,
    ) -> Iterator[Shipment]:
        """Yield shipments one at a time across all available pages."""

        page = 1

        while True:
            # Prepare query parameters for the current page.
            params: dict[str, str | int] = {
                "page": page,
                "page_size": page_size,
            }

            if status:
                params["status"] = status

            response = self._request(
                "GET",
                "/shipments",
                expected_status=200,
                params=params,
            )

            data = response.json()

            # Yield each shipment without storing all pages in memory.
            for item in data["items"]:
                yield Shipment(
                    awb=item["awb"],
                    status=item["status"],
                    eta=date.fromisoformat(item["estimated_delivery"]),
                )

            # Stop when the API indicates that there are no more pages.
            next_page = data.get("next_page")

            if next_page is None:
                break

            page = next_page

    def cancel_shipment(self, awb: str) -> None:
        """Cancel a shipment using the FastShip API."""

        self._request(
            "DELETE",
            f"/shipments/{awb}",
            expected_status=204,
        )
