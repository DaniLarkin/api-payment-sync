"""Registro de plataformas. Para adicionar uma nova:

1. Copie `exemplo_plataforma.py`, renomeie (ex.: `asaas.py`) e ajuste URLs e campos.
2. Registre aqui em GATEWAYS ou ERPS.
3. Use: GATEWAY=asaas python -m sync
"""
from __future__ import annotations

import os

from ..clients import RestErp, RestGateway
from ..http import RetryingClient
from .exemplo_plataforma import ExemploErp, ExemploGateway


def _client(prefix: str) -> RetryingClient:
    return RetryingClient(os.environ[f"{prefix}_URL"], os.environ[f"{prefix}_TOKEN"])


GATEWAYS = {
    "rest": lambda: RestGateway(_client("GATEWAY")),
    "exemplo": lambda: ExemploGateway(_client("GATEWAY")),
}
ERPS = {
    "rest": lambda: RestErp(_client("ERP")),
    "exemplo": lambda: ExemploErp(_client("ERP")),
}


def build(kind: str, name: str):
    registry = GATEWAYS if kind == "gateway" else ERPS
    if name not in registry:
        raise SystemExit(f"{kind} '{name}' não existe. Opções: {', '.join(registry)}")
    return registry[name]()
