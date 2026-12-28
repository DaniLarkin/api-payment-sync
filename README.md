# 💳 API Payment Sync: baixa automática de boletos no ERP

Integração em Python entre um **gateway de pagamentos** (boletos e Pix) e um **ERP financeiro**.
Ela busca os pagamentos confirmados e dá baixa automática nas contas a receber, sem trabalho manual.

![CI](../../actions/workflows/ci.yml/badge.svg)

Funciona com qualquer par de APIs REST, como Asaas, Iugu ou Mercado Pago de um lado e Conta Azul, Omie ou Bling do outro.
Basta adaptar os dois clientes em `sync/clients.py`.

## O que ela resolve

| Situação real | Como a integração trata |
|---|---|
| A API cai ou fica lenta (erros 502, 503, timeout) | Tenta de novo com espera crescente (1s, 2s, 4s...) |
| Limite de requisições (429) | Respeita o `Retry-After` informado pela API |
| A sincronização roda duas vezes | **Idempotente**: não duplica nenhuma baixa |
| Muitos pagamentos | Lê todas as páginas da API |
| Valor pago diferente do valor da fatura | **Não dá baixa** e coloca no relatório para revisão |
| Fatura não existe no ERP | Coloca no relatório |
| Um registro com erro | Os outros continuam sendo processados |
| Token inválido | Para tudo com uma mensagem clara |
| Centavos | Usa `Decimal`, sem erros de arredondamento de float |

Ao final, mostra um relatório:
```
Baixados: 42 | Já baixados: 3 | Não encontrados: 1 | Valor divergente: 1 | Erros: 0
```
O código de saída é `1` quando algo precisa de atenção, o que facilita alertas no cron, no n8n ou no GitHub Actions.

## Demonstração (sem conectar em nada)

```bash
pip install -r requirements.txt
python -m sync --demo
```

```
Modo demonstração: gateway e ERP simulados

   ↻ API instável, nova tentativa em 1s (simulado)
   ↻ API instável, nova tentativa em 2s (simulado)

Baixados: 17 | Já baixados: 3 | Não encontrados: 1 | Valor divergente: 1 | Erros: 0
Baixas gravadas no ERP simulado: 17
   ⚠ revisar: NF-90: ERP 150.00 x pago 140.00
   ⚠ revisar: NF-91
```

O cenário simula um mês real: pagamentos via Pix e boleto, faturas já baixadas, um cliente que pagou a menos,
um pagamento sem fatura e uma API que cai duas vezes antes de responder.

## Conectando plataformas reais

A regra de negócio só conversa com dois **contratos** (`sync/ports.py`): `PaymentGateway` e `Erp`.
Cada plataforma é um **adaptador** que traduz a API dela para esses contratos. Trocar de plataforma não mexe na regra.

```
gateway real ─► adaptador ─┐                      ┌─► adaptador ─► ERP real
                           ├─► PaymentSync (regra)─┤
gateway demo ─► adaptador ─┘                      └─► adaptador ─► ERP demo
```

1. Copie `sync/adapters/exemplo_plataforma.py` (ex.: `asaas.py`) e ajuste os pontos marcados com `TROCAR`:
   endpoints, nomes dos campos e status, conforme a documentação oficial.
2. Registre o adaptador em `sync/adapters/__init__.py`.
3. Rode:

```bash
export GATEWAY=asaas GATEWAY_URL=https://... GATEWAY_TOKEN=...
export ERP=contaazul ERP_URL=https://... ERP_TOKEN=...
python -m sync --dry-run   # mostra o que faria, sem alterar nada
python -m sync             # executa e salva a data da última sincronização
```

Os retries, a paginação, a idempotência, o relatório e os testes continuam valendo para qualquer adaptador novo.

## Testes

```bash
pytest -q
```

15 testes usam APIs simuladas (`httpx.MockTransport`), sem depender de sistemas reais. Eles cobrem: paginação com 250
pagamentos, retry e backoff, rate limit, idempotência, divergência de valor, erro de arredondamento, token inválido,
falha isolada de um registro, dry-run, sincronização incremental, o modelo de adaptador e o cenário de demonstração.

## Estrutura

```
sync/ports.py                  contratos (PaymentGateway, Erp) e formatos internos
sync/service.py                regra de negócio + relatório
sync/http.py                   cliente HTTP com retry e erros claros
sync/clients.py                adaptadores REST genéricos
sync/adapters/                 adaptadores de plataformas + modelo para criar novos
sync/fake_apis.py, demo.py     APIs simuladas e cenário de demonstração
sync/__main__.py               linha de comando
tests/                         testes
```

---
Feito por **Danielli Larkin**: QA & AI Engineer, especialista em automação de APIs.
