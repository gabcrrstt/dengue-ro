"""Incidência, nível do alerta e tendência a partir da série semanal."""

LEVELS = {1: "verde", 2: "amarelo", 3: "laranja", 4: "vermelho"}


def incidence(cases: float | None, pop: int | None) -> float | None:
    """Casos por 100 mil habitantes."""
    if cases is None or not pop:
        return None
    return cases / pop * 100_000


def level_name(level: int | None) -> str | None:
    return LEVELS.get(level) if level is not None else None


def trend(cases: list[float | None], window: int = 3, ratio: float = 1.25, min_diff: float = 3):
    """Compara a média das últimas `window` semanas com a das `window` anteriores.

    Devolve "subindo", "caindo" ou "estavel"; None se faltar dado. A diferença absoluta
    mínima (`min_diff` casos por semana, em média) evita chamar de "subindo" a passagem de
    1 para 2 casos.
    """
    recent = cases[-window:]
    before = cases[-2 * window : -window]
    if len(before) < window or None in recent or None in before:
        return None
    a = sum(recent) / window
    b = sum(before) / window
    if abs(a - b) < min_diff:
        return "estavel"
    if a > b * ratio:
        return "subindo"
    if a < b / ratio:
        return "caindo"
    return "estavel"
