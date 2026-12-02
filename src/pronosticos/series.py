"""Construcción de series de demanda diaria desde los pedidos normalizados."""

from __future__ import annotations

import pandas as pd


def serie_diaria(ordenes: pd.DataFrame, sku: str | None = None) -> pd.Series:
    """Unidades vendidas por día; rellena con 0 los días sin ventas."""
    datos = ordenes.dropna(subset=["fecha"]).copy()
    datos["fecha"] = pd.to_datetime(datos["fecha"])
    if sku is not None:
        datos = datos[datos["sku"] == sku]

    serie = datos.groupby("fecha")["quantity"].sum().sort_index()
    if serie.empty:
        return serie

    calendario = pd.date_range(serie.index.min(), serie.index.max(), freq="D")
    return serie.reindex(calendario, fill_value=0).rename("demanda")


def series_por_sku(
    ordenes: pd.DataFrame, top: int | None = 5, minimo_dias: int = 3
) -> dict[str, pd.Series]:
    """Series de los SKU con más unidades vendidas y días suficientes."""
    totales = (
        ordenes.dropna(subset=["sku"])
        .groupby("sku")["quantity"]
        .sum()
        .sort_values(ascending=False)
    )
    candidatos = totales if top is None else totales.head(top)
    series: dict[str, pd.Series] = {}
    for sku in candidatos.index:
        serie = serie_diaria(ordenes, sku=sku)
        if len(serie) >= minimo_dias:
            series[sku] = serie
    return series
