"""Generación de pronósticos usando únicamente los pedidos de la cafetería."""

from __future__ import annotations

import pandas as pd

from config import settings
from src.pronosticos.evaluacion import backtesting
from src.pronosticos.modelos import (
    promedio_movil,
    regresion_lineal,
    suavizado_exponencial,
)
from src.pronosticos.series import serie_diaria, series_por_sku
from src.utilidades.io import guardar_csv

MODELOS = {
    "promedio_movil": (promedio_movil, {"ventana": 3}),
    "suavizado_exponencial": (suavizado_exponencial, {"alpha": 0.5}),
    "regresion_lineal": (regresion_lineal, {}),
}


def _pronosticar(
    serie: pd.Series,
    modelo: object,
    parametros: dict,
    horizonte: int,
) -> list[dict]:
    historia = serie.astype(float).copy()
    base = historia.index.max()
    filas: list[dict] = []
    for paso in range(1, horizonte + 1):
        fecha = base + pd.Timedelta(days=paso)
        estimado = modelo(historia, **parametros)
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
    puntos_validacion: int = 2,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devuelve (pronóstico con el mejor modelo por serie, métricas de todos)."""
    series = {"TOTAL": serie_diaria(ordenes)}
    nombres = {"TOTAL": "Todos los productos"}
    for sku, serie in series_por_sku(ordenes, top=top_skus).items():
        series[sku] = serie
        nombres[sku] = str(
            ordenes.loc[ordenes["sku"] == sku, "producto"].iloc[0]
        )

    detalle: list[dict] = []
    pronostico: list[dict] = []
    for clave, serie in series.items():
        evaluaciones: dict[str, dict[str, float]] = {}
        for nombre, (modelo, parametros) in MODELOS.items():
            resultado = backtesting(
                serie, modelo, puntos=puntos_validacion, **parametros
            )
            evaluaciones[nombre] = resultado
            detalle.append(
                {
                    "serie": clave,
                    "producto": nombres[clave],
                    "modelo": nombre,
                    "mae": round(resultado["mae"], 2),
                    "rmse": round(resultado["rmse"], 2),
                    "dias_historial": len(serie),
                }
            )

        mejor = min(
            evaluaciones,
            key=lambda nombre: evaluaciones[nombre]["mae"],
        )
        modelo, parametros = MODELOS[mejor]
        for fila in _pronosticar(serie, modelo, parametros, horizonte):
            pronostico.append(
                {
                    "fecha": fila["fecha"],
                    "serie": clave,
                    "producto": nombres[clave],
                    "modelo": mejor,
                    "paso": fila["paso"],
                    "demanda_estimada": fila["demanda_estimada"],
                    "mae": round(evaluaciones[mejor]["mae"], 2),
                    "rmse": round(evaluaciones[mejor]["rmse"], 2),
                    "dias_historial": len(serie),
                }
            )

    return pd.DataFrame(pronostico), pd.DataFrame(detalle)


def guardar_pronosticos(
    pronostico: pd.DataFrame, detalle: pd.DataFrame
) -> tuple:
    """Escribe los resultados en ``data/outputs``."""
    ruta_pronostico = guardar_csv(pronostico, "pronostico.csv", settings.OUTPUTS_DIR)
    ruta_detalle = guardar_csv(detalle, "metricas_modelos.csv", settings.OUTPUTS_DIR)
    return ruta_pronostico, ruta_detalle
