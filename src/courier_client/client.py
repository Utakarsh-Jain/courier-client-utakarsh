"""
Milestone: M2 - Authenticated Session Client
Author: Utakarsh Jain

Purpose:
Create a reusable FastShip client with authentication,
default headers and timeout configuration.
"""

import os
from typing import Self

import requests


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
