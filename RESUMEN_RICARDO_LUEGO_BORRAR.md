# Proyecto de Visualización de Datos: viajes en taxi/Uber de Nueva York

Resumen de todo el trabajo hecho hasta ahora sobre el dataset, los cálculos y las visualizaciones,
con las decisiones tomadas y su justificación. Pensado como base para el apartado
*Transformaciones de datos* del informe y para que todo el grupo sepa en qué punto está el proyecto.

---

## 1. Dataset

- **Origen:** Kaggle, [Uber Fares Dataset](https://www.kaggle.com/datasets/yasserh/uber-fares-dataset).
- **Contenido:** 200.000 viajes en Nueva York entre enero de 2009 y junio de 2015.
- **Variables originales:**

| Variable | Descripción |
|---|---|
| `Unnamed: 0` | Índice antiguo guardado en el CSV (se elimina) |
| `key` | Identificador del viaje; repite la fecha y hora de recogida con otro formato |
| `fare_amount` | Tarifa del viaje en dólares |
| `pickup_datetime` | Fecha y hora de recogida (etiquetada como UTC, ver sección 4.9) |
| `pickup_longitude`, `pickup_latitude` | Coordenadas de recogida |
| `dropoff_longitude`, `dropoff_latitude` | Coordenadas de destino |
| `passenger_count` | Número de pasajeros |

- **Lo que no trae:** hora de llegada, duración, propinas, forma de pago ni barrio o zona.
  Casi todo el interés del análisis sale de las variables que derivamos (hora, día, distancias, rutas).
- **Matiz sobre el origen:** el formato y el periodo coinciden con el concurso de Kaggle
  *NYC Taxi Fare Prediction*, así que probablemente son taxis de Nueva York y no necesariamente
  viajes de Uber. Conviene mencionarlo en la descripción del dataset.

---

## 2. Estructura del repositorio

```
ProyectoTecnicasDeVisualizacion/
├── data/                          ← ignorada por git (se comparte aparte y va en el ZIP de Canvas)
│   ├── raw/
│   │   ├── dataset_original.csv
│   │   └── ipc_nyc_2009_2015.csv  ← IPC mensual de Nueva York (sección 6)
│   └── external/
│       ├── nyc_drive.graphml      ← red viaria descargada de OpenStreetMap
│       ├── distancias_carretera.csv  ← caché de distancias por par de nodos
│       └── viajes_por_tramo.csv   ← caché del conteo para el mapa de flujo
├── 01_limpieza.ipynb
├── 02_visualizaciones.ipynb
├── descarga_calculo_distancias.py ← módulo con la red viaria, distancias y flujo
├── Informe_Visualizacion_Grupo.docx
├── README.md
├── requirements.txt
└── .gitignore                     ← incluye data/, cache/, __pycache__/
```

- Los notebooks están en la raíz del repo, así que las rutas son relativas a ella
  (`data/raw/...`, sin `../`).
- El módulo calcula sus rutas a partir de su propia ubicación, así que funciona se llame desde donde se llame.
- La carpeta `cache/` la crea osmnx con las respuestas de OpenStreetMap. No se sube.

**Dependencias añadidas:** `osmnx`, `igraph`, `scipy` (además de pandas, numpy, matplotlib, shapely).

---

## 3. Red viaria de Nueva York

### 3.1 Por qué una red viaria

La distancia en línea recta no es la que recorre un taxi. Para tener la distancia real por carretera
descargamos la red de calles de Nueva York de OpenStreetMap y calculamos la ruta más corta de cada viaje.

Alternativas valoradas:
- **Haversine / euclídea:** distancia en línea recta. Rápida, pero subestima el recorrido.
- **Distancia Manhattan rotada:** suma de desplazamientos sobre la cuadrícula de Manhattan
  (girada unos 29°). Buena aproximación en Manhattan, mala fuera.
- **Ruta por la red viaria (la elegida):** respeta calles y sentidos de circulación.

### 3.2 Descarga (`cargar_grafo`)

- Se descarga con `osmnx` la red para coches (`network_type="drive"`) dentro de una caja de coordenadas,
  se le añaden velocidades y tiempos por tramo y se guarda en `data/external/nyc_drive.graphml`.
- Si el archivo ya existe, se carga de disco en lugar de volver a descargarlo.
- **Problema encontrado:** el servidor público principal de Overpass (`overpass-api.de`) rechaza las
  peticiones automatizadas. Se respondía con un aviso en lugar de datos y fallaba con `JSONDecodeError`.
  **Solución:** el módulo prueba una lista de servidores alternativos de Overpass en orden y se queda con
  el primero que responde.
- **Resultado:** 125.691 nodos (cruces) y 324.368 tramos.

### 3.3 Elección de la caja de descarga

Antes de descargar, se analizó dónde caen los viajes para reducir la caja al mínimo necesario.

- Caja original: (−74.30, 40.48, −73.65, 40.95), unos 2.900 km².
- **Caja final: (−74.20, 40.55, −73.70, 40.975)**, unos 42 × 47 km.
  Cubre los cinco distritos y los tres aeropuertos (JFK, LaGuardia y Newark, este último cerca del borde oeste).
  Se amplió el límite norte hasta 40.975 para no perder los destinos al norte (Yonkers, Westchester).
- Esta misma caja se usa en la limpieza para filtrar los viajes (sección 4.5).

### 3.4 Gráfico de la caja (`grafico_viajes_caja`)

Gráfico propio, sin mapa de fondo (los mapas de CartoDB empezaron a exigir clave de API y salían
con marca de agua). Muestra:

- Recogidas y destinos de todos los viajes como puntos verde azulado (`#2a9d8f`).
- Cada viaje como una línea rosa (`#ff006e`) de origen a destino, **más opaca cuanto más larga**,
  para que los viajes largos (pocos) destaquen sobre los cortos (miles y solapados).
- La caja candidata en azul (`#3a86ff`).
- **Ejes en kilómetros** desde la esquina suroeste de la caja, con proporción 1:1.
  La conversión de grados a km usa una proyección equirectangular
  (1° de latitud ≈ 110,57 km; 1° de longitud ≈ 111,32 · cos(40,7°) ≈ 84 km), con error inferior al 1 % a esta escala.
- El título cuenta los viajes fuera de la caja sobre **todo** el dataset, separando los que se dibujan
  de los que tienen coordenadas fuera del área del gráfico (ceros, valores corruptos).
  En nuestra comprobación: 785 fuera de la caja = 186 dibujados + 599 fuera del área.

**Advertencia para el informe:** en un mapa de líneas, un viaje largo ocupa muchos más píxeles que uno corto,
y además aquí la opacidad crece con la distancia. Eso hace que los viajes largos parezcan más numerosos de lo que son.

---

## 4. Limpieza de datos (`01_limpieza.ipynb`)

Pasos en el orden del notebook. Las cifras son de nuestras ejecuciones; pueden variar ligeramente
si cambia el orden de los filtros.

### 4.1 Columnas sobrantes
- Se elimina `Unnamed: 0` (índice antiguo). `key` es redundante con `pickup_datetime` y también se puede eliminar.
- Recordatorio: `df.drop(...)` devuelve una copia; hay que asignarla (`df = df.drop(...)`).

### 4.2 Valores nulos
- **1 fila** eliminada (le faltaban las coordenadas de destino).

### 4.3 Tarifas negativas
- **17 filas** eliminadas. Varias valen exactamente −52 $, la tarifa fija de Manhattan–JFK en negativo:
  probablemente devoluciones o anulaciones registradas como viajes.
- Quedan 5 viajes con tarifa 0 $ que este filtro no elimina.

### 4.4 Viajes sin movimiento (origen = destino)
- Se eliminan los viajes con las cuatro coordenadas de origen y destino idénticas.
- **5.632 filas**, de las cuales 3.587 tienen todas las coordenadas a 0 y unas 2.000 son viajes
  "quietos" con coordenadas reales (fallos de GPS o carreras canceladas). Conviene contarlas por separado en el informe.

### 4.5 Viajes fuera de la caja
- Se elimina cualquier viaje con el origen o el destino fuera de la caja (−74.20, 40.55, −73.70, 40.975).
- **785 filas** en nuestra comprobación. Este filtro arrastra a la vez:
  - coordenadas a 0 o corruptas (por ejemplo, longitud −0,13 en lugar de −73,99);
  - **100 viajes con latitud y longitud intercambiadas** (eran recuperables dándoles la vuelta; se decidió no hacerlo, es el 0,05 % de los datos);
  - **el "punto fantasma"** (ver abajo);
  - viajes reales que salen de la ciudad (Long Island, Westchester, Connecticut), que son muy pocos.

**Hallazgo: el punto fantasma de Connecticut.** Al dibujar los viajes apareció un abanico de líneas
que convergía en un único punto, (−73.137393, 41.366138), en Connecticut, a unos 80 km de Manhattan.
Decenas de recogidas y destinos tienen **exactamente** esas coordenadas, muchos con origen y destino
idénticos y tarifas normales de 5–10 $, y todos de 2009–2010. Es casi seguro una coordenada por defecto
que grababa algún GPS sin señal, no viajes reales. Hay otro punto repetido parecido cerca de Trenton (−74.690, 40.191).

### 4.6 Coordenadas repetidas
- Se comprobó si había viajes con exactamente el mismo origen y destino que otro viaje.
- **0 filas.** Con 6 decimales (unos 10 cm) es prácticamente imposible que dos viajes reales coincidan;
  las únicas coincidencias eran artefactos del GPS ya eliminados en los pasos anteriores.

### 4.7 Distancias por carretera y filtros asociados
Tras calcular la distancia por carretera (sección 5), se eliminan:

| Motivo | Viajes |
|---|---|
| Sin ruta posible en la red | 171 |
| Origen y destino asignados al mismo cruce (distancia 0) | 538 |
| Algún extremo a más de 250 m de la red (agua, parques...) | 1.263 |
| **Total eliminado** (un viaje puede estar en varias categorías) | **1.931** |

Quedan **190.603 viajes**.

Sobre los **pares únicos** (178.446 pares origen–destino para 192.534 viajes): se decidió **no**
quedarse solo con un viaje por par. Los pares repetidos no son duplicados, sino viajes distintos que
comparten cruces, sobre todo en aeropuertos y estaciones. Quitarlos sesgaría la demanda contra los puntos más concurridos.

### 4.8 Número de pasajeros
- Se eliminan los viajes con más de 8 pasajeros. En el dataset original solo hay uno (208 pasajeros)
  y ya había caído en un filtro anterior, así que el paso elimina 0 filas: queda como comprobación.
- Hay 709 viajes con 0 pasajeros (probablemente el dato no se introdujo). Se mantienen porque su origen,
  destino y tarifa siguen siendo válidos.

### 4.9 Fecha y hora: la etiqueta "UTC" es falsa
`pickup_datetime` viene como texto con la etiqueta "UTC" (por ejemplo, `2015-05-07 19:52:06 UTC`).
Antes de convertirla se comprobó si de verdad estaba en UTC, y **no lo está: ya es hora local de Nueva York.**

Pruebas con los propios datos:
1. **El valle nocturno.** Tal como vienen, la hora con menos viajes es las 5:00 y la demanda sube a partir de las 6–7 en días laborables:
   el patrón típico de los taxis de Nueva York en hora local. Convertidas desde UTC, el mínimo caería a medianoche y el pico a las 15:00.
2. **Las noches del fin de semana.** Sábados y domingos de 0:00 a 3:00 hay el triple de viajes que entre semana (salida nocturna), en hora local.
3. **El cambio al horario de verano.** El día que se adelanta el reloj en Nueva York, la hora de 2:00 a 3:00 no existe.
   En los 7 días de ese cambio entre 2009 y 2015 hay **1 solo viaje** a las 2:00, frente a unos 35 en las horas de alrededor.

Por tanto, la fecha se convierte **ignorando la etiqueta** y sin cambiar de zona horaria:

```python
df["pickup_datetime"] = pd.to_datetime(
    df["pickup_datetime"].str.removesuffix(" UTC"), format="%Y-%m-%d %H:%M:%S"
)
```

---

## 5. Distancias por carretera (`calcular_distancias_carretera`)

### 5.1 Cómo funciona
1. **Asignación al cruce más cercano** (`asignar_nodos`): cada recogida y cada destino se asigna al nodo
   más cercano de la red con un árbol KD de `scipy`, sobre coordenadas proyectadas en metros.
   Se guarda también la distancia al nodo (`dist_nodo_origen_m`, `dist_nodo_destino_m`).
2. **Pares únicos:** muchos viajes comparten par de nodos, así que cada ruta se calcula una sola vez.
3. **Rutas más cortas con `igraph`** (escrito en C, mucho más rápido que `networkx`), sobre un grafo
   dirigido ponderado por la longitud de cada tramo, respetando los sentidos de circulación.
   Los pares se agrupan por origen en bloques y se reparten entre varios procesos (`n_procesos=6`,
   los núcleos físicos del i5-11600K).
4. **Caché:** los resultados se guardan por par de nodos en `data/external/distancias_carretera.csv`.
   Si se vuelve a llamar, solo se calculan los pares nuevos. Si se vuelve a descargar el grafo, hay que borrar este archivo.
5. Se añade la columna **`dist_carretera_km`** a cada viaje.

**Rendimiento:** la prueba con 1.000 viajes tardó unos 29 s, la mayor parte en costes fijos
(convertir la red a igraph y arrancar los procesos).

### 5.2 Por qué hay viajes sin ruta
`igraph` devuelve infinito cuando no existe ningún camino entre dos cruces respetando los sentidos
(el código lo convierte en `NaN`). Ocurre por cómo se recorta la red con la caja: calles de sentido único
cortadas por el borde (se entra pero no se sale) y trozos aislados (vías de servicio, aparcamientos).
La solución estándar sería quedarse con la componente fuertemente conexa más grande de la red;
se decidió no hacerlo y eliminar esos 171 viajes.

### 5.3 Limitación: asignación al cruce más cercano
La distancia se mide de cruce a cruce. Se pierde el trozo entre el punto real y su cruce, que unas veces
alarga y otras acorta el recorrido real. La forma exacta sería asignar cada punto a la **calle** más cercana
y a su posición dentro de ella (como hacen OSRM o Google Maps). Se decidió no hacerlo porque:
- el error del GPS de la época entre rascacielos (20–50 m) es del mismo orden;
- el error no va siempre hacia el mismo lado y se compensa en media;
- se puede acotar: el error de cada viaje no supera aproximadamente `dist_nodo_origen_m + dist_nodo_destino_m`.

Es material directo para la pregunta 4 del enunciado (¿la visualización contesta al 100 %?).

---

## 6. Tarifas en dólares de 2015

- **Columna nueva:** `fare_amount_2015`. La original `fare_amount` se mantiene.
- **Índice:** IPC para todos los consumidores urbanos, todos los productos, área de
  Nueva York–Newark–Jersey City, mensual, sin desestacionalizar
  (BLS, serie `CUURA101SA0`, descargada de [FRED](https://fred.stlouisfed.org/series/CUURA101SA0)).
  Guardado en `data/raw/ipc_nyc_2009_2015.csv`.
- **Base:** media anual del IPC de 2015 (260,558).
- **Fórmula:** `fare_amount × IPC_2015 / IPC_mes_del_viaje`.

| Año | Tarifa media nominal | En $ de 2015 |
|---|---|---|
| 2009 | 10,01 | 11,01 |
| 2010 | 10,14 | 10,97 |
| 2011 | 10,40 | 10,94 |
| 2012 | 11,21 | 11,56 |
| 2013 | 12,71 | 12,89 |
| 2014 | 13,02 | 13,03 |
| 2015 | 12,96 | 12,99 |

**Hallazgo:** en nominal, la tarifa media sube un 29 % entre 2009 y 2015; descontando la inflación, un 18 %.
Entre 2009 y 2011 la tarifa real incluso baja (no hubo subida oficial y la inflación se la comía).
El salto llega en 2012–2013, con la subida oficial de tarifas de septiembre de 2012
(la tarifa fija de JFK pasó de 45 a 52 $).

**Matices:** es la tarifa media de los viajes, así que también influye la longitud de los viajes de cada año.
Y el ajuste por inflación no corrige el cambio de estructura de tarifas de 2012: en un gráfico de tarifa
frente a distancia conviene distinguir los viajes de antes y de después de septiembre de 2012.

---

## 7. Mapa de flujo: ¿por qué calles pasan los viajes?

### 7.1 Cálculo (`contar_viajes_por_tramo`)
- Cada viaje sigue su ruta más corta por la red y suma 1 a cada tramo por el que pasa.
  Los viajes que comparten par de nodos se cuentan juntos.
- Se ejecuta en paralelo igual que las distancias y se guarda en `data/external/viajes_por_tramo.csv`.
  **Si cambia la limpieza, hay que llamarla con `recalcular=True`.**
- Resultado: 7.890.661 pasos de viajes por tramos.

### 7.2 Diseño del gráfico (justificación de canales)
- **Fondo:** todas las calles de la red en gris muy claro, para reconocer la ciudad sin competir con los datos.
- **Color:** un solo tono (rosa, el mismo de los demás gráficos) de claro a oscuro, porque se codifica una magnitud.
- **Grosor:** codifica lo mismo que el color, de forma redundante, para que se lea incluso impreso en blanco y negro.
- **Escala logarítmica** (de 1 a más de 10.000 viajes por calle). Con escala lineal, una calle con 100 viajes
  estaría al 1 % de la escala y casi todo saldría del mismo rosa pálido; desaparecerían los corredores y los aeropuertos.
  Contrapartida: la escala logarítmica comprime las diferencias grandes (una avenida con 10.000 viajes parece
  solo algo más oscura que una con 1.000), por eso la barra lo indica explícitamente.
  Alternativas: clases por cuantiles o escala lineal recortada en un percentil.
- Se suman los dos sentidos de una misma calle y las más transitadas se dibujan encima.
- Mismos ejes en km que el gráfico de la caja.

### 7.3 Qué se ve
- Manhattan concentra el flujo, con las avenidas de norte a sur.
- El hueco rectangular en mitad de Manhattan es Central Park (solo lo cruzan unas pocas transversales).
- Los tres aeropuertos aparecen con su propio corredor: LaGuardia, JFK (abajo a la derecha) y Newark (extremo oeste).
- Puentes y túneles aparecen como cuellos de botella.

**Advertencia:** son rutas modeladas, no las que hizo el taxi. El dataset solo tiene origen y destino,
y suponemos la ruta **más corta**, que tiende a atravesar barrios. Un taxista suele preferir la más **rápida** (autopistas).

---

## 8. Ideas pendientes

- **Versión del mapa de flujo con la ruta más rápida** (usando `travel_time` en vez de `length`)
  y compararla con la más corta: buen ejemplo para la pregunta 4 del enunciado.
- **Zoom de Manhattan** del mapa de flujo para leer mejor las avenidas.
- **Gráfico de las horas tal como vienen frente a convertidas desde UTC**, para demostrar visualmente que la etiqueta era falsa.
- **Comparar distancias:** línea recta, Manhattan rotada y carretera, y ver cuál explica mejor la tarifa.
- **Tarifa por km a lo largo del tiempo** (nominal y en $ de 2015), con el escalón de septiembre de 2012.
- **Tarifa frente a distancia** distinguiendo antes y después de la subida de 2012 (se deberían ver las bandas de tarifa fija de JFK).
- **Heatmap de hora × día de la semana** con la hora local ya corregida.
- Guardar las figuras finales para el informe con `fig.savefig("figuras/nombre.png", dpi=300, bbox_inches="tight")`.

---

## 9. Notas de trabajo con Git

- Cada uno trabaja en su rama (por ejemplo, `ricardo`) y se fusiona en `main` con
  `git switch main`, `git pull`, `git merge ricardo`, `git push`.
- **Guardar siempre (Ctrl+S) antes de `git add`:** Git solo ve lo que está en disco. Si la salida del commit dice
  "0 insertions" o "nothing to commit", algo no se guardó.
- Si un import de un `.py` modificado no recoge los cambios, reiniciar el kernel (o usar `%autoreload 2`).
- En un conflicto de merge en `.gitignore`, usar **Accept Both Changes** en lugar de forzar una versión.
- `git restore archivo` vuelve a la versión del último commit (no se puede deshacer). Si el notebook tenía cambios
  sin guardar en VS Code, además hay que usar **File: Revert File**.
- La carpeta `data/` está ignorada: los datos se comparten aparte y deben ir en el ZIP de la entrega en Canvas.
- Evitar editar el mismo notebook dos personas a la vez: los conflictos en `.ipynb` son muy pesados.
