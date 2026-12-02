"""Resolución de parámetros de inventario (Fase 4)."""

from __future__ import annotations

import pandas as pd

from config import settings

COLUMNAS_OPCIONALES = (
    "lead_time_dias",
    "caducidad_dias",
    "lote_minimo",
    "proveedor",
    "fecha_lote",
)


def resolver_parametros(
    ingredientes: pd.DataFrame, inventario: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Devuelve un DataFrame con un registro por ``ing_id`` y los parámetros efectivos."""
    base = ingredientes[["ing_id"]].drop_duplicates().reset_index(drop=True)
    for columna in COLUMNAS_OPCIONALES:
        if columna not in base.columns:
            base[columna] = float("nan")

    for tabla in (ingredientes, inventario):
        if tabla is None:
            continue
        presentes = [c for c in COLUMNAS_OPCIONALES if c in tabla.columns]
        if not presentes:
            continue
        valores = tabla[["ing_id", *presentes]].drop_duplicates("ing_id", keep="first")
        base = base.merge(valores, on="ing_id", how="left", suffixes=("", "_lote"))
        for columna in presentes:
            sufija = f"{columna}_lote"
            if sufija in base.columns:
                base[columna] = base[columna].combine_first(base[sufija])
                base = base.drop(columns=sufija)

    for ing_id, parametros in settings.PARAMETROS_POR_INGREDIENTE.items():
        mascara = base["ing_id"] == ing_id
        for columna, valor in parametros.items():
            if columna in COLUMNAS_OPCIONALES:
                base.loc[mascara, columna] = valor

    numericos = {
        "lead_time_dias": settings.LEAD_TIME_DIAS_DEFAULT,
        "caducidad_dias": settings.CADUCIDAD_DIAS_DEFAULT,
        "lote_minimo": settings.LOTE_MINIMO_DEFAULT,
    }
    for columna, por_defecto in numericos.items():
        base[columna] = pd.to_numeric(base[columna], errors="coerce").fillna(
            por_defecto
        )
        base[columna] = base[columna].clip(lower=0)
    # Un lote mínimo de 0 no tiene sentido operativo.
    base.loc[base["lote_minimo"] <= 0, "lote_minimo"] = settings.LOTE_MINIMO_DEFAULT

    proveedor = base["proveedor"].astype(object)
    base["proveedor"] = proveedor.where(
        proveedor.notna(), settings.PROVEEDOR_DEFAULT
    ).astype(str).str.strip()
    base.loc[base["proveedor"] == "", "proveedor"] = settings.PROVEEDOR_DEFAULT
    base["fecha_lote"] = pd.to_datetime(base.get("fecha_lote"), errors="coerce")

    return base[["ing_id", *COLUMNAS_OPCIONALES]]
