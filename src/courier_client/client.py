"""
Milestone: M3 - Create a Shipment
Author: Utakarsh Jain

Purpose:
Create a reusable FastShip client with authentication,
default headers, timeout configuration and shipment booking.
"""

import os
from dataclasses import asdict
from datetime import date
from typing import Self

import requests

from .errors import ShipmentNotFound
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

        # Send POST request with JSON payload and idempotency key.
        response = self.session.post(
            f"{self.base_url}/shipments",
            json=payload,
            headers={"Idempotency-Key": idempotency_key},
            timeout=self.timeout,
        )

        # Raise an exception if the request fails.
        response.raise_for_status()
        # Ensure the API returns the expected HTTP 201 status.
        if response.status_code != 201:
            raise requests.HTTPError(
                f"Expected HTTP 201, received {response.status_code}",
                response=response,
            )

        # Read the JSON response.
        data = response.json()

        # Convert the response into a Shipment object.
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

        Raises:
            ShipmentNotFound: If the AWB does not exist.
        """

        # Send GET request to retrieve shipment tracking details.
        response = self.session.get(
            f"{self.base_url}/shipments/{awb}",
            timeout=self.timeout,
        )

        # Convert HTTP 404 into a custom exception.
        if response.status_code == 404:
            raise ShipmentNotFound(awb)

        # Raise an exception for other unsuccessful responses.
        response.raise_for_status()

        # Read the JSON response.
        data = response.json()

        # Get the latest tracking event.
        events = data["events"]
        last_event = events[-1]

        # Combine the latest event's note and location.
        event_description = f"{last_event['note']} at {last_event['location']}"

        # Return the tracking details as a dataclass object.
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

        # Send GET request to retrieve shipments.
        response = self.session.get(
            f"{self.base_url}/shipments",
            params=params,
            timeout=self.timeout,
        )

        # Raise an exception if the request fails.
        response.raise_for_status()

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

        # Return the paginated shipment list.
        return ShipmentList(
            shipments=shipments,
            page=data["page"],
            page_size=data["page_size"],
            total=data["total"],
        )
