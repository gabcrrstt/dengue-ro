"""Baixa as séries, calcula os indicadores e a previsão e grava docs/data/*.json.

Uso: python -m dengue_ro.build [--max-age-hours 12] [--delay 1.5]

Se uma cidade falhar, a série anterior (data/series_<doença>.json) é mantida e a cidade
fica marcada como `stale`. Sem nenhum dado, o processo termina com erro e nada é publicado.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import requests

from . import ibge, infodengue
from .features import HORIZONS, build_dataset, build_grid
from .forecast import evaluate, forecast_all
from .http import PoliteClient
from .metrics import incidence, level_name, trend

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = ROOT / "docs" / "data"
DISEASES = {"dengue": 2015, "chikungunya": 2021}  # ano inicial da série de cada doença
SERIES_WEEKS = 52
STALE_AFTER_HOURS = 72


def load_json(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def save_json(path: Path, obj, indent=None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, separators=(",", ":"), indent=indent) + "\n"
    )


def age_hours(iso: str, now: datetime) -> float:
    return (now - datetime.fromisoformat(iso)).total_seconds() / 3600


def refresh_series(client, cities, disease, max_age, now) -> dict:
    """Atualiza data/series_<doença>.json; reaproveita o que já está fresco ou em caso de erro."""
    path = DATA / f"series_{disease}.json"
    series = load_json(path, {})
    failures = []
    for city in cities:
        key = str(city["geocode"])
        old = series.get(key)
        if old and age_hours(old["fetched_at"], now) < max_age:
            continue
        try:
            series[key] = infodengue.fetch_city(
                client, city["geocode"], disease, DISEASES[disease], now.year
            )
        except (
            requests.RequestException,
            ValueError,
            KeyError,
        ) as exc:  # rede, HTTP ou JSON inválido: mantém o dado anterior
            failures.append(f"{city['name']}: {exc}")
    if failures:
        print(f"[{disease}] {len(failures)} falha(s):", *failures, sep="\n  ", file=sys.stderr)
    save_json(path, series)
    return {int(k): v for k, v in series.items() if v["rows"]}


def city_summary(s: dict, now: datetime) -> dict:
    """Cartão da cidade: semana atual, incidência, nível, tendência e últimas 52 semanas."""
    rows = s["rows"]
    last = rows[-1]
    cases = [r[2] for r in rows]
    tail = rows[-SERIES_WEEKS:]
    return {
        "se": last[0],
        "week_start": last[1],
        "cases": last[2],
        "cases_notified": last[3],
        "incidence": _r(incidence(last[2], s["pop"])),
        "level": last[6],
        "level_name": level_name(last[6]),
        "trend": trend(cases),
        "rt": _r(last[7]),
        "series_dates": [r[1] for r in tail],
        "series_cases": [r[2] for r in tail],
        "series_inc": [_r(incidence(r[2], s["pop"])) for r in tail],
        "stale": age_hours(s["fetched_at"], now) > STALE_AFTER_HOURS,
    }


def _r(v, n=2):
    return None if v is None else round(float(v), n)


def run_model(series: dict) -> tuple[dict, dict]:
    grid = build_grid(series)
    evals = evaluate({h: build_dataset(grid, h) for h in HORIZONS}, grid["pop"])
    for h in HORIZONS:
        pooled = evals[h]["pooled"]
        if pooled:
            m, p, s = (
                pooled["model"]["mae_inc"],
                pooled["persistence"]["mae_inc"],
                pooled["seasonal"]["mae_inc"],
            )
            print(f"[modelo] h={h}: MAE modelo {m} | persistência {p} | sazonal {s}")
    return grid, evals


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-age-hours", type=float, default=12)
    ap.add_argument("--delay", type=float, default=1.5)
    args = ap.parse_args(argv)
    now = datetime.now(UTC)
    client = PoliteClient(delay=args.delay)

    try:
        cities = ibge.fetch_municipios(client)
        save_json(DATA / "municipios.json", cities)
    except (requests.RequestException, ValueError, KeyError) as exc:
        print(f"IBGE indisponível ({exc}); usando a lista salva.", file=sys.stderr)
        cities = load_json(DATA / "municipios.json", [])
    if not cities:
        print("sem lista de municípios", file=sys.stderr)
        return 1
    names = {c["geocode"]: c["name"] for c in cities}

    malha = OUT / "municipios.geojson"
    if not malha.exists():
        save_json(malha, ibge.fetch_malha(client, names))

    all_series = {d: refresh_series(client, cities, d, args.max_age_hours, now) for d in DISEASES}
    dengue = all_series["dengue"]
    if not dengue:
        print("sem dados de dengue; nada publicado", file=sys.stderr)
        return 1

    grid, evals = run_model(dengue)
    forecasts = forecast_all(grid, evals)

    out_cities = []
    for c in cities:
        code = c["geocode"]
        entry = {"geocode": code, "name": c["name"], "pop": None}
        for d, series in all_series.items():
            if code in series:
                entry["pop"] = series[code]["pop"]
                entry[d] = city_summary(series[code], now)
        if "dengue" in entry:
            entry["dengue"]["forecast"] = forecasts.get(code, [])
        out_cities.append(entry)

    fetched = [s["fetched_at"] for ser in all_series.values() for s in ser.values()]
    latest = max(c["dengue"]["week_start"] for c in out_cities if "dengue" in c)
    payload = {
        "generated_at": now.isoformat(timespec="seconds"),
        "data_fetched_at": min(fetched),
        "latest_week_start": latest,
        "latest_se": max(c["dengue"]["se"] for c in out_cities if "dengue" in c),
        "n_cities": len(out_cities),
        "n_cities_dengue": sum("dengue" in c for c in out_cities),
        "model": {
            "name": "HistGradientBoostingRegressor (scikit-learn), um modelo com o horizonte como atributo",
            "test_years": [2023, 2024, 2025],
            "horizons": {str(h): evals[h] for h in HORIZONS},
        },
        "cities": out_cities,
    }
    save_json(OUT / "dengue.json", payload)
    print(f"ok: {payload['n_cities_dengue']}/{payload['n_cities']} cidades, semana {latest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
