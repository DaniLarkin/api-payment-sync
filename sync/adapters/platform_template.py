"""TEMPLATE for connecting a real platform. Copy this file and change every spot marked CHANGE.

The endpoint and field names below are illustrative: always check them against the platform's
official API documentation (e.g. Stripe, Asaas, Mercado Pago, QuickBooks, Conta Azul, Omie).
"""
from __future__ import annotations

from decimal import Decimal
from typing import Iterator

from ..http import RetryingClient
from ..ports import Charge, Receivable

# CHANGE: how the platform names each payment method -> internal name
METHODS = {"BANK_SLIP": "BOLETO", "PIX": "PIX", "CREDIT_CARD": "CARD"}


class TemplateGateway:
    def __init__(self, client: RetryingClient):
        self.client = client

    def paid_charges(self, since: str) -> Iterator[Charge]:
        offset = 0
        while True:
            # CHANGE: endpoint, "paid" filter and date filter used by the platform
            data = self.client.request("GET", "/payments", params={
                "status": "RECEIVED", "paymentDate_ge": since[:10], "offset": offset, "limit": 100})
            for p in data["data"]:
                yield Charge(
                    id=p["id"],                                      # CHANGE: payment id
                    invoice_number=p["externalReference"],           # CHANGE: field linking to the invoice
                    amount=Decimal(str(p["value"])),                 # CHANGE: amount paid
                    paid_at=f'{p["paymentDate"]}T00:00:00Z',         # CHANGE: payment date
                    method=METHODS.get(p["billingType"], p["billingType"]),
                )
            if not data.get("hasMore"):                              # CHANGE: how the API signals more pages
                return
            offset += 100


class TemplateErp:
    def __init__(self, client: RetryingClient):
        self.client = client

    def find_receivable(self, invoice_number: str) -> Receivable | None:
        # CHANGE: look up the receivable by invoice number
        items = self.client.request("GET", "/financial/receivables", params={"document": invoice_number})
        if not items:
            return None
        r = items[0]
        status = "PAID" if r["status"] in ("PAID", "ACQUITTED") else "OPEN"  # CHANGE: "paid" status values
        return Receivable(r["id"], invoice_number, Decimal(str(r["total"])), status)

    def settle(self, receivable_id: str, charge: Charge) -> None:
        # CHANGE: settlement endpoint and body
        self.client.request("POST", f"/financial/receivables/{receivable_id}/acquittance", json={
            "paymentDate": charge.paid_at[:10], "value": f"{charge.amount:.2f}",
            "note": f"Automatic settlement {charge.id}"})
