"""Usage:
    python -m sync --demo                 demo with simulated APIs (connects to nothing)
    python -m sync --dry-run              real platforms, only shows what it would do
    GATEWAY=template ERP=template python -m sync
"""
import argparse
import logging
import os
import sys

from .service import PaymentSync, SyncState


def main() -> int:
    parser = argparse.ArgumentParser(description="Automatically settle paid boleto/Pix invoices in the ERP")
    parser.add_argument("--demo", action="store_true", help="run with simulated APIs, connecting to nothing")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen without changing the ERP")
    parser.add_argument("--since", default="2026-01-01T00:00:00Z")
    args = parser.parse_args()
    logging.basicConfig(level=logging.ERROR if args.demo else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    if args.demo:
        from .demo import build_demo
        gateway, erp, fake_erp = build_demo()
        print("Demo mode: simulated gateway and ERP\n")
        report, _ = PaymentSync(gateway, erp).run(args.since)
        print(f"\n{report.summary()}")
        print(f"Settlements written to the simulated ERP: {len(fake_erp.settlements)}")
        for item in report.amount_mismatch + report.not_found:
            print(f"   ⚠ review: {item}")
        return 0

    from .adapters import build
    gateway = build("gateway", os.getenv("GATEWAY", "rest"))
    erp = build("erp", os.getenv("ERP", "rest"))
    state = SyncState(os.getenv("STATE_FILE", ".sync_state.json"))
    report, newest = PaymentSync(gateway, erp, dry_run=args.dry_run).run(state.last_sync(args.since))
    print(report.summary())
    if not args.dry_run and not report.errors:
        state.save(newest)
    return 1 if report.needs_attention else 0


if __name__ == "__main__":
    sys.exit(main())
