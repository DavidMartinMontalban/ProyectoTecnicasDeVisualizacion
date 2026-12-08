# Viajes en taxi de Nueva York (2009–2015) · Proyecto de Técnicas de Visualización

Proyecto de la asignatura Técnicas de Visualización (Máster en Ciencia de Datos e Inteligencia Artificial, CUNEF Universidad): limpieza de un dataset real y ocho visualizaciones en Python que responden a preguntas concretas sobre cuándo, dónde y a qué precio se usa el taxi en Nueva York.

**Grupo:** David Martín Montalbán · Ricardo Mataix Serrano · Luis Prados Puertas · Juan Pablo Dávila Martínez

## Dataset

[Uber Fares Dataset](https://www.kaggle.com/datasets/yasserh/uber-fares-dataset) (Kaggle): 200.000 viajes en Nueva York entre enero de 2009 y junio de 2015, con la fecha y hora, las coordenadas de recogida y destino, el número de pasajeros y la tarifa. Por su formato y periodo, son con toda probabilidad viajes de taxi amarillo, no de Uber. Tras la limpieza quedan 190.615 viajes.

Datos complementarios:
- **Red de calles de Nueva York:** OpenStreetMap, descargada con `osmnx`. Se usa para calcular la distancia por carretera de cada viaje y por qué calles pasa.
- **IPC mensual del área de Nueva York:** BLS, serie CUURA101SA0, descargada de FRED. Se usa para expresar las tarifas en dólares de 2015.

## Estructura

| Archivo o carpeta | Contenido |
|---|---|
| `01_limpieza.ipynb` | Limpieza y transformación: de `data/raw/` a `data/processed/dataset_limpio.csv` |
| `02_visualizaciones.ipynb` | Las ocho visualizaciones (V1–V8), cada una con sus cuatro preguntas respondidas, y las conclusiones |
| `descarga_calculo_distancias.py` | Funciones para descargar la red de calles y calcular las rutas más cortas (las usan los dos notebooks) |
| `figuras/` | Las ocho figuras en PNG, generadas por `02_visualizaciones.ipynb` |
| `data/raw/` | Dataset original de Kaggle e IPC de Nueva York |
| `data/external/` | Red de calles (`nyc_drive.graphml`) y resultados de las rutas ya calculados |
| `data/processed/` | Dataset limpio, entrada de las visualizaciones |
| `requirements.txt` | Librerías y versiones utilizadas |

## Cómo ejecutarlo

1. Instalar las dependencias: `pip install -r requirements.txt`
2. Ejecutar `01_limpieza.ipynb` (Restart → Run All). Genera `data/processed/dataset_limpio.csv`.
3. Ejecutar `02_visualizaciones.ipynb` (Restart → Run All). Genera las figuras en `figuras/`.

Calcular las rutas de los 190.000 viajes lleva mucho tiempo, así que los resultados ya están guardados en `data/external/` y los notebooks los leen directamente. Si se borran, se recalculan solos. La red de calles también está incluida: si falta, `cargar_grafo()` la descarga de nuevo, pero la red actual de OpenStreetMap puede no coincidir con la usada en el proyecto.

Los datos no están en GitHub por su tamaño: van en el ZIP de la entrega.