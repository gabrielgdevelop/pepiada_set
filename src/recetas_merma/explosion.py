"""Explosión de materiales (BOM): de ventas a consumo de materias primas."""

from pathlib import Path

import pandas as pd

from config import settings
from src.recetas_merma.conversion import convertir_stock
from src.recetas_merma.merma import aplicar_merma
from src.utilidades.io import guardar_csv


def calcular_consumo(
    ordenes,
    recetas,
    ingredientes,
):
    """Consumo teórico y ajustado por merma, agrupado por ingrediente."""
    detalle = recetas.rename(columns={"quantity": "cantidad_receta"})
    consumo = ordenes[["sku", "quantity"]].merge(
        detalle[["sku", "ing_id", "cantidad_receta"]], on="sku", how="inner"
    )
    consumo = consumo.merge(
        ingredientes[["ing_id", "ing_name", "ing_meas"]], on="ing_id", how="left"
    )
    consumo["consumo"] = consumo["quantity"] * consumo["cantidad_receta"]
    consumo = aplicar_merma(consumo)
    consumo = consumo.rename(columns={"ing_meas": "unidad"})

    return (
        consumo.groupby(["ing_id", "ing_name", "unidad", "merma"], as_index=False)
        .agg(
            consumo_teorico=("consumo", "sum"),
            consumo_ajustado=("consumo_ajustado", "sum"),
        )
        .sort_values("consumo_ajustado", ascending=False)
        .reset_index(drop=True)
    )


def guardar_resultados(
    consumo, stock
):
    """Escribe los resultados de la etapa en ``data/outputs``."""
    ruta_consumo = guardar_csv(consumo, "consumo_estimado.csv", settings.OUTPUTS_DIR)
    ruta_stock = guardar_csv(stock, "stock_convertido.csv", settings.OUTPUTS_DIR)
    return ruta_consumo, ruta_stock
