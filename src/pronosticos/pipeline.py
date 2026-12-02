"""Generación de pronósticos por promedio móvil."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from config import settings
from src.pronosticos.modelos import promedio_movil
from src.pronosticos.series import serie_diaria, series_por_sku
from src.utilidades.io import guardar_csv

VENTANA_PROMEDIO_MOVIL = 3


def _pronosticar(serie: pd.Series, horizonte: int) -> list[dict]:
    historia = serie.astype(float).copy()
    base = historia.index.max()
    filas: list[dict] = []
    for paso in range(1, horizonte + 1):
        fecha = base + pd.Timedelta(days=paso)
        estimado = promedio_movil(historia, ventana=VENTANA_PROMEDIO_MOVIL)
        filas.append(
            {
                "fecha": fecha.date(),
                "paso": paso,
                "demanda_estimada": round(estimado, 2),
            }
        )
        historia.loc[fecha] = estimado
    return filas


def generar_pronosticos(
    ordenes: pd.DataFrame,
    horizonte: int = 1,
    top_skus: int | None = 5,
) -> pd.DataFrame:
    """Devuelve el pronóstico por promedio móvil para cada serie."""
    series = {"TOTAL": serie_diaria(ordenes)}
    nombres = {"TOTAL": "Todos los productos"}
    for sku, serie in series_por_sku(ordenes, top=top_skus).items():
        series[sku] = serie
        nombres[sku] = str(
            ordenes.loc[ordenes["sku"] == sku, "producto"].iloc[0]
        )

    pronostico: list[dict] = []
    for clave, serie in series.items():
        for fila in _pronosticar(serie, horizonte):
            pronostico.append(
                {
                    "fecha": fila["fecha"],
                    "serie": clave,
                    "producto": nombres[clave],
                    "modelo": "promedio_movil",
                    "paso": fila["paso"],
                    "demanda_estimada": fila["demanda_estimada"],
                    "dias_historial": len(serie),
                }
            )
    return pd.DataFrame(pronostico)


def guardar_pronosticos(pronostico: pd.DataFrame) -> Path:
    """Escribe ``data/outputs/pronostico.csv``."""
    return guardar_csv(pronostico, "pronostico.csv", settings.OUTPUTS_DIR)
