"""Business rule: automatically settle in the ERP the invoices paid through the payment gateway."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from .http import ApiError, AuthError
from .ports import Erp, PaymentGateway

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
        return (f"Settled: {len(self.settled)} | Already settled: {len(self.already_settled)} | "
                f"Not found: {len(self.not_found)} | Amount mismatch: {len(self.amount_mismatch)} | "
                f"Errors: {len(self.errors)}")


class SyncState:
    """Stores the last sync timestamp so only new payments are fetched."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def last_sync(self, default: str) -> str:
        return json.loads(self.path.read_text())["last_sync"] if self.path.exists() else default

    def save(self, timestamp: str) -> None:
        self.path.write_text(json.dumps({"last_sync": timestamp}))


class PaymentSync:
    def __init__(self, gateway: PaymentGateway, erp: Erp, dry_run: bool = False):
        self.gateway, self.erp, self.dry_run = gateway, erp, dry_run

    def run(self, since: str) -> tuple[SyncReport, str]:
        report, newest = SyncReport(), since
        for charge in self.gateway.paid_charges(since):
            newest = max(newest, charge.paid_at)
            try:
                self._process(charge, report)
            except AuthError:
                raise
            except ApiError as exc:  # one bad record must not stop the others
                log.error("Error on invoice %s: %s", charge.invoice_number, exc)
                report.errors.append(f"{charge.invoice_number}: {exc}")
        log.info(report.summary())
        return report, newest

    def _process(self, charge, report: SyncReport) -> None:
        receivable = self.erp.find_receivable(charge.invoice_number)
        if receivable is None:
            report.not_found.append(charge.invoice_number)
            return
        if receivable.status == "PAID":
            report.already_settled.append(charge.invoice_number)  # idempotent: running twice never settles twice
            return
        if charge.amount != receivable.amount:
            report.amount_mismatch.append(f"{charge.invoice_number}: ERP {receivable.amount} vs paid {charge.amount}")
            return
        if not self.dry_run:
            self.erp.settle(receivable.id, charge)
        report.settled.append(charge.invoice_number)
