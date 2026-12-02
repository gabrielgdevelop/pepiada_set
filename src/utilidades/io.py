"""Utilidades compartidas de entrada/salida para archivos CSV."""

from pathlib import Path

import pandas as pd

from config import settings


def cargar_csv(nombre, directorio=None):
    """Lee un CSV. Por defecto busca en ``data/raw``."""
    ruta = (directorio or settings.RAW_DIR) / nombre
    if not ruta.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {ruta}")
    return pd.read_csv(ruta)


def guardar_csv(
    datos, nombre, directorio=None
):
    """Escribe un CSV. Por defecto guarda en ``data/processed``."""
    directorio = directorio or settings.PROCESSED_DIR
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / nombre
    datos.to_csv(ruta, index=False)
    return ruta
