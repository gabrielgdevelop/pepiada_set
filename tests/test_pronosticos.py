"""Pruebas de series y modelos de pronóstico de la cafetería."""

import unittest

import pandas as pd

from src.pronosticos import (
    backtesting,
    generar_pronosticos,
    promedio_movil,
    regresion_estacional,
    regresion_lineal,
    serie_diaria,
    suavizado_exponencial,
)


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

    def test_suavizado_exponencial(self):
        serie = pd.Series([0.0, 10.0])
        self.assertEqual(suavizado_exponencial(serie, alpha=0.5), 5.0)

    def test_regresion_lineal(self):
        serie = pd.Series([1.0, 2.0, 3.0])
        self.assertAlmostEqual(regresion_lineal(serie), 4.0)

    def test_regresion_estacional_usa_el_dia_de_la_semana(self):
        # El lunes tiene un efecto positivo y el domingo uno menor. La serie
        # termina un domingo, así que el pronóstico debe usar el lunes.
        efecto = [20, 0, -30, 0, 0, 0, 10]
        fechas = pd.date_range("2024-01-01", periods=35, freq="D")
        serie = pd.Series(
            [200 + efecto[fecha.day_of_week] for fecha in fechas],
            index=fechas,
        )

        self.assertAlmostEqual(
            regresion_estacional(serie, factor=0.0), 200.0, places=1
        )
        self.assertAlmostEqual(
            regresion_estacional(serie, factor=1.0), 220.0, places=1
        )


class TestEvaluacion(unittest.TestCase):
    def test_backtesting(self):
        serie = pd.Series([1, 2, 3, 4])
        resultado = backtesting(serie, promedio_movil, puntos=1, ventana=1)
        self.assertAlmostEqual(resultado["mae"], 1.0)
        self.assertAlmostEqual(resultado["rmse"], 1.0)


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
        pronostico, detalle = generar_pronosticos(ordenes, top_skus=1)

        self.assertIn("TOTAL", pronostico["serie"].values)
        self.assertTrue({"mae", "rmse"}.issubset(detalle.columns))
        self.assertTrue(
            {"banda_inferior", "banda_superior", "rmse_horizonte"}.issubset(
                pronostico.columns
            )
        )
        self.assertTrue((pronostico["demanda_estimada"] >= 0).all())
        self.assertTrue(
            (
                pronostico["banda_inferior"]
                <= pronostico["demanda_estimada"]
            ).all()
        )
        self.assertTrue(
            (
                pronostico["demanda_estimada"]
                <= pronostico["banda_superior"]
            ).all()
        )
        self.assertTrue((pronostico["banda_inferior"] >= 0).all())

    def test_fechas_del_pronostico_son_consecutivas(self):
        ordenes = pd.DataFrame(
            {
                "fecha": [f"2024-01-0{d}" for d in range(1, 6)],
                "sku": ["A"] * 5,
                "producto": ["Café"] * 5,
                "quantity": [1, 2, 3, 4, 5],
            }
        )
        pronostico, _ = generar_pronosticos(ordenes, horizonte=3, top_skus=1)
        total = pronostico[pronostico["serie"] == "TOTAL"].sort_values("paso")
        fechas = pd.to_datetime(total["fecha"])
        self.assertEqual(fechas.diff().dropna().dt.days.tolist(), [1, 1])


if __name__ == "__main__":
    unittest.main()
