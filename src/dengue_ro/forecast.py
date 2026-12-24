"""Previsão de 1 a 4 semanas à frente com gradient boosting, avaliada contra duas bases.

Um único modelo recebe o horizonte `h` como atributo (treinado com as linhas dos quatro
horizontes juntas), o que mantém as previsões de semanas vizinhas coerentes entre si.

Avaliação: para cada temporada de teste Y, treina com alvos anteriores a 1º de janeiro de Y e
mede o erro nos alvos de Y (janela expansiva, sem olhar o futuro). Bases:
  - persistência: a incidência da última semana observada;
  - sazonal ingênua: a incidência da mesma semana um ano antes (alvo - 52 semanas).
"""

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from .features import HORIZONS, build_dataset, features_at

TEST_YEARS = (2023, 2024, 2025)


def make_model() -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(
        max_iter=200,
        learning_rate=0.05,
        max_depth=4,
        min_samples_leaf=40,
        l2_regularization=1.0,
        random_state=0,
    )


def mae(pred: np.ndarray, true: np.ndarray) -> float:
    return float(np.mean(np.abs(pred - true)))


def evaluate(datasets: dict[int, dict], pop: np.ndarray, test_years=TEST_YEARS) -> dict[int, dict]:
    """Erro absoluto médio (MAE) do modelo e das bases por horizonte e temporada de teste.

    Os erros em `inc` são casos por 100 mil por semana; em `cases`, casos por semana por
    cidade. Retorna também o intervalo 10%-90% dos resíduos fora da amostra (em log1p).
    """
    out = {h: {"seasons": {}, "pooled": None, "residual_q": None} for h in datasets}
    acc = {
        h: {k: [] for k in ("true", "model", "persistence", "seasonal", "pop", "res")}
        for h in datasets
    }
    for year in test_years:
        X = np.vstack([ds["X"][ds["target_year"] < year] for ds in datasets.values()])
        y = np.concatenate([ds["y"][ds["target_year"] < year] for ds in datasets.values()])
        if len(y) < 200:
            continue
        model = make_model().fit(X, y)
        for h, ds in datasets.items():
            test = (ds["target_year"] == year) & ~np.isnan(ds["seasonal"])
            if test.sum() == 0:
                continue
            pred_log = model.predict(ds["X"][test])
            pred = np.clip(np.expm1(pred_log), 0, None)
            true = ds["y_inc"][test]
            base = {"persistence": ds["persistence"][test], "seasonal": ds["seasonal"][test]}
            p = pop[ds["city"][test]]
            out[h]["seasons"][str(year)] = _scores(true, pred, base, p, int(test.sum()))
            parts = {"true": true, "model": pred, "pop": p, "res": ds["y"][test] - pred_log, **base}
            for k, v in parts.items():
                acc[h][k].append(v)
    for h, a in acc.items():
        if not a["true"]:
            continue
        cat = {k: np.concatenate(v) for k, v in a.items()}
        base = {k: cat[k] for k in ("persistence", "seasonal")}
        out[h]["pooled"] = _scores(cat["true"], cat["model"], base, cat["pop"], len(cat["res"]))
        out[h]["residual_q"] = [float(np.quantile(cat["res"], q)) for q in (0.1, 0.9)]
    return out


def _scores(true, model, base, pop, n) -> dict:
    out = {"n": n}
    for name, pred in (("model", model), *base.items()):
        out[name] = {
            "mae_inc": round(mae(pred, true), 3),
            "mae_cases": round(mae(pred * pop / 1e5, true * pop / 1e5), 3),
        }
    return out


def forecast_all(grid: dict, evals: dict[int, dict], horizons=HORIZONS) -> dict:
    """Ajusta com todos os dados e prevê cada cidade a partir da última semana do grid.

    Devolve {geocode: [{h, inc, low, high, cases}]} com a faixa de 10% a 90% dos resíduos
    fora da amostra do horizonte.
    """
    t = grid["inc"].shape[1] - 1
    datasets = [build_dataset(grid, h) for h in horizons]
    model = make_model().fit(
        np.vstack([d["X"] for d in datasets]), np.concatenate([d["y"] for d in datasets])
    )
    out = {c: [] for c in grid["codes"]}
    for h in horizons:
        q = evals[h]["residual_q"] or [0.0, 0.0]
        for i, code in enumerate(grid["codes"]):
            if np.isnan(grid["inc"][i, t]):
                continue
            x = np.array([features_at(grid, i, t, h)], dtype=float)
            mid = float(model.predict(x)[0])
            vals = [max(0.0, float(np.expm1(mid + d))) for d in (0.0, q[0], q[1])]
            pop = grid["pop"][i]
            out[code].append(
                {
                    "h": h,
                    "inc": round(vals[0], 2),
                    "low": round(min(vals[1], vals[0]), 2),
                    "high": round(max(vals[2], vals[0]), 2),
                    "cases": round(vals[0] * pop / 1e5, 1),
                }
            )
    return out
