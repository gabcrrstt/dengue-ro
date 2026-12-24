from datetime import date, timedelta

import numpy as np

from dengue_ro.features import build_dataset, build_grid, features_at, week_index
from dengue_ro.forecast import evaluate, forecast_all

START = date(2018, 1, 7)  # domingo, como o início de SE do InfoDengue


def make_series(n_weeks=300, pop=100_000, seed=0, cities=(1100015, 1100023)):
    """Séries sintéticas com sazonalidade anual, para testar sem rede."""
    rng = np.random.default_rng(seed)
    out = {}
    for code in cities:
        rows = []
        for k in range(n_weeks):
            d = START + timedelta(weeks=k)
            cases = max(0.0, 40 + 35 * np.sin(2 * np.pi * k / 52) + rng.normal(0, 3))
            rows.append([201800 + k, d.isoformat(), cases, cases, 25.0, 80.0, 1, 1.0])
        out[code] = {"pop": pop, "rows": rows}
    return out


def test_week_index_is_consecutive():
    assert week_index("2026-01-11") - week_index("2026-01-04") == 1


def test_grid_aligns_and_computes_incidence():
    grid = build_grid(make_series(n_weeks=10))
    assert grid["inc"].shape == (2, 10)
    assert np.isclose(grid["inc"][0, 0], grid["inc"][0, 0])  # não é NaN
    first_cases = make_series(n_weeks=10)[1100015]["rows"][0][2]
    assert np.isclose(grid["inc"][0, 0], first_cases / 100_000 * 100_000)


def test_grid_leaves_gaps_as_nan():
    s = make_series(n_weeks=10)
    del s[1100015]["rows"][4]
    grid = build_grid(s)
    assert np.isnan(grid["inc"][0, 4]) and not np.isnan(grid["inc"][1, 4])


def test_target_is_h_weeks_ahead_and_baselines_match():
    grid = build_grid(make_series(n_weeks=120))
    ds = build_dataset(grid, 3)
    r = 70
    i, t = ds["city"][r], ds["t"][r]
    assert np.isclose(ds["y_inc"][r], grid["inc"][i, t + 3])
    assert np.isclose(ds["persistence"][r], grid["inc"][i, t])
    assert np.isclose(ds["seasonal"][r], grid["inc"][i, t + 3 - 52])


def test_features_do_not_see_the_future():
    grid = build_grid(make_series(n_weeks=120))
    before = features_at(grid, 0, 80, 2)
    grid["inc"][0, 81:] = 999.0
    grid["temp"][0, 81:] = -50.0
    after = features_at(grid, 0, 80, 2)
    assert np.allclose(before, after, equal_nan=True)


def test_evaluate_reports_model_and_both_baselines():
    grid = build_grid(make_series(n_weeks=300))
    years = sorted({d.year for d in grid["dates"]})[-2:]
    ds = {h: build_dataset(grid, h) for h in (1, 2)}
    res = evaluate(ds, grid["pop"], test_years=tuple(years))
    pooled = res[1]["pooled"]
    assert set(pooled) == {"n", "model", "persistence", "seasonal"}
    # a série é puramente sazonal: o modelo e a base sazonal devem bater a persistência em h=2
    assert res[2]["pooled"]["model"]["mae_inc"] < res[2]["pooled"]["persistence"]["mae_inc"]
    lo, hi = res[1]["residual_q"]
    assert lo < hi


def test_forecast_shape_and_band_order():
    grid = build_grid(make_series(n_weeks=300))
    years = sorted({d.year for d in grid["dates"]})[-1:]
    ds = {h: build_dataset(grid, h) for h in (1, 2, 3, 4)}
    evals = evaluate(ds, grid["pop"], test_years=tuple(years))
    out = forecast_all(grid, evals)
    for fc in out.values():
        assert [f["h"] for f in fc] == [1, 2, 3, 4]
        assert all(f["low"] <= f["inc"] <= f["high"] and f["inc"] >= 0 for f in fc)
