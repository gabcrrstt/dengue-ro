"""Municípios de Rondônia (código IBGE iniciado em 11) e malha para o mapa."""

from .http import PoliteClient

MUNICIPIOS_URL = "https://servicodados.ibge.gov.br/api/v1/localidades/estados/11/municipios"
MALHA_URL = "https://servicodados.ibge.gov.br/api/v3/malhas/estados/11"


def parse_municipios(raw: list[dict]) -> list[dict]:
    """Devolve [{geocode, name}] só com códigos de RO, ordenado por código."""
    out = [
        {"geocode": int(m["id"]), "name": m["nome"]} for m in raw if str(m["id"]).startswith("11")
    ]
    return sorted(out, key=lambda m: m["geocode"])


def fetch_municipios(client: PoliteClient) -> list[dict]:
    return parse_municipios(client.get(MUNICIPIOS_URL).json())


def fetch_malha(client: PoliteClient, names: dict[int, str]) -> dict:
    """GeoJSON dos municípios com `geocode` e `name` nas propriedades."""
    params = {
        "intrarregiao": "municipio",
        "formato": "application/vnd.geo+json",
        "qualidade": "minima",
    }
    geo = client.get(MALHA_URL, params=params).json()
    for feat in geo["features"]:
        code = int(feat["properties"]["codarea"])
        feat["properties"] = {"geocode": code, "name": names.get(code, str(code))}
    return geo
