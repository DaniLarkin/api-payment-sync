"""Execução: python -m sync [--dry-run]. Ideal para agendar (cron, GitHub Actions, n8n)."""
import argparse
import logging
import os
import sys

from .clients import ErpClient, GatewayClient
from .http import RetryingClient
from .service import PaymentSync, SyncState


def main() -> int:
    parser = argparse.ArgumentParser(description="Baixa automática de boletos pagos no ERP")
    parser.add_argument("--dry-run", action="store_true", help="mostra o que faria, sem alterar o ERP")
    parser.add_argument("--since", default="2026-01-01T00:00:00Z")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    gateway = GatewayClient(RetryingClient(os.environ["GATEWAY_URL"], os.environ["GATEWAY_TOKEN"]))
    erp = ErpClient(RetryingClient(os.environ["ERP_URL"], os.environ["ERP_TOKEN"]))
    state = SyncState(os.getenv("STATE_FILE", ".sync_state.json"))

    report, newest = PaymentSync(gateway, erp, dry_run=args.dry_run).run(state.last_sync(args.since))
    print(report.summary())
    if not args.dry_run and not report.errors:
        state.save(newest)
    return 1 if report.needs_attention else 0


if __name__ == "__main__":
    sys.exit(main())
