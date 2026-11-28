"""Descarga de la red viaria de Nueva York y cálculo de distancias por carretera."""

from pathlib import Path

import osmnx as ox

# Raíz del repo: la carpeta donde está este archivo.
# Así la ruta funciona igual se llame desde donde se llame.
RAIZ = Path(__file__).resolve().parent
RUTA_GRAFO = RAIZ / "data" / "external" / "nyc_drive.graphml"

# Caja (oeste, sur, este, norte): los 5 distritos de NYC + Newark
BBOX_NYC = (-74.20, 40.55, -73.70, 40.975)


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
        G = ox.graph_from_bbox(bbox, network_type="drive")
        G = ox.add_edge_speeds(G)
        G = ox.add_edge_travel_times(G)
        ruta_grafo.parent.mkdir(parents=True, exist_ok=True)
        ox.save_graphml(G, ruta_grafo)
        print("Grafo descargado y guardado")

    print(len(G.nodes), "nodos,", len(G.edges), "tramos")
    return G