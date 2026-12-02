"""Consumo diario de ingredientes derivado de ventas y recetas (BOM)."""

from __future__ import annotations

import pandas as pd

from src.recetas_merma.merma import aplicar_merma


def serie_consumo_diario(
    ordenes: pd.DataFrame,
    recetas: pd.DataFrame,
    ingredientes: pd.DataFrame,
) -> pd.DataFrame:
    """Consumo ajustado por merma por día e ingrediente."""
    columnas = ["fecha", "ing_id", "ing_name", "unidad", "consumo_ajustado"]
    if ordenes.empty or recetas.empty:
        return pd.DataFrame(columns=columnas)

    ventas = ordenes.dropna(subset=["fecha"]).copy()
    ventas["fecha"] = pd.to_datetime(ventas["fecha"], errors="coerce")
    ventas = ventas.dropna(subset=["fecha"])
    if ventas.empty:
        return pd.DataFrame(columns=columnas)

    detalle = recetas.rename(columns={"quantity": "cantidad_receta"})
    consumo = ventas[["fecha", "sku", "quantity"]].merge(
        detalle[["sku", "ing_id", "cantidad_receta"]], on="sku", how="inner"
    )
    if consumo.empty:
        return pd.DataFrame(columns=columnas)

    consumo = consumo.merge(
        ingredientes[["ing_id", "ing_name", "ing_meas"]], on="ing_id", how="left"
    )
    consumo["consumo"] = consumo["quantity"] * consumo["cantidad_receta"]
    consumo = aplicar_merma(consumo).rename(columns={"ing_meas": "unidad"})

    return (
        consumo.groupby(["fecha", "ing_id", "ing_name", "unidad"], as_index=False)[
            "consumo_ajustado"
        ]
        .sum()
        .sort_values(["fecha", "ing_id"])
        .reset_index(drop=True)[columnas]
    )


def resumen_consumo(
    diario: pd.DataFrame,
    ingredientes: pd.DataFrame,
    fechas: pd.DatetimeIndex | None = None,
) -> pd.DataFrame:
    """Promedio y desviación diaria por ingrediente, con días sin ventas a cero."""
    base = ingredientes[["ing_id", "ing_name", "ing_meas"]].rename(
        columns={"ing_meas": "unidad"}
    )
    base = base.drop_duplicates("ing_id").reset_index(drop=True)

    if fechas is None or len(fechas) == 0:
        if diario.empty:
            fechas = pd.DatetimeIndex([])
        else:
            fechas = pd.date_range(diario["fecha"].min(), diario["fecha"].max(), freq="D")

    if diario.empty or len(fechas) == 0:
        return base.assign(
            consumo_diario=0.0,
            desviacion_diaria=0.0,
            max_diario=0.0,
            dias_historial=0,
        )

    tabla = diario.pivot_table(
        index="ing_id", columns="fecha", values="consumo_ajustado", aggfunc="sum"
    )
    tabla = tabla.reindex(columns=fechas, fill_value=0).fillna(0)
    resumen = base.set_index("ing_id")
    resumen["consumo_diario"] = tabla.mean(axis=1).reindex(resumen.index).fillna(0.0)
    resumen["desviacion_diaria"] = (
        tabla.std(axis=1, ddof=0).reindex(resumen.index).fillna(0.0)
    )
    resumen["max_diario"] = tabla.max(axis=1).reindex(resumen.index).fillna(0.0)
    resumen["dias_historial"] = len(fechas)
    return resumen.reset_index()
