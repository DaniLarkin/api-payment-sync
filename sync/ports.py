"""Contracts for both ends of the integration.

The business rule (service.py) only knows these interfaces. To plug in a real platform
(Stripe, Asaas, Mercado Pago, QuickBooks, Conta Azul, Omie...), write a class that fulfils the
contract in `sync/adapters/` and register it in `sync/adapters/__init__.py`. Nothing else changes.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterator, Protocol


@dataclass
class Charge:
    """Payment confirmed by the gateway, already in the internal format."""
    id: str
    invoice_number: str
    amount: Decimal
    paid_at: str  # ISO 8601, e.g. 2026-12-10T10:00:00Z
    method: str   # BOLETO | PIX | CARD


@dataclass
class Receivable:
    """Receivable in the ERP, already in the internal format."""
    id: str
    invoice_number: str
    amount: Decimal
    status: str  # OPEN | PAID


class PaymentGateway(Protocol):
    def paid_charges(self, since: str) -> Iterator[Charge]: ...


class Erp(Protocol):
    def find_receivable(self, invoice_number: str) -> Receivable | None: ...
    def settle(self, receivable_id: str, charge: Charge) -> None: ...
