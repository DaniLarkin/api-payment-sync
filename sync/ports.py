"""Contratos das duas pontas da integração.

A regra de negócio (service.py) só conhece estas interfaces. Para ligar uma plataforma real
(Asaas, Iugu, Mercado Pago, Conta Azul, Omie, Bling...), crie uma classe que cumpra o contrato
em `sync/adapters/` e registre em `sync/adapters/__init__.py`. Nada mais muda.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterator, Protocol


@dataclass
class Charge:
    """Pagamento confirmado no gateway, já no formato interno."""
    id: str
    invoice_number: str
    amount: Decimal
    paid_at: str  # ISO 8601, ex.: 2026-12-10T10:00:00Z
    method: str   # BOLETO | PIX | CARTAO


@dataclass
class Receivable:
    """Conta a receber no ERP, já no formato interno."""
    id: str
    invoice_number: str
    amount: Decimal
    status: str  # OPEN | PAID


class PaymentGateway(Protocol):
    def paid_charges(self, since: str) -> Iterator[Charge]: ...


class Erp(Protocol):
    def find_receivable(self, invoice_number: str) -> Receivable | None: ...
    def settle(self, receivable_id: str, charge: Charge) -> None: ...
