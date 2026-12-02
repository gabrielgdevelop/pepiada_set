# Herramienta de Análisis de Demanda y Optimización de Inventario

Herramienta de análisis de datos para pequeños comercios (restaurantes, panaderías, cafeterías, talleres o microempresas manufactureras) orientada a predecir la demanda futura y calcular la cantidad óptima de materia prima a adquirir, reduciendo tanto el desabastecimiento como el desperdicio por sobrecompra.

## Estructura del Proyecto

```text
pepiada_set/
├── config/                  # Configuraciones globales (parámetros de inventario, rutas, .env)
├── data/
│   ├── raw/                 # Datos crudos (ventas, almacén, recetas/BOM y orders_publico.csv opcional)
│   ├── processed/           # Datos limpios, estandarizados y estructurados
│   └── outputs/             # Resultados generados (proyecciones, alertas, órdenes sugeridas)
├── notebooks/               # EDA: tendencias y estacionalidad semanal (01 y 02)
├── reports/                 # Reportes automatizados generados por ciclo de compra
├── src/
│   ├── limpieza_datos/      # Limpieza, estandarización y validación de registros históricos
│   ├── recetas_merma/       # Explosión de materiales (recetas) y tasa de merma
│   ├── pronosticos/         # Pronóstico de demanda por promedio móvil
│   ├── inventario_alertas/  # Punto de reorden, stock de seguridad, lead time y caducidad
│   ├── generador_reportes/  # Generación de reportes y cantidades sugeridas de compra
│   └── utilidades/          # Utilidades compartidas (conversión de unidades, I/O, helpers)
├── tests/                   # Pruebas unitarias y de validación de cálculos
├── codigo.py                # Script prototipo inicial de exploración CSV
├── prototipo.csv            # Dataset prototipo inicial
└── requirements.txt         # Dependencias del entorno Python
```

## Uso rápido

```powershell
# Entorno
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Prototipo de consola
python codigo.py

# Generar las gráficas en reports/ y los CSV derivados en data/outputs/
python -m src.generador_reportes

# Pruebas unitarias
python -m unittest discover -s tests -v
```

Los PNG de `reports/` y los CSV de `data/processed/` y `data/outputs/` se ignoran en Git por ser artefactos derivados.

Por defecto los pronósticos usan **únicamente** `data/raw/orders.csv` (la cafetería), aunque se puede seleccionar `orders_publico.csv` con `PEPIADA_ORDERS` (ver abajo). El pronóstico usa un promedio móvil de 3 días por serie y se guarda en `data/outputs/pronostico.csv`. Con los 6 días originales las cifras son orientativas; con el dataset público hay 181 días.

## Mapeo de Actividades

1. **Limpieza y estandarización (`src/limpieza_datos/`):** Normalización de fechas, unidades de medida (kg, litros, unidades), catálogos de productos/insumos y movimientos de almacén desde `data/raw/` hacia `data/processed/`.
2. **Explosión de materiales y merma (`src/recetas_merma/`):** Vinculación de ventas de productos terminados con el consumo proporcional de materias primas mediante recetas (BOM) ajustado por la tasa histórica de merma/desperdicio.
3. **Análisis y pronóstico de demanda (`notebooks/`, `src/pronosticos/`):** Estudio de tendencias y estacionalidad; aplicación de promedio móvil para estimar consumo futuro.
4. **Control de inventario y alertas (`src/inventario_alertas/`):** Cálculo de stock de seguridad y punto de reorden según *lead time* de proveedores, existencias actuales y alertas de insumos críticos o próximos a vencer.
5. **Reportes automatizados (`src/generador_reportes/`, `reports/`):** Generación de reportes con las cantidades exactas de materia prima sugeridas para cada ciclo de compra.

## Control de inventario y alertas (Fase 4)

`src/inventario_alertas/` calcula, por ingrediente, el consumo diario a partir de las ventas y las recetas (con merma) y escribe `data/outputs/alertas_inventario.csv`:

- stock de seguridad = `z * desviación_diaria * sqrt(lead_time_dias)`
- punto de reorden = `consumo_diario * lead_time_dias + stock_de_seguridad`
- días de cobertura = `stock_base / consumo_diario`
- días para reordenar = `max(0, (stock_base - punto_reorden) / consumo_diario)`
- `fecha_pedido_sugerida` = fecha de referencia + días para reordenar
- alertas: `CRITICO`, `REORDENAR`, `POR_VENCER`, `VENCIDO`, `RIESGO_DESPERDICIO` u `OK`

Los parámetros por defecto (`LEAD_TIME_DIAS_DEFAULT`, `CADUCIDAD_DIAS_DEFAULT`, `LOTE_MINIMO_DEFAULT`, `PROVEEDOR_DEFAULT`, `PERIODO_REVISION_DIAS`, `ALERTA_CADUCIDAD_DIAS`, `NIVEL_SERVICIO_Z` y `PARAMETROS_POR_INGREDIENTE`) están en `config/settings.py`. Se pueden sobrescribir por ingrediente con columnas opcionales en `ingredients.csv`/`inventory.csv`: `lead_time_dias`, `caducidad_dias`, `lote_minimo`, `proveedor` y `fecha_lote`. Prioridad: parámetro explícito en `settings` > columna de `inventory.csv` > columna de `ingredients.csv` > valor por defecto. Si no hay `fecha_lote`, la caducidad no se puede evaluar y esas columnas quedan vacías.

## Orden de compra sugerida (Fase 5)

`src/generador_reportes/orden_compra.py` escribe `data/outputs/orden_compra.csv`, `data/outputs/calendario_compras.csv`, `reports/orden_compra.png` y `reports/calendario_compras.png`. La orden **no es diaria**: es una compra por ciclo que cubre `lead_time + PERIODO_REVISION_DIAS` días (por defecto 3 + 7 = 10 días). Para cada ingrediente:

- pronostica ventas por SKU con promedio móvil y las convierte a consumo de materia prima mediante el BOM y la merma;
- `objetivo = consumo_proyectado (lead_time + periodo de revisión) + stock_de_seguridad`;
- `pedido = ceil(max(0, objetivo − stock) / lote_minimo) * lote_minimo`, expresado en paquetes, con su coste estimado;
- `fecha_pedido` y `fecha_entrega_estimada` indican cuándo pedir y cuándo llegaría;
- `fecha_fin_cobertura` indica hasta qué día cubre esa compra.

`calendario_compras.csv` y `reports/calendario_compras.png` agrupan qué ingrediente comprar cada día y durante cuántos días cubre el pedido. Si un SKU no tiene suficiente histórico para pronosticar, se completa con el consumo diario promedio de la Fase 4.

## Notebooks de EDA (Fase 6)

- `notebooks/01_tendencias.ipynb`: serie diaria, media móvil, agregación semanal y pronóstico a 7 días.
- `notebooks/02_estacionalidad_semanal.ipynb`: unidades por día de semana, matriz semana × día y canal de venta.

## Más días: dataset público (opción 3)

`src/utilidades/ingestar_publico.py` descarga *Coffee Shop Sales* (Maven Analytics, Kaggle `ahmedabbas757/coffee-sales`, licencia LGPL-3.0) y genera `data/raw/orders_publico.csv`: **181 días** (2023-01-01 a 2023-06-30) y 7.866 ventas de una sola tienda (Lower Manhattan). Se mapean solo los 9 `product_id` con equivalente en `items.csv`/`recipe.csv`: Espresso, Latte MD/LG, Cappuccino MD/LG y Chocolate caliente MD/LG. El resto se descarta porque no tiene receta propia.

```powershell
python -m src.utilidades.ingestar_publico   # o --xlsx ruta\Coffee Shop Sales.xlsx
$env:PEPIADA_ORDERS = "orders_publico.csv"
python -m src.generador_reportes
```

Para volver a la cafetería real: `$env:PEPIADA_ORDERS = "orders.csv"` (o quitar la variable). Los notebooks respetan el mismo interruptor porque usan `preparar_datos()`. Verificado: con esta fuente `dias_historial = 181`, aparecen alertas `REORDENAR` y hay 5 insumos con compra sugerida. Es un dataset público de otro negocio: sirve para probar tendencias, estacionalidad y el pipeline, **no para decidir compras reales**.

## Pendiente / mejoras futuras

- Cargar histórico real de la cafetería: los 181 días anteriores son de un negocio público y solo cubren 8 SKU.
- Cargar `fecha_lote`, `proveedor` y parámetros reales para activar las alertas de caducidad y ajustar plazos y lotes.
- Si hay varios lotes por ingrediente, ampliar la resolución actual (usa el primero) a una política FEFO por lote.
