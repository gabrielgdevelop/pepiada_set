"""Pruebas de parámetros, consumo diario, stock de seguridad y alertas."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from config import settings
from src.inventario_alertas import (
    calcular_alertas,
    guardar_alertas,
    resolver_parametros,
    serie_consumo_diario,
)


def _escenario():
    ordenes = pd.DataFrame(
        {
            "fecha": ["2024-01-01", "2024-01-02", "2024-01-03"] * 2,
            "sku": ["A"] * 6,
            "producto": ["Café"] * 6,
            "quantity": [2] * 6,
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
    inventario = pd.DataFrame({"ing_id": ["ING1"], "quantity": [1.0]})
    return ordenes, recetas, ingredientes, inventario


class TestParametros(unittest.TestCase):
    def test_defaults_columnas_opcionales_y_override(self):
        ingredientes = pd.DataFrame(
            {
                "ing_id": ["ING1", "ING2"],
                "lead_time_dias": [5, None],
                "proveedor": ["Proveedor A", None],
            }
        )
        inventario = pd.DataFrame(
            {"ing_id": ["ING1"], "fecha_lote": ["2024-01-10"], "lote_minimo": [2]}
        )
        with patch.object(settings, "LEAD_TIME_DIAS_DEFAULT", 3), patch.object(
            settings, "CADUCIDAD_DIAS_DEFAULT", 30
        ), patch.object(settings, "LOTE_MINIMO_DEFAULT", 1), patch.object(
            settings, "PROVEEDOR_DEFAULT", "Sin proveedor"
        ), patch.object(
            settings, "PARAMETROS_POR_INGREDIENTE", {"ING2": {"lead_time_dias": 9}}
        ):
            parametros = resolver_parametros(ingredientes, inventario).set_index(
                "ing_id"
            )

        self.assertEqual(parametros.loc["ING1", "lead_time_dias"], 5)
        self.assertEqual(parametros.loc["ING1", "lote_minimo"], 2)
        self.assertEqual(parametros.loc["ING1", "proveedor"], "Proveedor A")
        self.assertEqual(
            parametros.loc["ING1", "fecha_lote"], pd.Timestamp("2024-01-10")
        )
        self.assertEqual(parametros.loc["ING2", "lead_time_dias"], 9)
        self.assertEqual(parametros.loc["ING2", "caducidad_dias"], 30)
        self.assertEqual(parametros.loc["ING2", "proveedor"], "Sin proveedor")


class TestConsumoDiario(unittest.TestCase):
    def test_consumo_con_merma_y_dias_rellenados(self):
        ordenes, recetas, ingredientes, _ = _escenario()
        with patch.object(settings, "MERMA_DEFAULT", 0.05), patch.object(
            settings, "MERMA_POR_INGREDIENTE", {}
        ):
            diario = serie_consumo_diario(ordenes, recetas, ingredientes)

        self.assertEqual(len(diario), 3)  # tres días, sin huecos
        self.assertEqual(diario["consumo_ajustado"].sum(), 21.0 * 6)


class TestAlertas(unittest.TestCase):
    def _alertas(self, stock_paquetes, parametros=None, fecha_lote=None):
        ordenes, recetas, ingredientes, inventario = _escenario()
        inventario.loc[0, "quantity"] = stock_paquetes
        if fecha_lote is not None:
            inventario["fecha_lote"] = [fecha_lote]
        with patch.object(settings, "MERMA_DEFAULT", 0.0), patch.object(
            settings, "MERMA_POR_INGREDIENTE", {}
        ), patch.object(settings, "NIVEL_SERVICIO_Z", 0.0), patch.object(
            settings, "PARAMETROS_POR_INGREDIENTE",
            parametros or {"ING1": {"lead_time_dias": 2}},
        ):
            return calcular_alertas(
                ordenes, recetas, ingredientes, inventario, fecha_referencia="2024-01-03"
            ).iloc[0]

    def test_punto_reorden_y_niveles(self):
        self.assertEqual(self._alertas(1.0)["punto_reorden"], 80.0)
        self.assertEqual(self._alertas(0.5)["alertas"], "REORDENAR")
        self.assertEqual(self._alertas(0.0)["alertas"], "CRITICO")
        self.assertEqual(self._alertas(1.0)["alertas"], "OK")

    def test_dias_y_fecha_sugerida_para_reordenar(self):
        fila = self._alertas(2.0)
        self.assertEqual(fila["dias_para_reorden"], 3.0)
        self.assertEqual(str(fila["fecha_pedido_sugerida"]), "2024-01-06")

    def test_caducidad_y_riesgo_desperdicio(self):
        fila = self._alertas(
            10.0,
            parametros={"ING1": {"lead_time_dias": 2, "caducidad_dias": 30}},
            fecha_lote="2023-12-05",  # vence el 2024-01-04 (mañana)
        )
        self.assertEqual(fila["dias_para_vencer"], 1)
        self.assertIn("POR_VENCER", fila["alertas"])
        self.assertIn("RIESGO_DESPERDICIO", fila["alertas"])
        self.assertEqual(fila["nivel"], "REORDENAR")

    def test_guardar_alertas(self):
        ordenes, recetas, ingredientes, inventario = _escenario()
        alertas = calcular_alertas(ordenes, recetas, ingredientes, inventario)
        with TemporaryDirectory() as temporal:
            with patch.object(settings, "OUTPUTS_DIR", Path(temporal)):
                ruta = guardar_alertas(alertas)
            self.assertTrue(ruta.exists())
            self.assertEqual(ruta.name, "alertas_inventario.csv")


if __name__ == "__main__":
    unittest.main()
