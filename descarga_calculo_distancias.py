"""Descarga de la red viaria de Nueva York y cálculo de distancias por carretera."""

import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import igraph as ig
import numpy as np
import osmnx as ox
import pandas as pd
from scipy.spatial import cKDTree

# Raíz del repo: la carpeta donde está este archivo.
# Así la ruta funciona igual se llame desde donde se llame.
RAIZ = Path(__file__).resolve().parent
RUTA_GRAFO = RAIZ / "data" / "external" / "nyc_drive.graphml"
RUTA_DISTANCIAS = RAIZ / "data" / "external" / "distancias_carretera.csv"
RUTA_FLUJO = RAIZ / "data" / "external" / "viajes_por_tramo.csv"

# Caja (oeste, sur, este, norte): la misma que se usa en la limpieza
BBOX_NYC = (-74.20, 40.55, -73.70, 40.975)

# Servidores públicos de Overpass, en orden de preferencia.
# El principal (overpass-api.de) rechaza el uso desde scripts, así que va el último.
SERVIDORES_OVERPASS = [
    "https://overpass.kumi.systems/api",
    "https://overpass.private.coffee/api",
    "https://maps.mail.ru/osm/tools/overpass/api",
    "https://overpass-api.de/api",
]

# Conversión de grados a metros a la latitud de NYC (proyección equirectangular)
M_POR_GRADO_LAT = 110_570
M_POR_GRADO_LON = 111_320 * np.cos(np.radians(40.7))

# Muestra en consola el progreso de la descarga
ox.settings.log_console = True


# ---------------------------------------------------------------------------
# 1. Red viaria
# ---------------------------------------------------------------------------

def _descargar_grafo(bbox):
    """Prueba cada servidor de Overpass hasta que uno devuelva la red viaria."""
    errores = []
    for servidor in SERVIDORES_OVERPASS:
        ox.settings.overpass_url = servidor
        print(f"Probando {servidor} ...")
        try:
            G = ox.graph_from_bbox(bbox, network_type="drive")
            print(f"Descarga correcta desde {servidor}")
            return G
        except Exception as e:
            print(f"  Falló: {type(e).__name__}: {e}")
            errores.append(servidor)

    raise RuntimeError(
        "Ningún servidor de Overpass ha devuelto la red viaria. "
        f"Probados: {', '.join(errores)}"
    )


def cargar_grafo(ruta_grafo=RUTA_GRAFO, bbox=BBOX_NYC):
    """Devuelve la red viaria de NYC.

    Si el grafo ya está guardado en disco lo carga; si no, lo descarga
    de OpenStreetMap, le añade velocidades y tiempos por tramo y lo guarda.
    """
    ruta_grafo = Path(ruta_grafo)

    if ruta_grafo.exists():
        G = ox.load_graphml(ruta_grafo)
        print("Grafo cargado desde disco")
    else:
        G = _descargar_grafo(bbox)
        G = ox.add_edge_speeds(G)
        G = ox.add_edge_travel_times(G)
        ruta_grafo.parent.mkdir(parents=True, exist_ok=True)
        ox.save_graphml(G, ruta_grafo)
        print("Grafo descargado y guardado")

    print(len(G.nodes), "nodos,", len(G.edges), "tramos")
    return G


# ---------------------------------------------------------------------------
# 2. Asignar cada punto a su cruce más cercano
# ---------------------------------------------------------------------------

def _a_metros(lon, lat):
    """Convierte longitud y latitud en coordenadas planas en metros."""
    return np.column_stack([np.asarray(lon, dtype=float) * M_POR_GRADO_LON,
                            np.asarray(lat, dtype=float) * M_POR_GRADO_LAT])


def asignar_nodos(G, df):
    """Añade a df el nodo de la red más cercano al origen y al destino de cada viaje,
    y a cuántos metros está ese nodo del punto real."""
    ids = np.array(list(G.nodes))
    xy_nodos = _a_metros([G.nodes[n]["x"] for n in ids], [G.nodes[n]["y"] for n in ids])
    arbol = cKDTree(xy_nodos)

    d_orig, i_orig = arbol.query(_a_metros(df["pickup_longitude"], df["pickup_latitude"]))
    d_dest, i_dest = arbol.query(_a_metros(df["dropoff_longitude"], df["dropoff_latitude"]))

    return df.assign(
        nodo_origen=ids[i_orig],
        nodo_destino=ids[i_dest],
        dist_nodo_origen_m=d_orig,
        dist_nodo_destino_m=d_dest,
    )


# ---------------------------------------------------------------------------
# 3. Rutas más cortas con igraph
# ---------------------------------------------------------------------------

def _grafo_a_igraph(G):
    """Convierte el grafo de osmnx en un grafo dirigido de igraph ponderado por longitud.
    Si entre dos nodos hay varios tramos, se queda con el más corto."""
    ids = list(G.nodes)
    posicion = {n: i for i, n in enumerate(ids)}
    tramos = pd.DataFrame(
        [(posicion[u], posicion[v], float(d["length"])) for u, v, d in G.edges(data=True)],
        columns=["u", "v", "length"],
    ).groupby(["u", "v"], as_index=False)["length"].min()

    g = ig.Graph(n=len(ids), edges=tramos[["u", "v"]].to_numpy().tolist(), directed=True)
    g.es["length"] = tramos["length"].tolist()
    return g, posicion


# Cada proceso guarda su propia copia del grafo para no recibirla en cada bloque
_g_proceso = None


def _iniciar_proceso(g):
    global _g_proceso
    _g_proceso = g


def _distancias_bloque(bloque):
    """Calcula la distancia por carretera (m) de un bloque de pares (origen, destino).
    Lanza un Dijkstra por cada origen distinto del bloque."""
    o, d = bloque
    origenes = np.unique(o)
    destinos = np.unique(d)
    matriz = np.array(_g_proceso.distances(source=origenes.tolist(), target=destinos.tolist(),
                                           weights="length"), dtype=float)
    fila = np.searchsorted(origenes, o)
    columna = np.searchsorted(destinos, d)
    return matriz[fila, columna]


def calcular_distancias_carretera(G, df, n_procesos=6, origenes_por_bloque=200,
                                  ruta_cache=RUTA_DISTANCIAS):
    """Añade a df la columna dist_carretera_km: la ruta más corta por la red viaria
    entre el nodo de origen y el de destino (respetando sentidos de circulación).

    Los resultados se guardan en ruta_cache por par de nodos. En la siguiente llamada
    solo se calculan los pares nuevos, así que se puede probar con una muestra y
    después lanzar el dataset completo sin repetir trabajo.
    Si se vuelve a descargar el grafo, hay que borrar ese archivo.
    """
    df = asignar_nodos(G, df)
    ruta_cache = Path(ruta_cache)

    # Pares únicos (muchos viajes comparten el mismo par de nodos)
    pares = df[["nodo_origen", "nodo_destino"]].drop_duplicates()
    if ruta_cache.exists():
        cache = pd.read_csv(ruta_cache)
        conocidos = pd.MultiIndex.from_frame(cache[["nodo_origen", "nodo_destino"]])
        nuevos = pares[~pd.MultiIndex.from_frame(pares).isin(conocidos)]
    else:
        cache = None
        nuevos = pares
    print(f"Viajes: {len(df)} | Pares únicos: {len(pares)} | "
          f"Ya calculados: {len(pares) - len(nuevos)} | Por calcular: {len(nuevos)}")

    if len(nuevos) > 0:
        g, posicion = _grafo_a_igraph(G)
        o = nuevos["nodo_origen"].map(posicion).to_numpy()
        d = nuevos["nodo_destino"].map(posicion).to_numpy()

        # Bloques de pares agrupados por origen
        orden = np.argsort(o, kind="stable")
        o, d = o[orden], d[orden]
        nuevos = nuevos.iloc[orden]
        origenes_unicos = np.unique(o)
        cortes = np.searchsorted(o, origenes_unicos[::origenes_por_bloque][1:])
        bloques = list(zip(np.split(o, cortes), np.split(d, cortes)))
        print(f"{len(origenes_unicos)} orígenes distintos en {len(bloques)} bloques "
              f"({n_procesos} procesos)")

        inicio = time.time()
        resultados = []
        aviso_cada = max(1, len(bloques) // 10)
        if n_procesos <= 1:
            _iniciar_proceso(g)
            iterador = map(_distancias_bloque, bloques)
            pool = None
        else:
            pool = ProcessPoolExecutor(max_workers=n_procesos,
                                       initializer=_iniciar_proceso, initargs=(g,))
            iterador = pool.map(_distancias_bloque, bloques)
        try:
            for i, r in enumerate(iterador, start=1):
                resultados.append(r)
                if i % aviso_cada == 0 or i == len(bloques):
                    t = time.time() - inicio
                    print(f"  {i}/{len(bloques)} bloques | {t:.0f} s | "
                          f"quedan ~{t / i * (len(bloques) - i):.0f} s")
        finally:
            if pool is not None:
                pool.shutdown()

        dist_m = np.concatenate(resultados)
        dist_m[np.isinf(dist_m)] = np.nan   # pares sin ruta posible en la red
        calculados = nuevos.assign(dist_m=dist_m)
        if cache is None:
            cache = calculados
        else:
            cache = pd.concat([cache, calculados], ignore_index=True)
        ruta_cache.parent.mkdir(parents=True, exist_ok=True)
        cache.to_csv(ruta_cache, index=False)
        print(f"Calculados {len(calculados)} pares en {time.time() - inicio:.0f} s")

    # Llevar cada distancia a su viaje
    dist = cache.set_index(["nodo_origen", "nodo_destino"])["dist_m"].astype(float)
    claves = pd.MultiIndex.from_frame(df[["nodo_origen", "nodo_destino"]])
    df["dist_carretera_km"] = dist.reindex(claves).to_numpy() / 1000

    print(f"Viajes sin ruta posible: {df['dist_carretera_km'].isna().sum()}")
    print(f"Viajes con origen y destino en el mismo nodo (distancia 0): "
          f"{(df['dist_carretera_km'] == 0).sum()}")
    print(f"Viajes con algún extremo a más de 250 m de la red: "
          f"{((df['dist_nodo_origen_m'] > 250) | (df['dist_nodo_destino_m'] > 250)).sum()}")
    return df


# ---------------------------------------------------------------------------
# 4. Flujo: cuántos viajes pasan por cada tramo de calle
# ---------------------------------------------------------------------------

def _contar_bloque(bloque):
    """Suma, para un bloque de pares (origen, destino, nº de viajes), cuántos viajes
    pasan por cada tramo siguiendo la ruta más corta."""
    o, d, n = bloque
    conteo = np.zeros(_g_proceso.ecount())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")   # igraph avisa de los destinos sin ruta posible
        for origen in np.unique(o):
            del_origen = o == origen
            caminos = _g_proceso.get_shortest_paths(int(origen), to=d[del_origen].tolist(),
                                                    weights="length", output="epath")
            for camino, viajes in zip(caminos, n[del_origen]):
                if camino:
                    conteo[camino] += viajes
    return conteo


def contar_viajes_por_tramo(G, df, n_procesos=6, origenes_por_bloque=200,
                            ruta_cache=RUTA_FLUJO, recalcular=False):
    """Devuelve un DataFrame con cada tramo de la red (u, v) y cuántos viajes pasan
    por él, suponiendo que cada viaje sigue la ruta más corta entre sus nodos.

    El resultado se guarda en ruta_cache y la siguiente vez se carga de disco.
    Si cambia la limpieza (el df) o el grafo, llamar con recalcular=True.
    """
    ruta_cache = Path(ruta_cache)
    if ruta_cache.exists() and not recalcular:
        conteo = pd.read_csv(ruta_cache)
        print(f"Conteo cargado desde disco: {int(conteo['n_viajes'].sum())} pasos por tramos")
        return conteo

    if "nodo_origen" not in df.columns:
        df = asignar_nodos(G, df)

    # Pares únicos con el número de viajes de cada uno
    pares = df.groupby(["nodo_origen", "nodo_destino"]).size().reset_index(name="n_viajes")
    ids = np.array(list(G.nodes))
    g, posicion = _grafo_a_igraph(G)
    o = pares["nodo_origen"].map(posicion).to_numpy()
    d = pares["nodo_destino"].map(posicion).to_numpy()
    n = pares["n_viajes"].to_numpy()

    # Bloques de pares agrupados por origen
    orden = np.argsort(o, kind="stable")
    o, d, n = o[orden], d[orden], n[orden]
    origenes_unicos = np.unique(o)
    cortes = np.searchsorted(o, origenes_unicos[::origenes_por_bloque][1:])
    bloques = list(zip(np.split(o, cortes), np.split(d, cortes), np.split(n, cortes)))
    print(f"Viajes: {len(df)} | Pares únicos: {len(pares)} | "
          f"{len(origenes_unicos)} orígenes distintos en {len(bloques)} bloques ({n_procesos} procesos)")

    inicio = time.time()
    total = np.zeros(g.ecount())
    aviso_cada = max(1, len(bloques) // 10)
    if n_procesos <= 1:
        _iniciar_proceso(g)
        iterador = map(_contar_bloque, bloques)
        pool = None
    else:
        pool = ProcessPoolExecutor(max_workers=n_procesos,
                                   initializer=_iniciar_proceso, initargs=(g,))
        iterador = pool.map(_contar_bloque, bloques)
    try:
        for i, r in enumerate(iterador, start=1):
            total += r
            if i % aviso_cada == 0 or i == len(bloques):
                t = time.time() - inicio
                print(f"  {i}/{len(bloques)} bloques | {t:.0f} s | "
                      f"quedan ~{t / i * (len(bloques) - i):.0f} s")
    finally:
        if pool is not None:
            pool.shutdown()

    aristas = np.array(g.get_edgelist())
    conteo = pd.DataFrame({"u": ids[aristas[:, 0]], "v": ids[aristas[:, 1]],
                           "n_viajes": total.astype(int)})
    ruta_cache.parent.mkdir(parents=True, exist_ok=True)
    conteo.to_csv(ruta_cache, index=False)
    print(f"Conteo terminado en {time.time() - inicio:.0f} s | "
          f"tramos con algún viaje: {(conteo['n_viajes'] > 0).sum()} de {len(conteo)}")
    return conteo