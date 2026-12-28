# 💳 API Payment Sync: automatic invoice settlement in the ERP

A Python integration between a **payment gateway** (boleto and Pix) and a **finance ERP**.
It fetches confirmed payments and automatically settles the matching receivables, with no manual work.

![CI](../../actions/workflows/ci.yml/badge.svg)

![Demo](docs/demo.gif)

*Demo of the project running. Full-quality video: [docs/demo.mp4](docs/demo.mp4)*

It works with any pair of REST APIs, such as Stripe, Asaas or Mercado Pago on one side and QuickBooks, Conta Azul
or Omie on the other. Each platform is a small adapter (see below).

## Real-world problems it handles

| Situation | How the integration handles it |
|---|---|
| The API goes down or slows down (502, 503, timeouts) | Retries with exponential backoff (1s, 2s, 4s...) |
| Rate limiting (429) | Honors the API's `Retry-After` header |
| The sync runs twice | **Idempotent**: never settles the same invoice twice |
| Lots of payments | Reads every page of the API |
| Amount paid differs from the invoice | **Does not settle**; flags it in the report for review |
| Invoice doesn't exist in the ERP | Flags it in the report |
| One record fails | All the others are still processed |
| Invalid token | Stops right away with a clear message |
| Cents | Uses `Decimal`, no floating-point rounding bugs |

At the end it prints a report:
```
Settled: 42 | Already settled: 3 | Not found: 1 | Amount mismatch: 1 | Errors: 0
```
The exit code is `1` when something needs attention, which makes alerts easy from cron, n8n or GitHub Actions.

## Demo (connects to nothing)

```bash
pip install -r requirements.txt
python -m sync --demo
```

```
Demo mode: simulated gateway and ERP

   ↻ unstable API, retrying in 1s (simulated)
   ↻ unstable API, retrying in 2s (simulated)

Settled: 17 | Already settled: 3 | Not found: 1 | Amount mismatch: 1 | Errors: 0
Settlements written to the simulated ERP: 17
   ⚠ review: INV-90: ERP 150.00 vs paid 140.00
   ⚠ review: INV-91
```

The scenario simulates a real month: Pix and boleto payments, invoices that were already settled, a customer who
underpaid, a payment with no invoice, and an API that fails twice before answering.

## Connecting real platforms

The business rule only talks to two **contracts** (`sync/ports.py`): `PaymentGateway` and `Erp`.
Each platform is an **adapter** that translates its API into those contracts. Switching platforms never touches the rule.

```
real gateway ─► adapter ─┐                        ┌─► adapter ─► real ERP
                         ├─► PaymentSync (rule) ──┤
demo gateway ─► adapter ─┘                        └─► adapter ─► demo ERP
```

1. Copy `sync/adapters/platform_template.py` (e.g. to `stripe.py`) and change every spot marked `CHANGE`:
   endpoints, field names and statuses, following the platform's official docs.
2. Register the adapter in `sync/adapters/__init__.py`.
3. Run:

```bash
export GATEWAY=stripe GATEWAY_URL=https://... GATEWAY_TOKEN=...
export ERP=quickbooks ERP_URL=https://... ERP_TOKEN=...
python -m sync --dry-run   # shows what it would do, changes nothing
python -m sync             # runs and stores the last sync timestamp
```

Retries, pagination, idempotency, the report and the tests keep working for any new adapter.

## Tests

```bash
pytest -q
```

15 tests use simulated APIs (`httpx.MockTransport`) and don't depend on any real system. They cover: pagination with
250 payments, retries and backoff, rate limiting, idempotency, amount mismatch, float rounding, invalid token,
isolated record failure, dry run, incremental sync, the adapter template and the demo scenario.

## Project layout

```
sync/ports.py                  contracts (PaymentGateway, Erp) and internal formats
sync/service.py                business rule + report
sync/http.py                   HTTP client with retries and clear errors
sync/clients.py                generic REST adapters
sync/adapters/                 platform adapters + template for new ones
sync/fake_apis.py, demo.py     simulated APIs and demo scenario
sync/__main__.py               command line
tests/                         tests
```

---
Built by **Danielli Larkin**: QA & AI Engineer specialized in API automation.
