"""Modelos simples de pronóstico de demanda."""

from __future__ import annotations

import numpy as np
import pandas as pd


def promedio_movil(serie: pd.Series, ventana: int = 3) -> float:
    """Promedio de las últimas ``ventana`` observaciones."""
    return float(serie.tail(ventana).mean())


def regresion_estacional(
    serie: pd.Series, ventana: int | None = 56, factor: float = 0.25
) -> float:
    """Tendencia lineal con un ajuste semanal suavizado.

    Se ajusta la tendencia, se calculan los residuos y se promedia el residuo
    del día de la semana que toca pronosticar. El efecto se atenúa con
    ``factor`` para no introducir ruido cuando la estacionalidad es débil.
    """
    valores = serie.to_numpy(dtype=float)
    if len(valores) < 2:
        return float(valores[0])

    x = np.arange(len(valores), dtype=float)
    pendiente, intercepto = np.polyfit(x, valores, 1)
    if len(serie) < 14 or not isinstance(serie.index, pd.DatetimeIndex):
        return float(pendiente * len(valores) + intercepto)

    residuos = valores - (pendiente * x + intercepto)

    proxima = serie.index.max() + pd.Timedelta(days=1)
    mascara = serie.index.day_of_week.to_numpy() == proxima.day_of_week
    if ventana is not None:
        mascara = mascara & (x >= len(valores) - ventana)
    efecto = float(residuos[mascara].mean()) * factor if mascara.any() else 0.0

    return float(max(0.0, pendiente * len(valores) + intercepto + efecto))
