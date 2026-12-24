"""Matriz de atributos para prever a incidência semanal `h` semanas à frente.

Todos os atributos usam só informação até a semana de origem `t` (sem vazamento do futuro).
O alvo é log1p(incidência por 100 mil) na semana t+h. O mesmo modelo serve a todas as cidades.
"""

from datetime import date, timedelta

import numpy as np

HORIZONS = (1, 2, 3, 4)
LAGS = (0, 1, 2, 3, 4, 5)
YEAR = 52  # semanas; referência sazonal


def week_index(iso_date: str) -> int:
    """Número da semana desde a época (segundas-feiras caem em índices consecutivos)."""
    return (date.fromisoformat(iso_date).toordinal() - 1) // 7


def build_grid(series: dict[int, dict]) -> dict:
    """Alinha todas as cidades numa grade semanal comum (NaN onde não há dado).

    `series` é {geocode: {"pop", "rows"}} (linhas no formato de infodengue.COLUMNS).
    """
    first = min(week_index(s["rows"][0][1]) for s in series.values() if s["rows"])
    last = max(week_index(s["rows"][-1][1]) for s in series.values() if s["rows"])
    n = last - first + 1
    codes = sorted(series)
    shape = (len(codes), n)
    grid = {k: np.full(shape, np.nan) for k in ("inc", "temp", "hum", "level", "rt")}
    grid["pop"] = np.array([series[c]["pop"] or np.nan for c in codes], dtype=float)
    grid["codes"] = codes
    grid["first"] = first
    grid["dates"] = [date.fromordinal((first + i) * 7 + 1) for i in range(n)]
    for i, c in enumerate(codes):
        pop = series[c]["pop"]
        for se, d, cases, _notif, temp, hum, level, rt in series[c]["rows"]:
            j = week_index(d) - first
            if cases is not None and pop:
                grid["inc"][i, j] = cases / pop * 100_000
            grid["temp"][i, j] = np.nan if temp is None else temp
            grid["hum"][i, j] = np.nan if hum is None else hum
            grid["level"][i, j] = np.nan if level is None else level
            grid["rt"][i, j] = np.nan if rt is None else rt
    return grid


def _mean(a: np.ndarray, t: int, n: int) -> float:
    w = a[max(0, t - n + 1) : t + 1]
    return np.nan if np.isnan(w).all() else float(np.nanmean(w))


def features_at(grid: dict, i: int, t: int, h: int) -> list[float]:
    """Vetor de atributos da cidade `i` com origem na semana `t` e horizonte `h`."""
    inc = grid["inc"][i]
    log = np.log1p(inc)
    row = [log[t - k] if t - k >= 0 else np.nan for k in LAGS]
    row.append(np.log1p(_mean(inc, t, 8)))
    row.append(np.log1p(_mean(inc, t, 12)))
    # mesma época do ano anterior (alvo - 52 semanas), suavizada em ±2 semanas
    s = t + h - YEAR
    if s - 2 >= 0:
        ref = inc[s - 2 : s + 3]
        row.append(np.log1p(np.nanmean(ref)) if not np.isnan(ref).all() else np.nan)
    else:
        row.append(np.nan)
    # clima já observado (o futuro não é conhecido): temperatura e umidade médias
    row += [grid["temp"][i, t], _mean(grid["temp"][i], t, 4)]
    row += [grid["hum"][i, t], _mean(grid["hum"][i], t, 4)]
    row += [grid["level"][i, t], float(np.clip(grid["rt"][i, t], 0, 5))]
    doy = (grid["dates"][t] + timedelta(weeks=h)).timetuple().tm_yday
    ang = 2 * np.pi * doy / 365.25
    row += [np.sin(ang), np.cos(ang), np.log(grid["pop"][i]), h]
    return row


def build_dataset(grid: dict, h: int) -> dict:
    """Linhas (cidade, origem t) com alvo em t+h e as referências de base para comparação.

    Devolve X, y (log1p da incidência-alvo), y_inc, persistence, seasonal (incidências),
    city (índice), target_year e t (origem). Origens sem incidência em `t` ou sem alvo são omitidas.
    """
    inc = grid["inc"]
    n_cities, n = inc.shape
    X, y, pers, seas, city, tyear, t_idx = [], [], [], [], [], [], []
    for i in range(n_cities):
        for t in range(n - h):
            if np.isnan(inc[i, t]) or np.isnan(inc[i, t + h]):
                continue
            X.append(features_at(grid, i, t, h))
            y.append(np.log1p(inc[i, t + h]))
            pers.append(inc[i, t])
            seas.append(inc[i, t + h - YEAR] if t + h - YEAR >= 0 else np.nan)
            city.append(i)
            tyear.append(grid["dates"][t + h].year)
            t_idx.append(t)
    y = np.array(y)
    return {
        "X": np.array(X, dtype=float),
        "y": y,
        "y_inc": np.expm1(y),
        "persistence": np.array(pers),
        "seasonal": np.array(seas),
        "city": np.array(city),
        "target_year": np.array(tyear),
        "t": np.array(t_idx),
    }
