"""Rutas y parámetros globales del proyecto."""

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"

ORDERS_ARCHIVO = os.getenv("PEPIADA_ORDERS", "orders.csv")
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUTS_DIR = DATA_DIR / "outputs"

REPORTS_DIR = ROOT_DIR / "reports"
NOTEBOOKS_DIR = ROOT_DIR / "notebooks"

FIGURE_SIZE = (12, 6)
DPI = 150

STOCK_EN_PAQUETES = True

MERMA_DEFAULT = 0.05
MERMA_POR_INGREDIENTE: dict[str, float] = {}

LEAD_TIME_DIAS_DEFAULT = 3
CADUCIDAD_DIAS_DEFAULT = 30
LOTE_MINIMO_DEFAULT = 1
PROVEEDOR_DEFAULT = "Sin proveedor"
PERIODO_REVISION_DIAS = 7  # días de cobertura de la orden sugerida
DIAS_PRONOSTICO_REPORTE = 30  # días que se grafican en el pronóstico del reporte
ALERTA_CADUCIDAD_DIAS = 7  # avisar cuando falten menos de estos días
NIVEL_SERVICIO_Z = 1.645  # ~95% de servicio para el stock de seguridad
Z_PREDICCION = 1.96  # banda de predicción ~95% para la demanda diaria
PARAMETROS_POR_INGREDIENTE: dict[str, dict[str, object]] = {}

for _directorio in (PROCESSED_DIR, OUTPUTS_DIR, REPORTS_DIR, NOTEBOOKS_DIR):
    _directorio.mkdir(parents=True, exist_ok=True)
