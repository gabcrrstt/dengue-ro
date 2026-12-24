import json
from pathlib import Path

from dengue_ro.ibge import parse_municipios
from dengue_ro.infodengue import COLUMNS, parse_rows

FIX = Path(__file__).parent / "fixtures"


def test_parse_rows_sorted_and_typed():
    raw = json.loads((FIX / "alertcity_pvh.json").read_text())
    out = parse_rows(raw)
    se = [r[0] for r in out["rows"]]
    assert se == sorted(se) and len(se) == len(raw)
    row = dict(zip(COLUMNS, out["rows"][0], strict=True))
    assert isinstance(row["temp"], float)  # a API manda o clima como string
    assert row["date"].count("-") == 2
    assert out["pop"] == int(raw[0]["pop"])


def test_parse_rows_handles_missing_values():
    raw = [
        {
            "SE": 202601,
            "data_iniSE": 1767484800000,
            "casos_est": None,
            "casos": 2,
            "pop": "1000",
            "tempmed": "",
            "umidmed": None,
            "nivel": 1,
            "Rt": None,
        },
    ]
    row = dict(zip(COLUMNS, parse_rows(raw)["rows"][0], strict=True))
    assert row["cases"] is None and row["temp"] is None and row["humidity"] is None
    assert row["cases_notified"] == 2.0 and row["date"] == "2026-01-04"


def test_parse_municipios_keeps_only_rondonia():
    raw = json.loads((FIX / "ibge_municipios.json").read_text())
    out = parse_municipios(raw)
    assert out[0] == {"geocode": 1100015, "name": "Alta Floresta D'Oeste"}
    assert all(str(m["geocode"]).startswith("11") for m in out)
    assert len(out) == len(raw) - 1
