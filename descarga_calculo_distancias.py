"""Descarga de la red viaria de Nueva York y cálculo de distancias por carretera."""

from pathlib import Path

import osmnx as ox

# Raíz del repo: la carpeta donde está este archivo.
# Así la ruta funciona igual se llame desde donde se llame.
RAIZ = Path(__file__).resolve().parent
RUTA_GRAFO = RAIZ / "data" / "external" / "nyc_drive.graphml"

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

# Muestra en consola el progreso de la descarga
ox.settings.log_console = True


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