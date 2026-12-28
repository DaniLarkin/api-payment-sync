"""Clientes das duas APIs: o gateway de pagamentos (boletos/Pix) e o ERP financeiro."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterator

from .http import RetryingClient


@dataclass
class Charge:
    id: str
    invoice_number: str
    amount: Decimal
    paid_at: str
    method: str


class GatewayClient:
    """Ex.: Asaas, Iugu, Mercado Pago. Lista cobranças pagas, com paginação."""

    def __init__(self, client: RetryingClient):
        self.client = client

    def paid_charges(self, since: str, page_size: int = 100) -> Iterator[Charge]:
        offset = 0
        while True:
            data = self.client.request("GET", "/charges", params={
                "status": "PAID", "paid_since": since, "limit": page_size, "offset": offset})
            for c in data["data"]:
                yield Charge(c["id"], c["invoice_number"], Decimal(str(c["amount"])), c["paid_at"], c["method"])
            if not data.get("has_more"):
                return
            offset += page_size


class ErpClient:
    """Ex.: Conta Azul, Omie, Bling. Busca a conta a receber e dá baixa."""

    def __init__(self, client: RetryingClient):
        self.client = client

    def find_receivable(self, invoice_number: str) -> dict | None:
        items = self.client.request("GET", "/receivables", params={"invoice_number": invoice_number})["items"]
        return items[0] if items else None

    def settle(self, receivable_id: str, charge: Charge) -> None:
        self.client.request("POST", f"/receivables/{receivable_id}/settlements", json={
            "amount": str(charge.amount), "date": charge.paid_at[:10],
            "method": charge.method, "external_id": charge.id})
