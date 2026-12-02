"""Stock de seguridad, punto de reorden, caducidad y alertas (Fase 4)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from config import settings
from src.inventario_alertas.consumo import resumen_consumo, serie_consumo_diario
from src.inventario_alertas.parametros import resolver_parametros
from src.recetas_merma.conversion import convertir_stock
from src.utilidades.io import guardar_csv

ORDEN_NIVELES = {"NORMAL": 0, "REORDENAR": 1, "CRITICO": 2}


def _fecha_referencia(ordenes: pd.DataFrame, fecha_referencia: object) -> pd.Timestamp:
    if fecha_referencia is not None:
        return pd.Timestamp(fecha_referencia).normalize()
    if "fecha" in ordenes.columns:
        fechas = pd.to_datetime(ordenes["fecha"], errors="coerce").dropna()
        if not fechas.empty:
            return fechas.max().normalize()
    return pd.Timestamp.today().normalize()


def _evaluar_alertas(fila: pd.Series) -> tuple[str, str]:
    avisos: list[str] = []
    nivel = 0

    if fila["consumo_diario"] > 0:
        if fila["stock_base"] <= fila["stock_seguridad"]:
            avisos.append("CRITICO")
            nivel = ORDEN_NIVELES["CRITICO"]
        elif fila["stock_base"] <= fila["punto_reorden"]:
            avisos.append("REORDENAR")
            nivel = ORDEN_NIVELES["REORDENAR"]

    vence_en = fila["dias_para_vencer"]
    if pd.notna(vence_en):
        if vence_en < 0:
            avisos.append("VENCIDO")
            nivel = max(nivel, ORDEN_NIVELES["CRITICO"])
        elif vence_en <= settings.ALERTA_CADUCIDAD_DIAS:
            avisos.append("POR_VENCER")
            nivel = max(nivel, ORDEN_NIVELES["REORDENAR"])

        cobertura = fila["dias_cobertura"]
        if pd.notna(cobertura) and cobertura > vence_en:
            avisos.append("RIESGO_DESPERDICIO")
            nivel = max(nivel, ORDEN_NIVELES["REORDENAR"])

    texto = ";".join(avisos) if avisos else "OK"
    nombre = next(clave for clave, valor in ORDEN_NIVELES.items() if valor == nivel)
    return texto, nombre


def calcular_alertas(
    ordenes: pd.DataFrame,
    recetas: pd.DataFrame,
    ingredientes: pd.DataFrame,
    inventario: pd.DataFrame,
    fecha_referencia: object = None,
) -> pd.DataFrame:
    """Calcula parámetros, cobertura y alertas para todos los ingredientes."""
    referencia = _fecha_referencia(ordenes, fecha_referencia)
    diario = serie_consumo_diario(ordenes, recetas, ingredientes)
    resumen = resumen_consumo(diario, ingredientes)
    parametros = resolver_parametros(ingredientes, inventario)
    stock = convertir_stock(inventario, ingredientes)

    datos = parametros.merge(
        resumen[
            [
                "ing_id",
                "unidad",
                "consumo_diario",
                "desviacion_diaria",
                "max_diario",
                "dias_historial",
            ]
        ],
        on="ing_id",
        how="left",
    )
    datos = datos.merge(
        stock[["ing_id", "stock_base", "quantity", "ing_weight"]].rename(
            columns={"quantity": "stock_paquetes"}
        ),
        on="ing_id",
        how="left",
    )
    datos = datos.merge(
        ingredientes[["ing_id", "ing_name"]].drop_duplicates("ing_id"),
        on="ing_id",
        how="left",
    )
    datos["stock_base"] = datos["stock_base"].fillna(0.0)
    datos["stock_paquetes"] = datos["stock_paquetes"].fillna(0.0)
    datos["ing_weight"] = datos["ing_weight"].fillna(1.0)
    for columna in ("consumo_diario", "desviacion_diaria", "max_diario"):
        datos[columna] = datos[columna].fillna(0.0)

    datos["stock_seguridad"] = (
        settings.NIVEL_SERVICIO_Z
        * datos["desviacion_diaria"]
        * np.sqrt(datos["lead_time_dias"])
    ).round(2)
    datos["punto_reorden"] = (
        datos["consumo_diario"] * datos["lead_time_dias"] + datos["stock_seguridad"]
    ).round(2)
    datos["dias_cobertura"] = (
        datos["stock_base"] / datos["consumo_diario"].replace(0, np.nan)
    ).round(2)
    datos["dias_para_reorden"] = (
        (datos["stock_base"] - datos["punto_reorden"])
        / datos["consumo_diario"].replace(0, np.nan)
    ).clip(lower=0.0).round(2)
    dias_hasta_pedido = np.floor(
        datos["dias_para_reorden"].fillna(0.0)
    ).astype(int)
    datos["fecha_pedido_sugerida"] = (
        referencia + pd.to_timedelta(dias_hasta_pedido, unit="D")
    ).dt.date
    datos.loc[datos["consumo_diario"] <= 0, "fecha_pedido_sugerida"] = None
    datos["fecha_caducidad"] = datos["fecha_lote"] + pd.to_timedelta(
        datos["caducidad_dias"].astype(float), unit="D"
    )
    datos["dias_para_vencer"] = (
        datos["fecha_caducidad"] - referencia
    ).dt.days.astype("Float64")
    datos["fecha_referencia"] = referencia.date()

    evaluados = datos.apply(_evaluar_alertas, axis=1, result_type="expand")
    datos["alertas"] = evaluados[0]
    datos["nivel"] = evaluados[1]

    columnas = [
        "ing_id",
        "ing_name",
        "unidad",
        "stock_paquetes",
        "ing_weight",
        "stock_base",
        "consumo_diario",
        "desviacion_diaria",
        "max_diario",
        "dias_historial",
        "lead_time_dias",
        "caducidad_dias",
        "lote_minimo",
        "proveedor",
        "fecha_lote",
        "fecha_caducidad",
        "dias_para_vencer",
        "dias_cobertura",
        "dias_para_reorden",
        "fecha_pedido_sugerida",
        "stock_seguridad",
        "punto_reorden",
        "fecha_referencia",
        "nivel",
        "alertas",
    ]
    return datos[columnas].sort_values("ing_id").reset_index(drop=True)


def guardar_alertas(datos: pd.DataFrame) -> Path:
    """Escribe ``data/outputs/alertas_inventario.csv``."""
    return guardar_csv(datos, "alertas_inventario.csv", settings.OUTPUTS_DIR)
