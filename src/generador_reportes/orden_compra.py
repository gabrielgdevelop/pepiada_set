"""Orden de compra sugerida por ciclo de reposición (Fase 5)."""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from config import settings
from src.inventario_alertas.politicas import calcular_alertas
from src.pronosticos import generar_pronosticos
from src.recetas_merma.merma import aplicar_merma
from src.utilidades.io import guardar_csv

COLUMNAS = [
    "ing_id",
    "ing_name",
    "proveedor",
    "unidad",
    "stock_base",
    "consumo_diario",
    "consumo_proyectado",
    "stock_seguridad",
    "objetivo",
    "necesidad",
    "lote_minimo",
    "pedido_base",
    "pedido_paquetes",
    "ing_price",
    "costo_estimado",
    "fecha_pedido",
    "fecha_entrega_estimada",
    "nivel",
    "alertas",
    "comprar",
]


def proyectar_consumo_ingredientes(
    ordenes: pd.DataFrame,
    recetas: pd.DataFrame,
    ingredientes: pd.DataFrame,
    dias: int,
) -> pd.DataFrame:
    """Consumo proyectado por ingrediente y día del horizonte."""
    columnas = ["ing_id", "dia", "consumo_proyectado"]
    if dias <= 0 or ordenes.empty or recetas.empty:
        return pd.DataFrame(columns=columnas)

    pronostico, _ = generar_pronosticos(ordenes, horizonte=int(dias), top_skus=None)
    por_sku = pronostico[pronostico["serie"] != "TOTAL"].copy()
    if por_sku.empty:
        return pd.DataFrame(columns=columnas)

    por_sku["unidades"] = (
        pd.to_numeric(por_sku["demanda_estimada"], errors="coerce")
        .fillna(0.0)
        .clip(lower=0.0)
    )
    detalle = recetas.rename(columns={"quantity": "cantidad_receta"})
    consumo = por_sku[["serie", "paso", "unidades"]].rename(
        columns={"serie": "sku", "paso": "dia"}
    )
    consumo = consumo.merge(
        detalle[["sku", "ing_id", "cantidad_receta"]], on="sku", how="inner"
    )
    if consumo.empty:
        return pd.DataFrame(columns=columnas)

    consumo = consumo.merge(
        ingredientes[["ing_id", "ing_name", "ing_meas"]], on="ing_id", how="left"
    )
    consumo["consumo"] = consumo["unidades"] * consumo["cantidad_receta"]
    consumo = aplicar_merma(consumo)

    return (
        consumo.groupby(["ing_id", "dia"], as_index=False)["consumo_ajustado"]
        .sum()
        .rename(columns={"consumo_ajustado": "consumo_proyectado"})[columnas]
    )


def calcular_orden_compra(
    ordenes: pd.DataFrame,
    recetas: pd.DataFrame,
    ingredientes: pd.DataFrame,
    inventario: pd.DataFrame,
    alertas: pd.DataFrame | None = None,
    fecha_referencia: object = None,
) -> pd.DataFrame:
    """Devuelve las cantidades sugeridas de compra para cada ingrediente."""
    if alertas is None:
        alertas = calcular_alertas(
            ordenes, recetas, ingredientes, inventario, fecha_referencia
        )
    if alertas.empty:
        return pd.DataFrame(columns=COLUMNAS)

    horizonte_maximo = int(
        (alertas["lead_time_dias"] + settings.PERIODO_REVISION_DIAS).max()
    )
    proyeccion = proyectar_consumo_ingredientes(
        ordenes, recetas, ingredientes, horizonte_maximo
    )
    columnas_precio = ["ing_id", "ing_price"]
    precios = (
        ingredientes[columnas_precio]
        if {"ing_id", "ing_price"}.issubset(ingredientes.columns)
        else pd.DataFrame(columns=columnas_precio)
    ).drop_duplicates("ing_id")
    base = alertas.merge(precios, on="ing_id", how="left")
    base["ing_price"] = pd.to_numeric(base["ing_price"], errors="coerce").fillna(0.0)

    filas: list[dict] = []
    for _, fila in base.iterrows():
        horizonte = int(fila["lead_time_dias"] + settings.PERIODO_REVISION_DIAS)
        disponible = proyeccion[proyeccion["ing_id"] == fila["ing_id"]]
        cubiertos = disponible[disponible["dia"] <= horizonte]
        proyectado = float(cubiertos["consumo_proyectado"].sum())
        dias_faltantes = max(0, horizonte - int(cubiertos["dia"].nunique()))
        proyectado += float(fila["consumo_diario"]) * dias_faltantes

        objetivo = proyectado + float(fila["stock_seguridad"])
        necesidad = max(0.0, objetivo - float(fila["stock_base"]))
        peso_paquete = float(fila["ing_weight"]) or 1.0
        lote_base = (
            float(fila["lote_minimo"]) * peso_paquete
            if settings.STOCK_EN_PAQUETES
            else float(fila["lote_minimo"])
        )
        pedido_base = (
            math.ceil(necesidad / lote_base) * lote_base if lote_base > 0 else necesidad
        )
        paquetes = pedido_base / peso_paquete
        paquetes = (
            int(round(paquetes)) if float(paquetes).is_integer() else round(paquetes, 2)
        )
        fecha_pedido = pd.Timestamp(fila["fecha_referencia"]).normalize()
        fecha_entrega = fecha_pedido + pd.Timedelta(
            days=int(fila["lead_time_dias"])
        )

        filas.append(
            {
                "ing_id": fila["ing_id"],
                "ing_name": fila["ing_name"],
                "proveedor": fila["proveedor"],
                "unidad": fila["unidad"],
                "stock_base": round(float(fila["stock_base"]), 2),
                "consumo_diario": round(float(fila["consumo_diario"]), 2),
                "consumo_proyectado": round(proyectado, 2),
                "stock_seguridad": round(float(fila["stock_seguridad"]), 2),
                "objetivo": round(objetivo, 2),
                "necesidad": round(necesidad, 2),
                "lote_minimo": fila["lote_minimo"],
                "pedido_base": round(pedido_base, 2),
                "pedido_paquetes": paquetes,
                "ing_price": round(float(fila["ing_price"]), 2),
                "costo_estimado": round(paquetes * float(fila["ing_price"]), 2),
                "fecha_pedido": fecha_pedido.date(),
                "fecha_entrega_estimada": fecha_entrega.date(),
                "nivel": fila["nivel"],
                "alertas": fila["alertas"],
                "comprar": paquetes > 0,
            }
        )

    return (
        pd.DataFrame(filas)[COLUMNAS]
        .sort_values(["pedido_paquetes", "ing_id"], ascending=[False, True])
        .reset_index(drop=True)
    )


def guardar_orden_compra(datos: pd.DataFrame) -> Path:
    """Escribe ``data/outputs/orden_compra.csv``."""
    return guardar_csv(datos, "orden_compra.csv", settings.OUTPUTS_DIR)


def graficar_orden_compra(datos: pd.DataFrame) -> Path:
    """Genera ``reports/orden_compra.png`` con los paquetes sugeridos."""
    pedidos = datos[datos["pedido_paquetes"] > 0].sort_values("pedido_paquetes")
    fig, ax = plt.subplots(figsize=settings.FIGURE_SIZE)
    if pedidos.empty:
        ax.text(
            0.5,
            0.5,
            "Sin compras sugeridas con el stock actual",
            ha="center",
            va="center",
        )
        ax.set_xticks([])
        ax.set_yticks([])
    else:
        ax.barh(pedidos["ing_name"], pedidos["pedido_paquetes"], color="#8C564B")
        ax.set_xlabel("Paquetes a pedir")
        ax.set_xlim(0, pedidos["pedido_paquetes"].max() * 1.15)
        for barra, valor in zip(ax.patches, pedidos["pedido_paquetes"]):
            ax.text(valor, barra.get_y() + barra.get_height() / 2, f" {valor}", va="center")
    ax.set_title("Orden de compra sugerida")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    settings.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ruta = settings.REPORTS_DIR / "orden_compra.png"
    fig.savefig(ruta, dpi=settings.DPI, bbox_inches="tight")
    plt.close(fig)
    return ruta
