"""
Manual verification for M2 - Authenticated Session Client.

Author: Utakarsh Jain
"""

from courier_client import FastShipClient


def main() -> None:
    """Verify client configuration without making network requests."""

    client = FastShipClient.from_env()

    print("Base URL:", client.base_url)
    print("User-Agent:", client.session.headers["User-Agent"])
    print("Accept:", client.session.headers["Accept"])
    print("Authorization:", "Bearer", client.get_masked_token())
    print("Timeout:", client.timeout)

    client.close()


if __name__ == "__main__":
    main()
