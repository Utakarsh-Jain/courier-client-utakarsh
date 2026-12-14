"""
Milestone: M9 - Command Line Tool and Logging
Author: Utakarsh Jain

Purpose:
Provide command-line operations for tracking, cancelling
and listing FastShip shipments.
"""

import argparse
import logging
import sys

from .client import FastShipClient
from .errors import CourierError

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    """Configure safe application logging."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )


def create_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="courier",
        description="FastShip courier operations CLI",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    # Track command.
    track_parser = subparsers.add_parser(
        "track",
        help="Track a shipment using its AWB",
    )
    track_parser.add_argument("awb", help="Shipment AWB number")

    # Cancel command.
    cancel_parser = subparsers.add_parser(
        "cancel",
        help="Cancel a shipment using its AWB",
    )
    cancel_parser.add_argument("awb", help="Shipment AWB number")

    # List command.
    list_parser = subparsers.add_parser(
        "list",
        help="List shipments",
    )
    list_parser.add_argument(
        "--status",
        help="Filter shipments by status",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the courier CLI and return the appropriate exit code."""
    configure_logging()
    parser = create_parser()
    args = parser.parse_args(argv)

    try:
        with FastShipClient() as client:
            if args.command == "track":
                tracking = client.track(args.awb)
                print(f"{tracking.awb} {tracking.status} " f"{tracking.last_event}")

            elif args.command == "cancel":
                client.cancel_shipment(args.awb)
                print(f"Shipment {args.awb} cancelled successfully.")

            elif args.command == "list":
                shipment_list = client.list_shipments(
                    status=args.status,
                )
                for shipment in shipment_list.shipments:
                    print(
                        f"{shipment.awb} "
                        f"{shipment.status} "
                        f"{shipment.eta.isoformat()}"
                    )

        return 0

    except CourierError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
