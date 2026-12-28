"""Execução:
    python -m sync --demo                 demonstração com APIs simuladas (não conecta em nada)
    python -m sync --dry-run              plataformas reais, só mostra o que faria
    GATEWAY=exemplo ERP=exemplo python -m sync
"""
import argparse
import logging
import os
import sys

from .service import PaymentSync, SyncState


def main() -> int:
    parser = argparse.ArgumentParser(description="Baixa automática de boletos/Pix pagos no ERP")
    parser.add_argument("--demo", action="store_true", help="roda com APIs simuladas, sem conectar em nada")
    parser.add_argument("--dry-run", action="store_true", help="mostra o que faria, sem alterar o ERP")
    parser.add_argument("--since", default="2026-01-01T00:00:00Z")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING if args.demo else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    if args.demo:
        from .demo import build_demo
        gateway, erp, fake_erp = build_demo()
        print("Modo demonstração: gateway e ERP simulados\n")
        report, _ = PaymentSync(gateway, erp).run(args.since)
        print(f"\n{report.summary()}")
        print(f"Baixas gravadas no ERP simulado: {len(fake_erp.settlements)}")
        for item in report.amount_mismatch + report.not_found:
            print(f"   ⚠ revisar: {item}")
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
