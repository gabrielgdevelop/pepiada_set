"""Pruebas de series y pronóstico por promedio móvil."""

import unittest

import pandas as pd

from src.pronosticos import generar_pronosticos, promedio_movil, serie_diaria


class TestSeries(unittest.TestCase):
    def test_serie_diaria_rellena_dias_sin_ventas(self):
        ordenes = pd.DataFrame(
            {
                "fecha": ["2024-01-01", "2024-01-03"],
                "sku": ["A", "A"],
                "quantity": [2, 4],
            }
        )
        serie = serie_diaria(ordenes)
        self.assertEqual(len(serie), 3)
        self.assertEqual(list(serie.values), [2, 0, 4])


class TestModelos(unittest.TestCase):
    def test_promedio_movil(self):
        serie = pd.Series([1, 2, 3, 4, 5])
        self.assertEqual(promedio_movil(serie, ventana=3), 4.0)


class TestPipeline(unittest.TestCase):
    def test_genera_pronostico_con_orders_de_cafeteria(self):
        ordenes = pd.DataFrame(
            {
                "fecha": [f"2024-01-0{d}" for d in range(1, 6)] * 2,
                "sku": ["A"] * 5 + ["B"] * 5,
                "producto": ["Café"] * 5 + ["Latte"] * 5,
                "quantity": [1, 2, 3, 4, 5, 2, 3, 4, 5, 6],
            }
        )
        pronostico = generar_pronosticos(ordenes, top_skus=1)

        self.assertIn("TOTAL", pronostico["serie"].values)
        self.assertEqual(set(pronostico["modelo"].unique()), {"promedio_movil"})
        self.assertTrue(
            {
                "fecha",
                "serie",
                "producto",
                "modelo",
                "paso",
                "demanda_estimada",
                "dias_historial",
            }.issubset(pronostico.columns)
        )
        self.assertTrue((pronostico["demanda_estimada"] >= 0).all())

    def test_fechas_del_pronostico_son_consecutivas(self):
        ordenes = pd.DataFrame(
            {
                "fecha": [f"2024-01-0{d}" for d in range(1, 6)],
                "sku": ["A"] * 5,
                "producto": ["Café"] * 5,
                "quantity": [1, 2, 3, 4, 5],
            }
        )
        pronostico = generar_pronosticos(ordenes, horizonte=3, top_skus=1)
        total = pronostico[pronostico["serie"] == "TOTAL"].sort_values("paso")
        fechas = pd.to_datetime(total["fecha"])
        self.assertEqual(fechas.diff().dropna().dt.days.tolist(), [1, 1])


if __name__ == "__main__":
    unittest.main()
