"""Descarga y mapea un dataset público de cafetería a nuestro esquema de ventas."""

from __future__ import annotations

import argparse
import zipfile
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen

import pandas as pd

from config import settings
from src.utilidades.io import cargar_csv, guardar_csv

URL_DATASET = "https://www.kaggle.com/api/v1/datasets/download/ahmedabbas757/coffee-sales"
TIENDA_ID = 5  # Lower Manhattan: una sola cafetería
NOMBRE_SALIDA = "orders_publico.csv"

MAPEO_SKU: dict[int, str] = {
    37: "HDR-ESP",       # Barista Espresso / Espresso shot
    38: "HDR-LAT-MD",    # Latte
    39: "HDR-LAT-LG",    # Latte Rg
    40: "HDR-CAP-MD",    # Cappuccino
    41: "HDR-CAP-LG",    # Cappuccino Lg
    58: "HDR-HCH-MD",    # Hot chocolate / Dark chocolate Rg
    59: "HDR-HCH-LG",    # Hot chocolate / Dark chocolate Lg
    60: "HDR-HCH-MD",    # Hot chocolate / Organic Rg
    61: "HDR-HCH-LG",    # Hot chocolate / Organic Lg
}

COLUMNAS = [
    "row_id",
    "order_id",
    "created_at",
    "item_id",
    "quantity",
    "cust_name",
    "in_or_out",
]


def leer_dataset(ruta_xlsx: Path | None = None) -> pd.DataFrame:
    """Lee el XLSX desde disco o descarga el ZIP público de Kaggle."""
    if ruta_xlsx is not None:
        return pd.read_excel(ruta_xlsx)
    with urlopen(URL_DATASET, timeout=120) as respuesta:
        contenido = respuesta.read()
    with zipfile.ZipFile(BytesIO(contenido)) as archivo:
        nombre = next(n for n in archivo.namelist() if n.lower().endswith(".xlsx"))
        return pd.read_excel(BytesIO(archivo.read(nombre)))


def convertir(publico: pd.DataFrame, items: pd.DataFrame) -> pd.DataFrame:
    """Filtra por tienda/producto y adapta las columnas a ``orders.csv``."""
    sku_a_item = items.set_index("sku")["item_id"].to_dict()
    datos = publico[publico["store_id"] == TIENDA_ID].copy()
    datos = datos[datos["product_id"].isin(MAPEO_SKU)].copy()
    datos["item_id"] = datos["product_id"].map(MAPEO_SKU).map(sku_a_item)
    datos = datos.dropna(subset=["item_id", "transaction_date"])

    fecha = (
        pd.to_datetime(datos["transaction_date"], errors="coerce").dt.strftime("%Y-%m-%d")
        + " "
        + datos["transaction_time"].astype(str)
    )
    ordenes = pd.DataFrame(
        {
            "row_id": range(1, len(datos) + 1),
            "order_id": [f"PUB-{int(valor):06d}" for valor in datos["transaction_id"]],
            "created_at": fecha,
            "item_id": datos["item_id"].to_numpy(),
            "quantity": pd.to_numeric(datos["transaction_qty"], errors="coerce")
            .fillna(0)
            .astype(int)
            .to_numpy(),
            "cust_name": "Anonimo",
            "in_or_out": "desconocido",
        }
    )
    return ordenes[COLUMNAS].reset_index(drop=True)


def generar(ruta_xlsx: Path | None = None, directorio: Path | None = None) -> Path:
    """Escribe ``data/raw/orders_publico.csv`` y devuelve su ruta."""
    directorio = directorio or settings.RAW_DIR
    items = cargar_csv("items.csv", directorio)
    ordenes = convertir(leer_dataset(ruta_xlsx), items)
    return guardar_csv(ordenes, NOMBRE_SALIDA, directorio)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--xlsx",
        type=Path,
        default=None,
        help="Ruta a Coffee Shop Sales.xlsx (si se omitió, se descarga de Kaggle)",
    )
    argumentos = parser.parse_args()
    ruta = generar(argumentos.xlsx)
    ordenes = pd.read_csv(ruta)
    dias = pd.to_datetime(ordenes["created_at"]).dt.date.nunique()
    print(f"Guardado {ruta.name}: {len(ordenes)} filas, {dias} días")
    print("Actívalo con: $env:PEPIADA_ORDERS = 'orders_publico.csv'")


if __name__ == "__main__":
    main()
