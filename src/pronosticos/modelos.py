"""Modelo de pronóstico por promedio móvil."""

from __future__ import annotations

import pandas as pd


def promedio_movil(serie: pd.Series, ventana: int = 3) -> float:
    """Promedio de las últimas ``ventana`` observaciones."""
    return float(serie.tail(ventana).mean())
