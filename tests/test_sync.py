import httpx
import pytest

from sync.clients import ErpClient, GatewayClient
from sync.http import ApiError, RetryingClient
from sync.service import PaymentSync, SyncState
from sync.fake_apis import FakeErp, FakeGateway, charge, receivable

SINCE = "2026-12-01T00:00:00Z"


def build(gateway: FakeGateway, erp: FakeErp, dry_run=False, erp_token="erp-token", sleeps=None):
    sleep = (sleeps.append if sleeps is not None else lambda s: None)
    gw = GatewayClient(RetryingClient("https://gateway.test", "gw", httpx.MockTransport(gateway.handler), sleep=sleep))
    er = ErpClient(RetryingClient("https://erp.test", erp_token, httpx.MockTransport(erp.handler), sleep=sleep))
    return PaymentSync(gw, er, dry_run=dry_run)


def test_paid_boletos_are_settled_in_erp():
    erp = FakeErp([receivable(1), receivable(2, "89.90")])
    report, _ = build(FakeGateway([charge(1), charge(2, "89.90", method="PIX")]), erp).run(SINCE)
    assert report.settled == ["INV-1", "INV-2"]
    assert [s["external_id"] for s in erp.settlements] == ["ch_1", "ch_2"]
    assert erp.settlements[1]["method"] == "PIX" and erp.settlements[1]["date"] == "2026-12-10"


def test_running_twice_does_not_duplicate_settlement():
    gateway, erp = FakeGateway([charge(1)]), FakeErp([receivable(1)])
    build(gateway, erp).run(SINCE)
    report, _ = build(gateway, erp).run(SINCE)
    assert len(erp.settlements) == 1 and report.already_settled == ["INV-1"]


def test_pagination_fetches_all_pages():
    charges = [charge(i) for i in range(250)]
    erp = FakeErp([receivable(i) for i in range(250)])
    report, _ = build(FakeGateway(charges), erp).run(SINCE)
    assert len(report.settled) == 250


def test_amount_mismatch_is_reported_not_settled():
    erp = FakeErp([receivable(1, "150.00")])
    report, _ = build(FakeGateway([charge(1, "140.00")]), erp).run(SINCE)
    assert erp.settlements == [] and report.amount_mismatch and report.needs_attention


def test_decimal_amounts_have_no_float_rounding_bug():
    erp = FakeErp([receivable(1, "0.30")])
    report, _ = build(FakeGateway([charge(1, 0.1 + 0.2)]), erp).run(SINCE)  # 0.30000000000000004
    assert report.amount_mismatch  # never silently accepts an "almost equal" amount


def test_invoice_missing_in_erp_is_reported():
    report, _ = build(FakeGateway([charge(7)]), FakeErp([])).run(SINCE)
    assert report.not_found == ["INV-7"]


def test_temporary_errors_are_retried_with_backoff():
    sleeps = []
    gateway = FakeGateway([charge(1)], fail_first=[503, 502])
    report, _ = build(gateway, FakeErp([receivable(1)]), sleeps=sleeps).run(SINCE)
    assert report.settled == ["INV-1"] and sleeps == [1.0, 2.0]


def test_rate_limit_respects_retry_after():
    sleeps = []
    build(FakeGateway([charge(1)], fail_first=[429]), FakeErp([receivable(1)]), sleeps=sleeps).run(SINCE)
    assert sleeps == [2.0]


def test_gives_up_after_max_retries():
    with pytest.raises(ApiError, match="503"):
        build(FakeGateway([charge(1)], fail_first=[503] * 10), FakeErp([])).run(SINCE)


def test_invalid_token_fails_with_clear_message():
    with pytest.raises(ApiError, match="Check the token"):
        build(FakeGateway([charge(1)]), FakeErp([receivable(1)]), erp_token="errado").run(SINCE)


def test_one_bad_record_does_not_stop_the_others():
    erp = FakeErp([receivable(1), receivable(2)], broken_invoice="INV-1")
    report, _ = build(FakeGateway([charge(1), charge(2)]), erp).run(SINCE)
    assert report.settled == ["INV-2"] and "INV-1" in report.errors[0]


def test_dry_run_changes_nothing():
    erp = FakeErp([receivable(1)])
    report, _ = build(FakeGateway([charge(1)]), erp, dry_run=True).run(SINCE)
    assert report.settled == ["INV-1"] and erp.settlements == []


def test_only_new_payments_are_fetched_and_cursor_advances(tmp_path):
    charges = [charge(1, paid_at="2026-11-20T10:00:00Z"), charge(2, paid_at="2026-12-15T09:30:00Z")]
    report, newest = build(FakeGateway(charges), FakeErp([receivable(1), receivable(2)])).run(SINCE)
    assert report.settled == ["INV-2"] and newest == "2026-12-15T09:30:00Z"
    state = SyncState(tmp_path / "state.json")
    state.save(newest)
    assert state.last_sync(SINCE) == newest
