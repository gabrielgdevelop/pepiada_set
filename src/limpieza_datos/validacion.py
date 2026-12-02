"""Validación de integridad sobre las tablas normalizadas."""

import pandas as pd

from config import settings
from src.utilidades.io import guardar_csv


def _registro(dataset, chequeo, problemas, total):
    return {
        "dataset": dataset,
        "chequeo": chequeo,
        "problemas": int(problemas),
        "total": int(total),
        "estado": "OK" if problemas == 0 else "REVISAR",
    }


def validar_conjuntos(conjuntos):
    """Resume los chequeos y guarda ``data/outputs/validacion.csv``."""
    ordenes = conjuntos["orders_clean.csv"]
    items = conjuntos["items_clean.csv"]
    ingredientes = conjuntos["ingredients_clean.csv"]
    recetas = conjuntos["recipe_clean.csv"]
    inventario = conjuntos["inventory_clean.csv"]
    rota = conjuntos["rota_clean.csv"]

    registros = [
        _registro("orders", "fechas inválidas", ordenes["created_at"].isna().sum(), len(ordenes)),
        _registro("orders", "cantidades no positivas", (ordenes["quantity"] <= 0).sum(), len(ordenes)),
        _registro("orders", "item_id sin catálogo", (~ordenes["en_catalogo"]).sum(), len(ordenes)),
        _registro("orders", "canal desconocido", (ordenes["canal"] == "desconocido").sum(), len(ordenes)),
        _registro("orders", "row_id duplicado", ordenes["row_id"].duplicated().sum(), len(ordenes)),
        _registro("items", "item_id duplicado", items["item_id"].duplicated().sum(), len(items)),
        _registro("items", "sku duplicado", items["sku"].duplicated().sum(), len(items)),
        _registro("items", "precio no positivo", (items["item_price"] <= 0).sum(), len(items)),
        _registro("ingredients", "ing_id duplicado", ingredientes["ing_id"].duplicated().sum(), len(ingredientes)),
        _registro(
            "ingredients",
            "unidad no reconocida",
            (~ingredientes["ing_meas"].isin(["grams", "ml", "units"])).sum(),
            len(ingredientes),
        ),
        _registro(
            "ingredients",
            "peso o precio no positivo",
            ((ingredientes["ing_weight"] <= 0) | (ingredientes["ing_price"] <= 0)).sum(),
            len(ingredientes),
        ),
        _registro("recipe", "sku sin producto", (~recetas["sku"].isin(items["sku"])).sum(), len(recetas)),
        _registro("recipe", "ing_id sin ingrediente", (~recetas["ing_id"].isin(ingredientes["ing_id"])).sum(), len(recetas)),
        _registro("recipe", "cantidad no positiva", (recetas["quantity"] <= 0).sum(), len(recetas)),
        _registro("recipe", "duplicados sku+ing", recetas.duplicated(["sku", "ing_id"]).sum(), len(recetas)),
        _registro("inventory", "ing_id sin ingrediente", (~inventario["ing_id"].isin(ingredientes["ing_id"])).sum(), len(inventario)),
        _registro("inventory", "stock negativo", (inventario["quantity"] < 0).sum(), len(inventario)),
        _registro("inventory", "ing_id duplicado", inventario["ing_id"].duplicated().sum(), len(inventario)),
        _registro("rota", "fechas inválidas", rota["date"].isna().sum(), len(rota)),
    ]

    resultado = pd.DataFrame(registros)
    guardar_csv(resultado, "validacion.csv", settings.OUTPUTS_DIR)
    return resultado
