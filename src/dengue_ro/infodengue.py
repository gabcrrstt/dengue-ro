"""API alertcity do InfoDengue: download, conversão e série semanal compacta."""

from datetime import UTC, datetime

from .http import PoliteClient

API_URL = "https://info.dengue.mat.br/api/alertcity"
# colunas guardadas por semana, na ordem usada nas linhas compactas
COLUMNS = ["se", "date", "cases", "cases_notified", "temp", "humidity", "level", "rt"]


def _num(value) -> float | None:
    """Converte número ou texto numérico (a API devolve clima como string) em float."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_rows(raw: list[dict]) -> dict:
    """Converte a resposta da API em {pop, rows}, linhas em ordem cronológica.

    Cada linha segue COLUMNS. `cases` usa `casos_est` (estimativa com correção de atraso
    de notificação); `cases_notified` é `casos`. `date` é o início da semana (ISO).
    """
    rows = []
    pop = None
    for r in sorted(raw, key=lambda r: r["SE"]):
        date = datetime.fromtimestamp(r["data_iniSE"] / 1000, UTC).date().isoformat()
        rows.append(
            [
                int(r["SE"]),
                date,
                _num(r.get("casos_est")),
                _num(r.get("casos")),
                _num(r.get("tempmed")),
                _num(r.get("umidmed")),
                r.get("nivel"),
                _num(r.get("Rt")),
            ]
        )
        pop = _num(r.get("pop")) or pop
    return {"pop": int(pop) if pop else None, "rows": rows}


def fetch_city(
    client: PoliteClient, geocode: int, disease: str, year_start: int, year_end: int
) -> dict:
    params = {
        "geocode": geocode,
        "disease": disease,
        "format": "json",
        "ew_start": 1,
        "ew_end": 53,
        "ey_start": year_start,
        "ey_end": year_end,
    }
    data = parse_rows(client.get(API_URL, params=params).json())
    data["fetched_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    return data
