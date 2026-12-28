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

## Como usar

```bash
pip install -r requirements.txt
export GATEWAY_URL=https://api.gateway.com GATEWAY_TOKEN=...
export ERP_URL=https://api.erp.com ERP_TOKEN=...
python -m sync --dry-run   # simula, sem alterar nada
python -m sync             # executa e salva a data da última sincronização
```

## Testes

```bash
pytest -q
```

13 testes usam APIs falsas (`httpx.MockTransport`), sem depender de sistemas reais. Eles cobrem: paginação com 250
pagamentos, retry e backoff, rate limit, idempotência, divergência de valor, erro de arredondamento, token inválido,
falha isolada de um registro, dry-run e sincronização incremental.

## Estrutura

```
sync/http.py      cliente HTTP com retry e erros claros
sync/clients.py   gateway (lista pagamentos) e ERP (busca e baixa)
sync/service.py   regra de negócio + relatório
sync/__main__.py  linha de comando
tests/            testes com APIs simuladas
```

---
Feito por **Danielli Larkin**: QA & AI Engineer, especialista em automação de APIs.
