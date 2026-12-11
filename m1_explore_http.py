
"""
Milestone: M1 - Explore HTTP with plain Requests
Author: Utakarsh Jain

Purpose:
Understand HTTP status codes, headers,
and JSON request and response bodies.
"""

import requests


# 1. Explore HTTP status codes.
response = requests.get(
    "https://httpbin.org/status/404",
    timeout=5
)

print(response.status_code, response.ok)


# 2. Explore custom HTTP headers.
header_response = requests.get(
    "https://httpbin.org/headers",
    headers={"X-Client": "courier-sdk/0.1"},
    timeout=5
)

print(header_response.json()["headers"]["X-Client"])


# 3. Explore JSON request and response bodies.
post_response = requests.post(
    "https://httpbin.org/post",
    json={"awb": "AWB1"},
    timeout=5
)

print(post_response.json()["json"])
