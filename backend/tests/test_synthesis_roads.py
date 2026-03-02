import networkx as nx
from shapely.geometry import LineString
from shapely.ops import unary_union

from spatial.synthesis.generator import LayoutGenerator


def _synthetic_plan_fc(n: int = 16, origin=(500000.0, 3600000.0), step: float = 120.0):
    # Metric-coordinate synthetic parcels (avoid CRS dependence in unit tests)
    ox, oy = origin
    features = []
    k = int(round(n ** 0.5))
    pid = 0
    for i in range(k):
        for j in range(k):
            x0 = ox + i * step
            y0 = oy + j * step
            x1 = x0 + step * 0.9
            y1 = y0 + step * 0.9
            coords = [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Polygon", "coordinates": [coords]},
                    "properties": {"id": f"p{pid}", "plan_use": "residential"},
                }
            )
            pid += 1

    return {"type": "FeatureCollection", "features": features}


def _roads_graph(roads_fc):
    """Build a connectivity graph from a road FeatureCollection.

    We consider line intersections as connections by unioning the lines first.
    """

    lines = []
    for f in roads_fc.get("features") or []:
        geom = f.get("geometry") or {}
        if geom.get("type") != "LineString":
            continue
        coords = geom.get("coordinates") or []
        if len(coords) < 2:
            continue
        try:
            lines.append(LineString([(float(x), float(y)) for x, y in coords]))
        except Exception:
            continue

    G = nx.Graph()
    if not lines:
        return G

    merged = unary_union(lines)
    parts = []
    if merged.geom_type == "LineString":
        parts = [merged]
    elif merged.geom_type == "MultiLineString":
        parts = list(merged.geoms)

    def _node(pt):
        return (round(float(pt[0]), 3), round(float(pt[1]), 3))

    for ls in parts:
        coords = list(ls.coords)
        if len(coords) < 2:
            continue
        a = _node(coords[0])
        b = _node(coords[-1])
        G.add_node(a)
        G.add_node(b)
        G.add_edge(a, b)

    return G


def test_generate_roads_connected_component_simple_study_area():
    fc = _synthetic_plan_fc(n=25)
    gen = LayoutGenerator(seed=12345)
    layers = gen.generate(fc)
    roads = layers["roads"]

    # Arterial backbone (MST) should be connected.
    arterial = {
        "type": "FeatureCollection",
        "features": [
            f
            for f in (roads.get("features") or [])
            if (f.get("properties") or {}).get("class") == "arterial"
        ],
    }

    G = _roads_graph(arterial)
    assert G.number_of_edges() > 0
    comps = list(nx.connected_components(G))
    assert len(comps) == 1
