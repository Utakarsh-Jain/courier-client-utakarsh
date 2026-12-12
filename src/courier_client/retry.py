"""
Retry utilities for handling temporary FastShip API failures.

Name: Utakarsh Jain
"""

import random
import time
from collections.abc import Callable
from typing import Any

import requests

# HTTP status codes that indicate temporary failures.
RETRYABLE_STATUS_CODES = {429, 502, 503, 504}

# HTTP methods that are safe to retry.
RETRYABLE_METHODS = {"GET", "PUT", "DELETE"}

# Maximum number of attempts, including the first request.
MAX_ATTEMPTS = 3

# Base delays between retry attempts.
BACKOFF_DELAYS = (0.5, 1.0)


def is_retryable(
    method: str,
    headers: dict[str, str] | None = None,
) -> bool:
    """Check whether repeating the HTTP request is safe."""

    normalized_method = method.upper()

    if normalized_method in RETRYABLE_METHODS:
        return True

    # POST is retryable only when an idempotency key is provided.
    if normalized_method == "POST":
        request_headers = headers or {}

        return any(
            key.lower() == "idempotency-key" and bool(value)
            for key, value in request_headers.items()
        )

    return False


def get_retry_after(response: requests.Response) -> float | None:
    """Read the Retry-After header as a number of seconds."""

    retry_after = response.headers.get("Retry-After")

    if retry_after is None:
        return None

    try:
        return max(0.0, float(retry_after))
    except ValueError:
        return None


def request_with_retry(
    request_callable: Callable[..., requests.Response],
    *,
    method: str,
    headers: dict[str, str] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    random_value: Callable[[float, float], float] = random.uniform,
    **request_kwargs: Any,
) -> requests.Response:
    """
    Execute an HTTP request with exponential backoff and jitter.

    Retries temporary HTTP failures and connection-related exceptions.
    """

    normalized_method = method.upper()
    can_retry = is_retryable(normalized_method, headers)

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = request_callable(
                method=normalized_method,
                headers=headers,
                **request_kwargs,
            )

        except (requests.Timeout, requests.ConnectionError):
            # Retry network failures only when the method is safe.
            if not can_retry or attempt == MAX_ATTEMPTS:
                raise

            delay = BACKOFF_DELAYS[attempt - 1]
            delay = random_value(delay * 0.8, delay * 1.2)
            sleep(delay)
            continue

        # Return immediately for successful or non-retryable responses.
        if (
            response.status_code not in RETRYABLE_STATUS_CODES
            or not can_retry
            or attempt == MAX_ATTEMPTS
        ):
            return response

        # Respect Retry-After when the server provides it.
        retry_after = get_retry_after(response)

        if retry_after is not None:
            delay = retry_after
        else:
            delay = BACKOFF_DELAYS[attempt - 1]
            delay = random_value(delay * 0.8, delay * 1.2)

        sleep(delay)

    raise RuntimeError("Retry loop ended unexpectedly.")
