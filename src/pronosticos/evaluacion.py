"""Evaluación temporal de los modelos de pronóstico."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd


def metricas(reales: list[float], predicciones: list[float]) -> dict[str, float]:
    """MAE y RMSE. Se evita MAPE porque la demanda puede ser cero."""
    reales = np.asarray(reales, dtype=float)
    predicciones = np.asarray(predicciones, dtype=float)
    error = predicciones - reales
    return {
        "mae": float(np.mean(np.abs(error))),
        "rmse": float(np.sqrt(np.mean(error**2))),
    }


def backtesting(
    serie: pd.Series,
    modelo: Callable[..., float],
    puntos: int = 2,
    **parametros: object,
) -> dict[str, float]:
    """Entrena con los días anteriores y evalúa los ``puntos`` finales."""
    if len(serie) < 3:
        return {"mae": float("nan"), "rmse": float("nan")}

    puntos = min(puntos, len(serie) - 1)
    reales: list[float] = []
    predicciones: list[float] = []
    for indice in range(len(serie) - puntos, len(serie)):
        predicciones.append(modelo(serie.iloc[:indice], **parametros))
        reales.append(float(serie.iloc[indice]))
    return metricas(reales, predicciones)


def pronosticar_recursivo(
    serie: pd.Series,
    modelo: Callable[..., float],
    horizonte: int,
    **parametros: object,
) -> list[float]:
    """Pronostica ``horizonte`` días añadiendo cada estimación a la historia."""
    historia = serie.astype(float).copy()
    base = historia.index.max()
    valores: list[float] = []
    for paso in range(1, horizonte + 1):
        fecha = base + pd.Timedelta(days=paso)
        estimado = float(modelo(historia, **parametros))
        valores.append(estimado)
        historia.loc[fecha] = estimado
    return valores


def rmse_por_horizonte(
    serie: pd.Series,
    modelo: Callable[..., float],
    horizonte: int,
    max_origenes: int = 60,
    min_entrenamiento: int = 14,
    **parametros: object,
) -> list[float]:
    """RMSE del pronóstico recursivo para cada paso del horizonte.

    Usa varios orígenes rodantes para medir cómo crece el error al pronosticar
    a 1, 2, ..., ``horizonte`` días. Con historial corto, escala el RMSE de
    backtesting por ``sqrt(paso)``.
    """
    if horizonte <= 0:
        return []

    if len(serie) < min_entrenamiento + horizonte:
        base = backtesting(serie, modelo, puntos=2, **parametros)
        rmse = base["rmse"]
        if not np.isfinite(rmse):
            rmse = float(serie.std(ddof=1)) if len(serie) > 1 else 0.0
        return [float(rmse * np.sqrt(paso)) for paso in range(1, horizonte + 1)]

    primer_origen = max(
        min_entrenamiento,
        len(serie) - horizonte - max_origenes + 1,
    )
    errores: list[list[float]] = [[] for _ in range(horizonte)]
    for origen in range(primer_origen, len(serie) - horizonte + 1):
        entrenamiento = serie.iloc[:origen]
        reales = serie.iloc[origen : origen + horizonte].to_numpy(dtype=float)
        predicciones = pronosticar_recursivo(
            entrenamiento, modelo, horizonte, **parametros
        )
        for paso in range(horizonte):
            errores[paso].append(predicciones[paso] - reales[paso])

    resultados: list[float] = []
    for lista in errores:
        if lista:
            resultados.append(float(np.sqrt(np.mean(np.square(lista)))))
        else:
            resultados.append(float("nan"))
    return resultados
