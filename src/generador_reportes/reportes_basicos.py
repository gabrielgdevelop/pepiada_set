"""Reportes gráficos y salidas automáticas del ciclo de compra.

Etapa 5 del README: reportes automáticos generados en ``reports/`` y CSV en
``data/outputs/``. Incluye alertas de inventario (Fase 4) y la orden de compra
sugerida (Fase 5). El consumo de ingredientes usa la explosión de materiales
(recetas/BOM), etapa 2 del README.
"""

from pathlib import Path

import matplotlib

# Sin backend gráfico: funciona también en servidores/CI.
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from config import settings
from src.generador_reportes.orden_compra import (
    calcular_orden_compra,
    graficar_orden_compra,
    guardar_orden_compra,
)
from src.inventario_alertas import calcular_alertas, guardar_alertas
from src.limpieza_datos import preparar_datos
from src.pronosticos import generar_pronosticos, guardar_pronosticos
from src.pronosticos.series import serie_diaria
from src.recetas_merma import calcular_consumo, convertir_stock, guardar_resultados


def _guardar(fig: plt.Figure, nombre: str) -> Path:
    settings.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ruta = settings.REPORTS_DIR / nombre
    fig.tight_layout()
    fig.savefig(ruta, dpi=settings.DPI, bbox_inches="tight")
    plt.close(fig)
    return ruta


def ventas_por_dia(ordenes: pd.DataFrame) -> Path:
    """Unidades vendidas por fecha."""
    ventas = ordenes.groupby("fecha")["quantity"].sum().sort_index()
    fig, ax = plt.subplots(figsize=settings.FIGURE_SIZE)
    ax.bar([str(f) for f in ventas.index], ventas.values, color="#4C78A8")
    ax.set_title("Unidades vendidas por día")
    ax.set_xlabel("Fecha")
    ax.set_ylabel("Unidades")
    ax.grid(axis="y", alpha=0.3)
    ax.tick_params(axis="x", rotation=45)
    return _guardar(fig, "ventas_por_dia.png")


def ventas_por_categoria(ordenes: pd.DataFrame) -> Path:
    """Unidades vendidas agrupadas por categoría del catálogo."""
    por_categoria = (
        ordenes.groupby("categoria")["quantity"].sum().sort_values(ascending=False)
    )
    fig, ax = plt.subplots(figsize=settings.FIGURE_SIZE)
    ax.bar(por_categoria.index, por_categoria.values, color="#E377C2")
    ax.set_title("Unidades vendidas por categoría")
    ax.set_ylabel("Unidades")
    ax.grid(axis="y", alpha=0.3)
    return _guardar(fig, "ventas_por_categoria.png")


def top_productos(ordenes: pd.DataFrame, limite: int = 10) -> Path:
    """Productos más vendidos por unidades."""
    top = ordenes.groupby("producto")["quantity"].sum().sort_values().tail(limite)
    fig, ax = plt.subplots(figsize=settings.FIGURE_SIZE)
    ax.barh(top.index, top.values, color="#F58518")
    ax.set_title(f"Top {limite} productos más vendidos")
    ax.set_xlabel("Unidades")
    ax.grid(axis="x", alpha=0.3)
    return _guardar(fig, "top_productos.png")


def canal_ventas(ordenes: pd.DataFrame) -> Path:
    """Unidades según canal de consumo (in / out / desconocido)."""
    por_canal = ordenes.groupby("canal")["quantity"].sum().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=settings.FIGURE_SIZE)
    ax.bar(por_canal.index, por_canal.values, color="#654321")
    ax.set_title("Unidades vendidas por canal")
    ax.set_ylabel("Unidades")
    ax.grid(axis="y", alpha=0.3)
    return _guardar(fig, "canal_ventas.png")


def inventario_ingredientes(
    inventario: pd.DataFrame, ingredientes: pd.DataFrame
) -> Path:
    """Stock actual de cada ingrediente."""
    stock = inventario.merge(ingredientes[["ing_id", "ing_name"]], on="ing_id", how="left")
    stock["ing_name"] = stock["ing_name"].fillna(stock["ing_id"])
    stock = stock.sort_values("quantity")

    fig, ax = plt.subplots(figsize=settings.FIGURE_SIZE)
    ax.barh(stock["ing_name"], stock["quantity"], color="#55A868")
    ax.set_title("Stock actual de ingredientes")
    ax.set_xlabel("Unidades de compra")
    ax.grid(axis="x", alpha=0.3)
    return _guardar(fig, "inventario_ingredientes.png")


def consumo_ingredientes(
    ordenes: pd.DataFrame, recetas: pd.DataFrame, ingredientes: pd.DataFrame
) -> Path:
    """Consumo estimado según BOM, con la merma ya aplicada.

    Se separa por unidad de medida (gramos, ml, unidades) para no mezclar
    magnitudes distintas en un mismo gráfico.
    """
    consumo = calcular_consumo(ordenes, recetas, ingredientes)
    unidades = sorted(consumo["unidad"].dropna().unique())
    fig, ejes = plt.subplots(
        1, max(len(unidades), 1), figsize=(6 * max(len(unidades), 1), 6)
    )
    ejes = [ejes] if len(unidades) == 1 else list(ejes)
    for ax, unidad in zip(ejes, unidades):
        datos = consumo[consumo["unidad"] == unidad].sort_values("consumo_ajustado")
        ax.barh(datos["ing_name"], datos["consumo_ajustado"], color="#72B7B2")
        ax.set_title(f"Consumo estimado ({unidad}, con merma)")
        ax.set_xlabel(unidad)
        ax.grid(axis="x", alpha=0.3)
    fig.suptitle("Consumo de ingredientes según recetas y ventas")
    return _guardar(fig, "consumo_ingredientes.png")


def pronostico_demanda(ordenes: pd.DataFrame, pronostico: pd.DataFrame) -> Path:
    """Histórico, pronóstico, banda de error y escenario semanal."""
    historia = serie_diaria(ordenes)
    total = pronostico[pronostico["serie"] == "TOTAL"]

    fig, ax = plt.subplots(figsize=settings.FIGURE_SIZE)
    ax.plot(historia.index, historia.values, marker="o", label="Ventas reales")
    if not total.empty:
        fechas = pd.to_datetime(total["fecha"])
        modelo = total["demanda_estimada"].astype(float)

        rmse = total.iloc[0].get("rmse")
        if pd.isna(rmse):
            rmse = float(total.iloc[0]["mae"]) * 1.25
        banda = 1.96 * float(rmse)
        ax.fill_between(
            fechas,
            (modelo - banda).clip(lower=0),
            modelo + banda,
            color="#D62728",
            alpha=0.12,
            label="Banda de error (95%)",
        )

        ax.plot(
            fechas,
            modelo,
            marker="s",
            linestyle="--",
            color="#D62728",
            label=f"Pronóstico ({total.iloc[0]['modelo']})",
        )

        # Escenario ilustrativo: repite el patrón semanal observado, escalado
        # al nivel medio del pronóstico. No es un modelo validado.
        nivel = float(modelo.mean())
        patron = historia.groupby(historia.index.day_of_week).mean()
        if float(patron.mean()) > 0:
            patron = patron / float(patron.mean()) * nivel
        escenario = [float(patron.get(fecha.day_of_week, nivel)) for fecha in fechas]
        ax.plot(
            fechas,
            escenario,
            linestyle=":",
            marker="o",
            markersize=3,
            color="#E69F00",
            label="Escenario semanal (referencia)",
        )

    dias = len(total)
    if dias:
        ax.set_title(f"Demanda diaria total: histórico y pronóstico a {dias} días")
    else:
        ax.set_title("Demanda diaria total y pronóstico")
    ax.set_xlabel("Fecha")
    ax.set_ylabel("Unidades")
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.autofmt_xdate(rotation=45)
    return _guardar(fig, "pronostico_demanda.png")


def generar_reportes() -> list[Path]:
    """Prepara los datos y genera todas las imágenes en ``reports/``."""
    datos = preparar_datos()
    ordenes = datos["orders_clean.csv"]
    ingredientes = datos["ingredients_clean.csv"]
    recetas = datos["recipe_clean.csv"]
    inventario = datos["inventory_clean.csv"]

    consumo = calcular_consumo(ordenes, recetas, ingredientes)
    stock = convertir_stock(inventario, ingredientes)
    guardar_resultados(consumo, stock)

    pronostico_reporte, detalle_modelos = generar_pronosticos(
        ordenes, horizonte=settings.DIAS_PRONOSTICO_REPORTE
    )
    # El CSV conserva solo el primer paso (una fila por serie); la gráfica usa
    # el horizonte completo para dibujar la línea del pronóstico.
    pronostico = pronostico_reporte[pronostico_reporte["paso"] == 1].copy()
    guardar_pronosticos(pronostico, detalle_modelos)

    alertas = calcular_alertas(ordenes, recetas, ingredientes, inventario)
    guardar_alertas(alertas)
    orden = calcular_orden_compra(
        ordenes, recetas, ingredientes, inventario, alertas=alertas
    )
    guardar_orden_compra(orden)

    return [
        ventas_por_dia(ordenes),
        ventas_por_categoria(ordenes),
        top_productos(ordenes),
        canal_ventas(ordenes),
        inventario_ingredientes(inventario, ingredientes),
        consumo_ingredientes(ordenes, recetas, ingredientes),
        pronostico_demanda(ordenes, pronostico_reporte),
        graficar_orden_compra(orden),
    ]
