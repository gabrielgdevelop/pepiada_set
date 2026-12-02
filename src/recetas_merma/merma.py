"""Tasa de merma aplicada al consumo de materia prima."""

import pandas as pd

from config import settings


def tasa_merma(ing_id):
    """Devuelve la tasa configurada para un ingrediente."""
    return settings.MERMA_POR_INGREDIENTE.get(ing_id, settings.MERMA_DEFAULT)


def aplicar_merma(consumo, columna="consumo"):
    """Añade ``merma`` y ``consumo_ajustado`` a un DataFrame de consumo."""
    resultado = consumo.copy()
    tasas = resultado["ing_id"].map(tasa_merma)
    resultado["merma"] = tasas
    resultado["consumo_ajustado"] = resultado[columna] * (1 + tasas)
    return resultado
