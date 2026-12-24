"""Cliente HTTP educado: User-Agent identificado, pausa entre chamadas e novas tentativas."""

import os
import time

import requests

REPO = "https://github.com/gabcrrstt/dengue-ro"


def user_agent() -> str:
    contact = os.environ.get("DENGUE_RO_CONTACT", "").strip()
    return f"dengue-ro/0.1 (+{REPO}{'; ' + contact if contact else ''})"


class PoliteClient:
    """Faz GETs espaçados por `delay` segundos e repete em 429/5xx com espera crescente."""

    def __init__(self, delay: float = 1.5, retries: int = 3, timeout: int = 60):
        self.delay = delay
        self.retries = retries
        self.timeout = timeout
        self._last = 0.0
        self.session = requests.Session()
        self.session.headers["User-Agent"] = user_agent()

    def get(self, url: str, params: dict | None = None) -> requests.Response:
        for attempt in range(self.retries + 1):
            wait = self.delay - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException:
                if attempt == self.retries:
                    raise
            else:
                if resp.status_code not in (429, 500, 502, 503, 504):
                    resp.raise_for_status()
                    return resp
                if attempt == self.retries:
                    resp.raise_for_status()
            time.sleep(5 * 2**attempt)
        raise RuntimeError("inalcançável")
