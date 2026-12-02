"""Punto de entrada: ``python -m src.generador_reportes``."""

from src.generador_reportes.reportes_basicos import generar_reportes


if __name__ == "__main__":
    rutas = generar_reportes()
    print("Reportes generados en reports/:")
    for ruta in rutas:
        print(f" - {ruta.name}")
