"""The adapter template fulfils the contract and works with the business rule without changing it."""
import json

import httpx

from sync.adapters.platform_template import TemplateErp, TemplateGateway
from sync.demo import build_demo
from sync.http import RetryingClient
from sync.service import PaymentSync


def test_template_adapter_works_with_the_same_business_rule():
    settled = []

    def gateway_api(request):
        return httpx.Response(200, json={"hasMore": False, "data": [{
            "id": "pay_1", "externalReference": "INV-1", "value": 99.9,
            "paymentDate": "2026-12-20", "billingType": "BANK_SLIP"}]})

    def erp_api(request):
        if request.method == "GET":
            return httpx.Response(200, json=[{"id": "r1", "total": "99.90", "status": "OPEN"}])
        settled.append(json.loads(request.content))
        return httpx.Response(200, json={})

    gw = TemplateGateway(RetryingClient("https://gw", "t", httpx.MockTransport(gateway_api)))
    erp = TemplateErp(RetryingClient("https://erp", "t", httpx.MockTransport(erp_api)))
    report, _ = PaymentSync(gw, erp).run("2026-12-01T00:00:00Z")

    assert report.settled == ["INV-1"]
    assert settled == [{"paymentDate": "2026-12-20", "value": "99.90", "note": "Automatic settlement pay_1"}]


def test_demo_scenario_runs_offline():
    gw, erp, fake = build_demo()
    report, _ = PaymentSync(gw, erp).run("2026-01-01T00:00:00Z")
    assert len(report.settled) == 17 and len(report.already_settled) == 3
    assert report.not_found == ["INV-91"] and len(report.amount_mismatch) == 1
    assert len(fake.settlements) == 17
