"""Simulated APIs (httpx.MockTransport): used by the tests and by --demo mode, connecting to nothing."""
from __future__ import annotations

import json
from decimal import Decimal

import httpx


class FakeGateway:
    def __init__(self, charges: list[dict], fail_first: list[int] | None = None):
        self.charges = charges
        self.fail_first = list(fail_first or [])  # statuses to return before answering correctly
        self.calls = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        if self.fail_first:
            status = self.fail_first.pop(0)
            return httpx.Response(status, headers={"Retry-After": "2"} if status == 429 else {})
        p = request.url.params
        since, limit, offset = p["paid_since"], int(p["limit"]), int(p["offset"])
        paid = [c for c in self.charges if c["paid_at"] >= since]
        page = paid[offset:offset + limit]
        return httpx.Response(200, json={"data": page, "has_more": offset + limit < len(paid)})


class FakeErp:
    def __init__(self, receivables: list[dict], broken_invoice: str | None = None):
        self.receivables = {r["invoice_number"]: dict(r) for r in receivables}
        self.settlements: list[dict] = []
        self.broken_invoice = broken_invoice

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("Authorization") != "Bearer erp-token":
            return httpx.Response(401)
        if request.method == "GET" and request.url.path == "/receivables":
            inv = request.url.params["invoice_number"]
            if inv == self.broken_invoice:
                return httpx.Response(422, text="record locked")
            r = self.receivables.get(inv)
            return httpx.Response(200, json={"items": [r] if r else []})
        if request.method == "POST" and request.url.path.endswith("/settlements"):
            rid = request.url.path.split("/")[2]
            body = json.loads(request.content)
            rec = next(r for r in self.receivables.values() if r["id"] == rid)
            assert Decimal(body["amount"]) == Decimal(str(rec["amount"]))
            rec["status"] = "PAID"
            self.settlements.append({"receivable": rid, **body})
            return httpx.Response(201, json={"ok": True})
        return httpx.Response(404)


def charge(n: int, amount="150.00", paid_at="2026-12-10T10:00:00Z", method="BOLETO"):
    return {"id": f"ch_{n}", "invoice_number": f"INV-{n}", "amount": amount, "paid_at": paid_at, "method": method}


def receivable(n: int, amount="150.00", status="OPEN"):
    return {"id": f"rec_{n}", "invoice_number": f"INV-{n}", "amount": amount, "status": status}
