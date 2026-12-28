"""Adaptadores REST genéricos (gateway e ERP).

Cada método traduz o JSON da API para o formato interno (Charge / Receivable).
Para uma plataforma real, copie esta classe para `sync/adapters/`, ajuste URLs e nomes
dos campos (veja `sync/adapters/exemplo_plataforma.py`).
"""
from __future__ import annotations

from decimal import Decimal
from typing import Iterator

from .http import RetryingClient
from .ports import Charge, Receivable


class RestGateway:
    """API REST genérica de pagamentos: GET /charges?status=PAID&paid_since=...&limit=&offset="""

    def __init__(self, client: RetryingClient, page_size: int = 100):
        self.client, self.page_size = client, page_size

    def paid_charges(self, since: str) -> Iterator[Charge]:
        offset = 0
        while True:
            data = self.client.request("GET", "/charges", params={
                "status": "PAID", "paid_since": since, "limit": self.page_size, "offset": offset})
            for c in data["data"]:
                yield Charge(c["id"], c["invoice_number"], Decimal(str(c["amount"])), c["paid_at"], c["method"])
            if not data.get("has_more"):
                return
            offset += self.page_size


class RestErp:
    """API REST genérica de ERP: GET /receivables?invoice_number= e POST /receivables/{id}/settlements"""

    def __init__(self, client: RetryingClient):
        self.client = client

    def find_receivable(self, invoice_number: str) -> Receivable | None:
        items = self.client.request("GET", "/receivables", params={"invoice_number": invoice_number})["items"]
        if not items:
            return None
        r = items[0]
        return Receivable(r["id"], r["invoice_number"], Decimal(str(r["amount"])), r["status"])

    def settle(self, receivable_id: str, charge: Charge) -> None:
        self.client.request("POST", f"/receivables/{receivable_id}/settlements", json={
            "amount": f"{charge.amount:.2f}", "date": charge.paid_at[:10],
            "method": charge.method, "external_id": charge.id})


# nomes antigos, mantidos por compatibilidade
GatewayClient, ErpClient = RestGateway, RestErp
