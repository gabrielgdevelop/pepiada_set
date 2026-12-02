"""Conversión entre unidades de compra y unidades base."""

from __future__ import annotations

import pandas as pd

from config import settings


def convertir_stock(
    inventario: pd.DataFrame,
    ingredientes: pd.DataFrame,
    en_paquetes: bool | None = None,
) -> pd.DataFrame:
    """Convierte el stock a unidades base (gramos, ml o unidades)."""
    if en_paquetes is None:
        en_paquetes = settings.STOCK_EN_PAQUETES

    datos = inventario.merge(
        ingredientes[["ing_id", "ing_name", "ing_meas", "ing_weight"]],
        on="ing_id",
        how="left",
    )
    factor = datos["ing_weight"].fillna(1) if en_paquetes else 1
    datos["stock_base"] = datos["quantity"] * factor
    datos["unidad"] = datos["ing_meas"].fillna("desconocida")
    return datos[
        ["ing_id", "ing_name", "unidad", "stock_base", "quantity", "ing_weight"]
    ]
