"""Pruebas de la orden de compra sugerida y su integración en reportes."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from config import settings
from src.generador_reportes import generar_reportes
from src.generador_reportes.orden_compra import (
    calcular_orden_compra,
    guardar_calendario_compras,
    guardar_orden_compra,
)


def _alerta(stock_base=20.0, consumo_diario=10.0, lead_time_dias=3, lote_minimo=1):
    return pd.DataFrame(
        {
            "ing_id": ["ING1"],
            "ing_name": ["Café"],
            "unidad": ["grams"],
            "proveedor": ["Proveedor A"],
            "stock_base": [stock_base],
            "ing_weight": [100.0],
            "consumo_diario": [consumo_diario],
            "dias_cobertura": [stock_base / consumo_diario if consumo_diario else None],
            "dias_para_reorden": [0.0],
            "stock_seguridad": [0.0],
            "lead_time_dias": [lead_time_dias],
            "lote_minimo": [lote_minimo],
            "fecha_referencia": [pd.Timestamp("2024-01-10").date()],
            "fecha_pedido_sugerida": [pd.Timestamp("2024-01-10").date()],
            "nivel": ["NORMAL"],
            "alertas": ["OK"],
        }
    )


class TestOrdenCompra(unittest.TestCase):
    def test_redondeo_al_lote_minimo(self):
        with patch.object(settings, "PERIODO_REVISION_DIAS", 7), patch.object(
            settings, "STOCK_EN_PAQUETES", True
        ):
            orden = calcular_orden_compra(
                pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(),
                alertas=_alerta(lote_minimo=2),
            )
        fila = orden.iloc[0]
        self.assertEqual(fila["objetivo"], 100.0)
        self.assertEqual(fila["necesidad"], 80.0)
        self.assertEqual(fila["pedido_paquetes"], 2)
        self.assertEqual(fila["periodo_cobertura_dias"], 10)
        self.assertEqual(fila["dias_lead_time"], 3)
        self.assertEqual(fila["dias_revision"], 7)
        self.assertEqual(fila["tipo_compra"], "Ciclo de reposición")
        self.assertEqual(str(fila["fecha_fin_cobertura"]), "2024-01-19")
        self.assertTrue(fila["comprar"])

    def test_sin_compra_si_el_stock_cubre(self):
        with patch.object(settings, "PERIODO_REVISION_DIAS", 7), patch.object(
            settings, "STOCK_EN_PAQUETES", True
        ):
            orden = calcular_orden_compra(
                pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(),
                alertas=_alerta(stock_base=200.0),
            )
        self.assertEqual(orden.iloc[0]["pedido_paquetes"], 0)
        self.assertFalse(orden.iloc[0]["comprar"])

    def test_usa_pronostico_por_sku_cuando_hay_historial(self):
        ordenes = pd.DataFrame(
            {
                "fecha": ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"],
                "sku": ["A"] * 4,
                "producto": ["Café"] * 4,
                "quantity": [1] * 4,
            }
        )
        recetas = pd.DataFrame({"sku": ["A"], "ing_id": ["ING1"], "quantity": [10]})
        ingredientes = pd.DataFrame(
            {
                "ing_id": ["ING1"],
                "ing_name": ["Café"],
                "ing_meas": ["grams"],
                "ing_weight": [100.0],
                "ing_price": [12.0],
            }
        )
        with patch.object(settings, "MERMA_DEFAULT", 0.0), patch.object(
            settings, "MERMA_POR_INGREDIENTE", {}
        ), patch.object(settings, "PERIODO_REVISION_DIAS", 7), patch.object(
            settings, "STOCK_EN_PAQUETES", True
        ):
            orden = calcular_orden_compra(
                ordenes, recetas, ingredientes, pd.DataFrame(),
                alertas=_alerta(stock_base=0.0, consumo_diario=1000.0),
            )
        fila = orden.iloc[0]
        self.assertGreater(fila["consumo_proyectado"], 0)
        self.assertLess(fila["objetivo"], 1000)
        self.assertEqual(str(fila["fecha_entrega_estimada"]), "2024-01-13")

    def test_guardar_orden_compra(self):
        with TemporaryDirectory() as temporal:
            with patch.object(settings, "OUTPUTS_DIR", Path(temporal)):
                ruta = guardar_orden_compra(calcular_orden_compra(
                    pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(),
                    alertas=_alerta(),
                ))
            self.assertTrue(ruta.exists())
            self.assertEqual(ruta.name, "orden_compra.csv")

    def test_guardar_calendario_compras(self):
        with TemporaryDirectory() as temporal:
            with patch.object(settings, "OUTPUTS_DIR", Path(temporal)):
                ruta = guardar_calendario_compras(calcular_orden_compra(
                    pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(),
                    alertas=_alerta(),
                ))
            self.assertTrue(ruta.exists())
            self.assertEqual(ruta.name, "calendario_compras.csv")

    def test_generar_reportes_crea_todas_las_salidas(self):
        with TemporaryDirectory() as temporal:
            temporal = Path(temporal)
            with patch.object(settings, "OUTPUTS_DIR", temporal / "outputs"), patch.object(
                settings, "PROCESSED_DIR", temporal / "processed"
            ), patch.object(settings, "REPORTS_DIR", temporal / "reports"):
                rutas = generar_reportes()
                self.assertTrue(
                    (temporal / "outputs" / "alertas_inventario.csv").exists()
                )
                self.assertTrue((temporal / "outputs" / "orden_compra.csv").exists())
                self.assertTrue(
                    (temporal / "outputs" / "calendario_compras.csv").exists()
                )
                self.assertTrue((temporal / "reports" / "orden_compra.png").exists())
                self.assertTrue(
                    (temporal / "reports" / "calendario_compras.png").exists()
                )
        self.assertEqual(len(rutas), 9)


if __name__ == "__main__":
    unittest.main()
