"""Cliente HTTP com retry: erros temporários (429/5xx/timeout) não derrubam a sincronização."""
from __future__ import annotations

import logging
import time

import httpx

log = logging.getLogger(__name__)
RETRYABLE = {429, 500, 502, 503, 504}


class ApiError(Exception):
    pass


class AuthError(ApiError):
    """Token inválido: não adianta continuar, a sincronização inteira para."""


class RetryingClient:
    def __init__(self, base_url: str, token: str, transport: httpx.BaseTransport | None = None,
                 max_retries: int = 4, backoff: float = 1.0, sleep=time.sleep):
        self.http = httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {token}"},
                                 timeout=20, transport=transport)
        self.max_retries, self.backoff, self.sleep = max_retries, backoff, sleep

    def request(self, method: str, path: str, **kwargs) -> dict:
        for attempt in range(self.max_retries + 1):
            try:
                r = self.http.request(method, path, **kwargs)
            except httpx.TransportError as exc:
                if attempt == self.max_retries:
                    raise ApiError(f"{method} {path}: falha de rede ({exc})") from exc
                self._wait(attempt, None)
                continue
            if r.status_code in RETRYABLE and attempt < self.max_retries:
                log.warning("%s %s -> %s, tentativa %d", method, path, r.status_code, attempt + 1)
                self._wait(attempt, r.headers.get("Retry-After"))
                continue
            if r.status_code in (401, 403):
                raise AuthError(f"{method} {path}: acesso negado ({r.status_code}). Verifique o token.")
            if r.status_code >= 400:
                raise ApiError(f"{method} {path}: erro {r.status_code} - {r.text[:200]}")
            return r.json() if r.content else {}
        raise ApiError(f"{method} {path}: esgotou as tentativas")

    def _wait(self, attempt: int, retry_after: str | None):
        delay = float(retry_after) if retry_after and retry_after.isdigit() else self.backoff * 2 ** attempt
        self.sleep(delay)
