"""Generación de pronósticos usando únicamente los pedidos de la cafetería."""

from __future__ import annotations

import pandas as pd

from config import settings
from src.pronosticos.evaluacion import (
    backtesting,
    pronosticar_recursivo,
    rmse_por_horizonte,
)
from src.pronosticos.modelos import (
    promedio_movil,
    regresion_estacional,
    regresion_lineal,
    suavizado_exponencial,
)
from src.pronosticos.series import serie_diaria, series_por_sku
from src.utilidades.io import guardar_csv

MODELOS = {
    "promedio_movil": (promedio_movil, {"ventana": 3}),
    "suavizado_exponencial": (suavizado_exponencial, {"alpha": 0.5}),
    "regresion_lineal": (regresion_lineal, {}),
    "regresion_estacional": (
        regresion_estacional,
        {"ventana": 56, "factor": 0.25},
    ),
}


def _pronosticar(
    serie: pd.Series,
    modelo: object,
    parametros: dict,
    horizonte: int,
) -> list[dict]:
    valores = pronosticar_recursivo(serie, modelo, horizonte, **parametros)
    base = serie.index.max()
    return [
        {
            "fecha": (base + pd.Timedelta(days=paso)).date(),
            "paso": paso,
            "demanda_estimada": round(valor, 2),
        }
        for paso, valor in enumerate(valores, start=1)
    ]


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
        rmse_horizonte = rmse_por_horizonte(
            serie, modelo, horizonte, **parametros
        )
        for fila in _pronosticar(serie, modelo, parametros, horizonte):
            rmse_paso = rmse_horizonte[fila["paso"] - 1]
            if pd.isna(rmse_paso):
                rmse_paso = evaluaciones[mejor]["rmse"]
            margen = settings.Z_PREDICCION * float(rmse_paso)
            pronostico.append(
                {
                    "fecha": fila["fecha"],
                    "serie": clave,
                    "producto": nombres[clave],
                    "modelo": mejor,
                    "paso": fila["paso"],
                    "demanda_estimada": fila["demanda_estimada"],
                    "banda_inferior": round(
                        max(0.0, fila["demanda_estimada"] - margen), 2
                    ),
                    "banda_superior": round(fila["demanda_estimada"] + margen, 2),
                    "rmse_horizonte": round(float(rmse_paso), 2),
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
