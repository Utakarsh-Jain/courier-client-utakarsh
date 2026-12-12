"""
Milestone: M5 - List Shipments
Author: Utakarsh Jain

Purpose:
Define request and response data models for FastShip shipments.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass
class ShipmentRequest:
    """Represent the information required to book a shipment."""

    order_id: str
    consignee: str
    phone: str
    pincode: str
    weight_g: int
    cod_amount: Decimal


@dataclass
class Shipment:
    """Represent the shipment details returned by FastShip."""

    awb: str
    status: str
    eta: date


@dataclass
class Tracking:
    """Represent the tracking details of a shipment."""

    awb: str
    status: str
    last_event: str


@dataclass
class ShipmentList:
    """Represent a paginated list of shipments."""

    shipments: list[Shipment]
    page: int
    page_size: int
    total: int
