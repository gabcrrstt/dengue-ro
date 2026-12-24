from dengue_ro.metrics import incidence, level_name, trend


def test_incidence_per_100k():
    assert incidence(50, 100_000) == 50
    assert round(incidence(5, 461748), 2) == 1.08  # confere com p_inc100k do InfoDengue


def test_incidence_missing_inputs():
    assert incidence(None, 1000) is None
    assert incidence(3, 0) is None


def test_level_names():
    assert [level_name(i) for i in (1, 2, 3, 4)] == ["verde", "amarelo", "laranja", "vermelho"]
    assert level_name(None) is None


def test_trend_up_down_flat():
    assert trend([10, 10, 10, 30, 30, 30]) == "subindo"
    assert trend([30, 30, 30, 10, 10, 10]) == "caindo"
    assert trend([20, 21, 19, 20, 22, 20]) == "estavel"


def test_trend_ignores_tiny_absolute_changes():
    assert trend([1, 1, 1, 2, 2, 2]) == "estavel"  # dobrou, mas é 1 caso por semana


def test_trend_needs_enough_data():
    assert trend([1, 2, 3]) is None
    assert trend([1, 2, None, 4, 5, 6]) is None
