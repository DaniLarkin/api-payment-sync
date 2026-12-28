"""Cenário de demonstração: um mês de pagamentos com todos os casos que acontecem na vida real."""
from __future__ import annotations

import httpx

from .clients import RestErp, RestGateway
from .fake_apis import FakeErp, FakeGateway, charge, receivable
from .http import RetryingClient


def build_demo():
    charges = [charge(i, "150.00", f"2026-12-{10 + i % 15:02d}T10:00:00Z", "PIX" if i % 3 else "BOLETO")
               for i in range(1, 21)]
    charges.append(charge(90, "140.00"))   # cliente pagou a menos
    charges.append(charge(91, "75.00"))    # pagamento sem fatura no ERP
    receivables = [receivable(i, "150.00", "PAID" if i <= 3 else "OPEN") for i in range(1, 21)]
    receivables.append(receivable(90, "150.00"))

    # a API do gateway "cai" duas vezes no começo: o retry resolve sozinho
    gateway = FakeGateway(charges, fail_first=[503, 429])
    erp = FakeErp(receivables)
    no_wait = lambda seconds: print(f"   ↻ API instável, nova tentativa em {seconds:.0f}s (simulado)")
    gw = RestGateway(RetryingClient("https://gateway.demo", "gw", httpx.MockTransport(gateway.handler), sleep=no_wait),
                     page_size=10)
    er = RestErp(RetryingClient("https://erp.demo", "erp-token", httpx.MockTransport(erp.handler), sleep=no_wait))
    return gw, er, erp
