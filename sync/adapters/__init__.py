"""Platform registry. To add a new one:

1. Copy `platform_template.py`, rename it (e.g. `stripe.py`) and adjust URLs and fields.
2. Register it here in GATEWAYS or ERPS.
3. Run: GATEWAY=stripe python -m sync
"""
from __future__ import annotations

import os

from ..clients import RestErp, RestGateway
from ..http import RetryingClient
from .platform_template import TemplateErp, TemplateGateway


def _client(prefix: str) -> RetryingClient:
    return RetryingClient(os.environ[f"{prefix}_URL"], os.environ[f"{prefix}_TOKEN"])


GATEWAYS = {
    "rest": lambda: RestGateway(_client("GATEWAY")),
    "template": lambda: TemplateGateway(_client("GATEWAY")),
}
ERPS = {
    "rest": lambda: RestErp(_client("ERP")),
    "template": lambda: TemplateErp(_client("ERP")),
}


def build(kind: str, name: str):
    registry = GATEWAYS if kind == "gateway" else ERPS
    if name not in registry:
        raise SystemExit(f"{kind} '{name}' does not exist. Options: {', '.join(registry)}")
    return registry[name]()
