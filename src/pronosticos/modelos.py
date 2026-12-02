"""Modelo de pronóstico por promedio móvil."""

import pandas as pd


def promedio_movil(serie, ventana=3):
    """Promedio de las últimas ``ventana`` observaciones."""
    return float(serie.tail(ventana).mean())
