"""Regra de negócio: baixa automática no ERP dos boletos pagos no gateway."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .clients import ErpClient, GatewayClient
from .http import ApiError, AuthError

log = logging.getLogger(__name__)


@dataclass
class SyncReport:
    settled: list[str] = field(default_factory=list)
    already_settled: list[str] = field(default_factory=list)
    not_found: list[str] = field(default_factory=list)
    amount_mismatch: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def needs_attention(self) -> bool:
        return bool(self.not_found or self.amount_mismatch or self.errors)

    def summary(self) -> str:
        return (f"Baixados: {len(self.settled)} | Já baixados: {len(self.already_settled)} | "
                f"Não encontrados: {len(self.not_found)} | Valor divergente: {len(self.amount_mismatch)} | "
                f"Erros: {len(self.errors)}")


class SyncState:
    """Guarda a data da última sincronização para buscar só o que é novo."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def last_sync(self, default: str) -> str:
        return json.loads(self.path.read_text())["last_sync"] if self.path.exists() else default

    def save(self, timestamp: str) -> None:
        self.path.write_text(json.dumps({"last_sync": timestamp}))


class PaymentSync:
    def __init__(self, gateway: GatewayClient, erp: ErpClient, dry_run: bool = False):
        self.gateway, self.erp, self.dry_run = gateway, erp, dry_run

    def run(self, since: str) -> tuple[SyncReport, str]:
        report, newest = SyncReport(), since
        for charge in self.gateway.paid_charges(since):
            newest = max(newest, charge.paid_at)
            try:
                self._process(charge, report)
            except AuthError:
                raise
            except ApiError as exc:  # um boleto com problema não impede os outros
                log.error("Erro no boleto %s: %s", charge.invoice_number, exc)
                report.errors.append(f"{charge.invoice_number}: {exc}")
        log.info(report.summary())
        return report, newest

    def _process(self, charge, report: SyncReport) -> None:
        receivable = self.erp.find_receivable(charge.invoice_number)
        if receivable is None:
            report.not_found.append(charge.invoice_number)
            return
        if receivable["status"] == "PAID":
            report.already_settled.append(charge.invoice_number)  # idempotente: rodar 2x não duplica a baixa
            return
        expected = Decimal(str(receivable["amount"]))
        if charge.amount != expected:
            report.amount_mismatch.append(f"{charge.invoice_number}: ERP {expected} x pago {charge.amount}")
            return
        if not self.dry_run:
            self.erp.settle(receivable["id"], charge)
        report.settled.append(charge.invoice_number)
