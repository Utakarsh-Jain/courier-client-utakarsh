"""
Milestone: M4 - Track a Shipment
Author: Utakarsh Jain

Purpose:
Define custom exceptions for the FastShip client.
"""


class ShipmentNotFound(Exception):
    """Raise when a shipment AWB does not exist."""

    def __init__(self, awb: str) -> None:
        """Initialize the exception with the missing shipment AWB."""

        self.awb = awb
        super().__init__(f"AWB {awb} not found")
