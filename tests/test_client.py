"""
Automated tests for M2 - Authenticated Session Client.

Author: Utakarsh Jain
"""

import pytest

from courier_client import FastShipClient


def test_client_initializes_with_provided_token() -> None:
    """Verify that the client initializes with an explicitly provided token."""

    client = FastShipClient(token="test_token")

    assert client.base_url == "https://api.fastship.example/v1"
    assert client.session.headers["Authorization"] == "Bearer test_token"

    client.close()


def test_client_reads_token_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify that the client reads FASTSHIP_TOKEN from environment variables."""

    monkeypatch.setenv("FASTSHIP_TOKEN", "environment_token")

    client = FastShipClient.from_env()

    assert client.session.headers["Authorization"] == "Bearer environment_token"

    client.close()


def test_client_raises_error_without_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify that initialization fails when no token is available."""

    monkeypatch.delenv("FASTSHIP_TOKEN", raising=False)

    with pytest.raises(ValueError, match="FASTSHIP_TOKEN is required"):
        FastShipClient()


def test_client_default_headers() -> None:
    """Verify that the client configures the required default headers."""

    client = FastShipClient(token="test_token")

    assert client.session.headers["Accept"] == "application/json"
    assert client.session.headers["User-Agent"] == "courier-client/0.1.0"

    client.close()


def test_client_default_timeout() -> None:
    """Verify that the client uses the configured default timeout."""

    client = FastShipClient(token="test_token")

    assert client.timeout == (3.05, 10)

    client.close()
