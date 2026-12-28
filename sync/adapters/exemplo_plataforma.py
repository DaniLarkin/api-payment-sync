"""MODELO para conectar uma plataforma real. Copie este arquivo e troque os pontos marcados com TROCAR.

Os nomes de endpoints e campos abaixo são ilustrativos: confira sempre na documentação oficial
da plataforma (ex.: docs do Asaas, Iugu, Conta Azul, Omie, Bling).
"""
from __future__ import annotations

from decimal import Decimal
from typing import Iterator

from ..http import RetryingClient
from ..ports import Charge, Receivable

# TROCAR: como a plataforma chama cada forma de pagamento -> nome interno
METHODS = {"BANK_SLIP": "BOLETO", "PIX": "PIX", "CREDIT_CARD": "CARTAO"}


class ExemploGateway:
    def __init__(self, client: RetryingClient):
        self.client = client

    def paid_charges(self, since: str) -> Iterator[Charge]:
        offset = 0
        while True:
            # TROCAR: endpoint, filtro de "pago" e filtro de data da plataforma
            data = self.client.request("GET", "/payments", params={
                "status": "RECEIVED", "paymentDate_ge": since[:10], "offset": offset, "limit": 100})
            for p in data["data"]:
                yield Charge(
                    id=p["id"],                                      # TROCAR: id do pagamento
                    invoice_number=p["externalReference"],           # TROCAR: campo que liga à nota/fatura
                    amount=Decimal(str(p["value"])),                 # TROCAR: valor pago
                    paid_at=f'{p["paymentDate"]}T00:00:00Z',         # TROCAR: data do pagamento
                    method=METHODS.get(p["billingType"], p["billingType"]),
                )
            if not data.get("hasMore"):                              # TROCAR: como a API indica mais páginas
                return
            offset += 100


class ExemploErp:
    def __init__(self, client: RetryingClient):
        self.client = client

    def find_receivable(self, invoice_number: str) -> Receivable | None:
        # TROCAR: busca da conta a receber pelo número da nota/fatura
        items = self.client.request("GET", "/financial/receivables", params={"document": invoice_number})
        if not items:
            return None
        r = items[0]
        status = "PAID" if r["status"] in ("PAID", "ACQUITTED") else "OPEN"  # TROCAR: status de quitado
        return Receivable(r["id"], invoice_number, Decimal(str(r["total"])), status)

    def settle(self, receivable_id: str, charge: Charge) -> None:
        # TROCAR: endpoint e corpo da baixa
        self.client.request("POST", f"/financial/receivables/{receivable_id}/acquittance", json={
            "paymentDate": charge.paid_at[:10], "value": f"{charge.amount:.2f}", "note": f"Baixa automática {charge.id}"})
